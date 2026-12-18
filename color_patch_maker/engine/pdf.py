"""Write exclusive output bundles and verify our restricted PDF drawing format."""
from color_patch_maker.engine.messages import EngineError
import json
from pathlib import Path

import pikepdf
from reportlab.pdfgen.canvas import Canvas
from reportlab.lib.units import mm
from reportlab.pdfbase.pdfmetrics import stringWidth
from color_patch_maker.engine import LABEL_FONT, MIN_LABEL_PT, file_name, patch_label

# 3: adds auto_name (the automatic file name) and settings.labels (False = no printed labels).
# 4: adds the chroma and strength modes (settings.steps, patch percent and raw values).
MANIFEST_SCHEMA_VERSION = 4


def verify(pdf_path, manifest_path):
    manifest = json.loads(Path(manifest_path).read_text(encoding='utf-8'))
    version = manifest.get('schema_version')
    if type(version) is not int or version not in (1, 2, 3, MANIFEST_SCHEMA_VERSION):
        raise EngineError('pdf.schema', target='schema_version', value=version)
    printed_labels = manifest.get('settings', {}).get('labels', True) if version >= 3 else True
    if not isinstance(printed_labels, bool):
        raise EngineError('pdf.label_format', target='manifest.labels', value=printed_labels)
    with pikepdf.open(pdf_path) as pdf:
        if len(pdf.pages) != 1:
            raise EngineError('pdf.page_count', target='pdf.pages', value=len(pdf.pages))
        page = pdf.pages[0]
        expected_box = [0, 0, *(v*mm for v in manifest['paper_mm'])]
        if any(abs(float(a)-b) > .001 for a, b in zip(page.MediaBox, expected_box)):
            raise EngineError('pdf.paper', target='pdf.MediaBox', value=[float(v) for v in page.MediaBox])
        if page.get('/Rotate', 0) != 0 or page.get('/UserUnit', 1) != 1:
            raise EngineError('pdf.coordinate_system', target='pdf.coordinates', value=dict(rotate=page.get('/Rotate', 0), unit=page.get('/UserUnit', 1)))
        rects, labels, text_states = [], [], []
        font_name, font_size, text_matrix = None, None, None
        fill, pending = None, None
        leading = 0
        allowed = {'cm', 'BT', 'ET', 'Tf', 'TL', 'Tm', 'Tj', 'T*', 'k', 'n', 're', 'f*', 'f'}
        for operands, operator in pikepdf.parse_content_stream(page):
            op = str(operator)
            if op not in allowed:
                raise EngineError('pdf.operator', target='pdf', op=op, value=op)
            if op == 'cm' and [float(x) for x in operands] != [1, 0, 0, 1, 0, 0]:
                raise EngineError('pdf.transform', target='pdf.cm', value=[float(v) for v in operands])
            if op == 'k':
                fill = [float(v)*100 for v in operands]
            elif op == 're':
                pending = [float(v)/mm for v in operands]
            elif op in ('f', 'f*'):
                if pending is None or fill is None:
                    raise EngineError('pdf.device_cmyk', target='pdf.rectangle', value=dict(fill=fill, rect=pending))
                rects.append((fill, pending))
                pending = None
            elif op == 'Tf':
                font_name = str(page.Resources.Font[operands[0]].BaseFont)
                font_size = float(operands[1])
            elif op == 'BT':
                text_matrix = [1, 0, 0, 1, 0, 0]
            elif op == 'TL':
                leading = float(operands[0])
            elif op == 'T*' and text_matrix is not None:
                a, b, c, d, e, f = text_matrix
                text_matrix = [a, b, c, d, e-leading*c, f-leading*d]
            elif op == 'Tm':
                text_matrix = [float(v) for v in operands]
            elif op == 'Tj':
                labels.append(str(operands[0]))
                text_states.append((font_name, font_size, text_matrix, fill))
        if not printed_labels:
            # Label-free output shows no text (Tj is the only text-showing operator
            # allowed; ReportLab's empty BT/Tf/TL/ET preamble shows nothing) and the
            # manifest carries no label data.
            if labels or any('label' in p or 'label_font_pt' in p for p in manifest['patches']):
                raise EngineError('pdf.label_format', target='pdf.labels', value=labels)
        elif version >= 2:
            expected_labels = [patch_label(p) for p in manifest['patches']]
            if labels != expected_labels or labels != [p['label'] for p in manifest['patches']]:
                raise EngineError('pdf.label_format', target='pdf.labels', value=labels)
            for (font, size, matrix, ink), patch in zip(text_states, manifest['patches']):
                x, y, width, _ = patch['rect_mm']
                expected_size = min(7, 7*width*mm/stringWidth(patch['label'], LABEL_FONT, 7))
                if (font != '/' + LABEL_FONT or size is None or
                        not MIN_LABEL_PT-1e-5 <= size <= 7+1e-5 or
                        abs(size-expected_size) > 1e-5 or
                        abs(size-patch['label_font_pt']) > 1e-5 or
                        stringWidth(patch['label'], LABEL_FONT, size) > width*mm+1e-4):
                    raise EngineError('pdf.label_font', target='pdf.label_font', value=dict(font=font, size=size))
                expected_matrix = [1, 0, 0, 1, x*mm, (y-3)*mm]
                if (matrix is None or len(matrix) != 6 or
                        any(abs(a-b) > .001 for a,b in zip(matrix, expected_matrix)) or
                        ink != [0, 0, 0, 100]):
                    raise EngineError('pdf.label_position', target='pdf.label_position', value=dict(matrix=matrix, ink=ink))
        if len(rects) != len(manifest['patches']):
            raise EngineError('pdf.patch_count', target='pdf.patches', value=len(rects))
        for (values, rect), patch in zip(rects, manifest['patches']):
            if any(type(v) is not int or not 0 <= v <= 100 for v in patch['cmyk']):
                raise EngineError('pdf.manifest_color', target='manifest.cmyk', value=patch['cmyk'])
            if len(values) != 4 or any(abs(a-b) > .0001 for a, b in zip(values, patch['cmyk'])):
                raise EngineError('pdf.color', target='pdf.cmyk', value=values)
            if any(abs(a-b) > .001 for a, b in zip(rect, patch['rect_mm'])):
                raise EngineError('pdf.patch_position', target='pdf.rect_mm', value=rect)
            if printed_labels and patch['label'] not in labels:
                raise EngineError('pdf.label', target='pdf.label', value=patch['label'])
    return True


def with_extension(base, extension):
    """Append an extension; user names may contain dots (e.g. "v1.2")."""
    return base.with_name(base.name + extension)


def candidate_paths(document, out_dir, version, name=None):
    """One bundle's base paths; shared by preview and exclusive reservation."""
    base = (file_name(name) or document['stem']) + (f'_v{version}' if version > 1 else '')
    count = len(document['pages'])
    return [Path(out_dir)/(base + (f'_{i+1:02}' if count>1 else '')) for i in range(count)]


def preview_paths(document, out_dir, name=None):
    """Predict all PDF/JSON paths without writing; export rechecks atomically."""
    version = 1
    while True:
        paths = [with_extension(p, ext) for p in candidate_paths(document,out_dir,version,name) for ext in ('.pdf','.json')]
        if not any(p.exists() or p.is_symlink() for p in paths):
            return [str(p) for p in paths]
        version += 1


def export(document, out_dir, name=None):
    """Write one exclusive PDF/manifest bundle; name is the raw user file name (None = automatic)."""
    file_name(name)  # Reject an invalid name before touching the filesystem.
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    pages = document['pages']
    version = 1
    while True:
        paths = candidate_paths(document, out_dir, version, name)
        reserved = []
        try:
            for path in paths:
                for suffix in ('.pdf', '.json'):
                    target = with_extension(path, suffix)
                    with target.open('xb'):
                        pass
                    reserved.append(target)
            break
        except FileExistsError:
            for target in reserved:
                target.unlink()
            version += 1
        except Exception:
            for target in reserved:
                target.unlink()
            raise
    try:
        for path, page in zip(paths, pages):
            manifest = dict(schema_version=MANIFEST_SCHEMA_VERSION, settings=document['settings'], paper_mm=document['paper_mm'],
                            page=page['number'], total_pages=len(pages), patches=page['patches'],
                            auto_name=document['stem'])
            canvas = Canvas(str(with_extension(path, '.pdf')), pagesize=[v*mm for v in document['paper_mm']], invariant=1)
            for p in page['patches']:
                x, y, w, h = p['rect_mm']
                canvas.setFillColorCMYK(*(v/100 for v in p['cmyk']))
                canvas.rect(x*mm, y*mm, w*mm, h*mm, stroke=0, fill=1)
                if 'label' not in p:
                    continue  # Labels off (DESIGN.md 3.6): patches only.
                canvas.setFillColorCMYK(0, 0, 0, 1)
                font_size = p['label_font_pt']
                canvas.setFont(LABEL_FONT, font_size)
                canvas.drawString(x*mm, (y-3)*mm, p['label'])
            canvas.showPage()
            canvas.save()
            with_extension(path, '.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding='utf-8')
            verify(with_extension(path, '.pdf'), with_extension(path, '.json'))
    except Exception:
        for target in reserved:
            target.unlink(missing_ok=True)
        raise
    return [str(p) for p in reserved]
