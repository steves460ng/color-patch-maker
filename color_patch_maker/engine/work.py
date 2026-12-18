"""Reopen output this app wrote (DESIGN.md 5.2): manifest JSON -> validated inputs.

Reading never changes files. Values pass the same checks as typed input by
recomputing layout(); the caller applies them only after this succeeds.
"""
import json
from pathlib import Path

from . import layout
from .messages import EngineError

SCHEMA_VERSIONS = (1, 2, 3, 4)
LAYOUT_FIELDS = ('paper', 'margin', 'gap', 'patch_size')
MODE_FIELDS = {'grid': ('cmyk', 'channels', 'step', 'cols', 'rows'),
               'ramp': ('start', 'end', 'count', 'cols'),
               'chroma': ('cmyk', 'step', 'steps', 'cols'),
               'strength': ('cmyk', 'step', 'steps', 'cols')}
# Modes added after schema 3; older manifests cannot carry them.
NEW_MODES = {'chroma': 4, 'strength': 4}
POSITION_TOLERANCE_MM = 1e-6


def read_work(path):
    """Return mode, layout() arguments, page index and whether the layout matches.

    Raises EngineError (work.* or the usual input/layout codes) without side effects.
    """
    try:
        text = Path(path).read_text(encoding='utf-8')
    except (OSError, UnicodeDecodeError):
        raise EngineError('work.read', target='work', value=str(path)) from None
    try:
        manifest = json.loads(text)
    except ValueError:
        raise EngineError('work.format', target='work', value=str(path)) from None
    if not isinstance(manifest, dict):
        raise EngineError('work.format', target='work', value=str(path))
    version = manifest.get('schema_version')
    settings = manifest.get('settings')
    if type(version) is not int or version not in SCHEMA_VERSIONS or not isinstance(settings, dict):
        raise EngineError('work.format', target='work', value=str(path))
    mode = settings.get('mode')
    if mode not in MODE_FIELDS or version < NEW_MODES.get(mode, 1):
        raise EngineError('work.format', target='work', value=str(path))
    arguments = {}
    for field in (*MODE_FIELDS[mode], *LAYOUT_FIELDS):
        if field not in settings:
            raise EngineError('work.missing', target='work', value=str(path), field=field)
        arguments[field] = settings[field]
    # Manifests before schema 3 always printed labels.
    arguments['labels'] = settings.get('labels', True) if version >= 3 else True
    document = layout(mode, **arguments)
    page = manifest.get('page')
    pages = document['pages']
    page_ok = type(page) is int and 1 <= page <= len(pages)
    matches = page_ok and manifest.get('total_pages') == len(pages) and same_patches(
        manifest.get('patches'), pages[page - 1]['patches'])
    return dict(mode=mode, arguments=arguments, document=document,
                page_index=page - 1 if page_ok else 0, matches=bool(matches))


def same_patches(saved, computed):
    if not isinstance(saved, list) or len(saved) != len(computed):
        return False
    for old, new in zip(saved, computed):
        if not isinstance(old, dict) or old.get('id') != new['id'] or old.get('cmyk') != new['cmyk']:
            return False
        rect = old.get('rect_mm')
        if (not isinstance(rect, list) or len(rect) != 4 or
                any(not isinstance(a, (int, float)) or abs(a - b) > POSITION_TOLERANCE_MM for a, b in zip(rect, new['rect_mm']))):
            return False
    return True


def pdf_beside(manifest_path):
    """The PDF written with this manifest (same name), or None."""
    path = Path(manifest_path)
    pdf = path.with_name(path.name[:-5] + '.pdf') if path.name.lower().endswith('.json') else None
    return pdf if pdf is not None and pdf.is_file() else None
