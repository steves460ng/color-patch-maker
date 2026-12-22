"""GUI-independent patch and layout engine; coordinates use bottom-left mm."""
from color_patch_maker.engine.messages import EngineError, Message
from .templates import template_names, template_values, validate_template, template_label, template_id, reserved_template_names, legacy_template_names

import math
import re

from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.lib.units import mm

MIN_LABEL_PT = 4.5
LABEL_SPACE_MM = 6  # Label strip under each patch; none when labels are off.
LABEL_FONT = "Helvetica"
FIT_TOLERANCE_MM = 1e-9


def capacity(available, cell):
    """Ignore sub-nanometre rounding at an exact physical fit."""
    return math.floor((available + FIT_TOLERANCE_MM) / cell)


def integer(value, name, minimum=0, maximum=None):
    if isinstance(value, bool) or not re.fullmatch(r'[+-]?[0-9]+', str(value)):
        raise EngineError('input.integer', target=name, value=value, name=name)
    result = int(value)
    if result < minimum or (maximum is not None and result > maximum):
        if maximum is None:
            raise EngineError('input.minimum', target=name, value=value, name=name, minimum=minimum)
        raise EngineError('input.range', target=name, value=value, name=name, minimum=minimum, maximum=maximum)
    return result


def color(values):
    if not isinstance(values, (list, tuple)) or len(values) != 4:
        raise EngineError('input.color_count', target='cmyk', value=values)
    return [integer(v, k, 0, 100) for k, v in zip('CMYK', values)]


def number(value, name, minimum=0):
    if isinstance(value, bool):
        raise EngineError('input.number', target=name, value=value, name=name, minimum=minimum)
    try:
        value = float(value)
    except (TypeError, ValueError):
        raise EngineError('input.number', target=name, value=value, name=name, minimum=minimum) from None
    if not math.isfinite(value) or value < minimum:
        raise EngineError('input.finite', target=name, value=value, name=name, minimum=minimum)
    return value


def color_name(c):
    return '_'.join(f'{k}{v}' for k, v in zip('CMYK', c))


MODES = ('grid', 'ramp', 'chroma', 'strength')
# Ratio modes (DESIGN.md 3.7): the input color sets the direction of change.
SCALE_MODES = ('chroma', 'strength')


def half_up(numerator, denominator):
    """Round a non-negative fraction to an integer, 0.5 up, without floats."""
    return (2 * numerator + denominator) // (2 * denominator)


def scaled(mode, cmyk, percent):
    """Unclamped CMYK at percent of the input (DESIGN.md 3.7).

    chroma: K and the gray component g = min(C, M, Y) stay; C-g, M-g, Y-g scale.
    strength: all four channels scale together.
    """
    if mode == 'chroma':
        gray = min(cmyk[:3])
        return [half_up(100 * gray + (v - gray) * percent, 100) for v in cmyk[:3]] + [cmyk[3]]
    return [half_up(v * percent, 100) for v in cmyk]


def layout(mode, *, cmyk=None, start=None, end=None, channels='CM', step=1,
           cols=None, rows=7, count=None, steps=3, paper=(305, 505), margin=20, gap=3,
           patch_size=None, labels=True):
    if mode not in MODES:
        raise EngineError('input.mode', target='mode', value=mode)
    if not isinstance(labels, bool):
        raise EngineError('input.labels', target='labels', value=labels)
    label_space = LABEL_SPACE_MM if labels else 0
    if not isinstance(paper, (list, tuple)) or len(paper) != 2:
        raise EngineError('input.paper_count', target='paper', value=paper)
    paper = [number(v, 'paper') for v in paper]
    margin, gap = number(margin, 'margin'), number(gap, 'gap')
    width, height = paper[0] - 2 * margin, paper[1] - 2 * margin
    size = None if patch_size is None else number(patch_size, 'patch-size', 5)
    if width <= 0 or height <= label_space:
        raise EngineError('layout.paper_space', target='paper/margin', value=dict(paper=paper, margin=margin))
    settings = dict(mode=mode, paper=paper, margin=margin, gap=gap, patch_size=size)
    patches = []
    if mode == 'grid':
        cmyk = color(cmyk)
        if channels not in ('CM', 'CY', 'CK', 'MY', 'MK', 'YK'):
            raise EngineError('input.channels', target='channels', value=channels)
        step = integer(step, 'step', 1)
        cols, rows = integer(cols if cols is not None else 7, 'cols', 1), integer(rows, 'rows', 1)
        for r in range(rows):
            for c in range(cols):
                raw = cmyk.copy()
                raw['CMYK'.index(channels[0])] += (c - (cols - 1) // 2) * step
                raw['CMYK'.index(channels[1])] += ((rows - 1) // 2 - r) * step
                values = [min(100, max(0, v)) for v in raw]
                patches.append(dict(id=f'R{rows-r}C{c+1}', cmyk=values, raw=raw,
                                    clamped=raw != values, reference=(c == (cols-1)//2 and r == (rows-1)//2)))
        settings.update(cmyk=cmyk, channels=channels, step=step, cols=cols, rows=rows)
        stem = f'{color_name(cmyk)}_{channels}_s{step}'
    elif mode in SCALE_MODES:
        cmyk = color(cmyk)
        step, steps = integer(step, 'step', 1), integer(steps, 'steps', 1)
        if step * steps > 100:
            raise EngineError('input.scale_floor', target='step', value=dict(step=step, steps=steps))
        if mode == 'chroma' and max(cmyk[:3]) == min(cmyk[:3]):
            raise EngineError('input.no_chroma', target='cmyk', value=cmyk)
        if mode == 'strength' and not any(cmyk):
            raise EngineError('input.no_ink', target='cmyk', value=cmyk)
        count = 2 * steps + 1
        # Auto keeps the whole axis on one line when the patch size is automatic.
        auto_line = cols in (None, 'auto') and size is None
        cols = integer(count if auto_line else ramp_columns(cols, size, width, gap), 'cols', 1)
        rows = (count + cols - 1) // cols
        for i in range(count):
            percent = 100 + (i - steps) * step
            raw = scaled(mode, cmyk, percent)
            values = [min(100, v) for v in raw]
            patches.append(dict(id=f'{percent}%', percent=percent, cmyk=values, raw=raw,
                                clamped=raw != values, reference=percent == 100))
        settings.update(cmyk=cmyk, step=step, steps=steps, cols=cols)
        stem = f'{color_name(cmyk)}_{mode}_s{step}_n{count}'
    else:
        start, end = color(start), color(end)
        if start == end:
            raise EngineError('input.identical_endpoints', target='from/to', value=dict(start=start, end=end))
        count = integer(count, 'count', 2)
        cols = integer(ramp_columns(cols, size, width, gap), 'cols', 1)
        rows = (count + cols - 1) // cols
        for i in range(count):
            values = [(2 * (a * (count-1) + (b-a)*i) + count-1) // (2*(count-1)) for a, b in zip(start, end)]
            patches.append(dict(id=f'{i+1:02}', cmyk=values, endpoint='start' if i == 0 else 'end' if i == count-1 else ''))
        settings.update(start=start, end=end, count=count, cols=cols)
        stem = f'{color_name(start)}_to_{color_name(end)}_n{count}'
    automatic = size is None
    if automatic:
        size = min((width - (cols-1)*gap)/cols, (height - (rows-1)*gap)/rows - label_space)
        if size < 5:
            raise EngineError('layout.auto_small', target='patch_size', value=size)
    capacity_x = cols if automatic else capacity(width + gap, size + gap)
    capacity_y = rows if automatic else capacity(height + gap, size + label_space + gap)
    if min(capacity_x, capacity_y) < 1:
        raise EngineError('layout.patch_fit', target='patch_size', value=size)
    if mode != 'grid' and cols > capacity_x:
        raise EngineError('layout.columns', target='cols', value=cols, maximum=capacity_x)
    pages = []
    for top in range(0, rows, capacity_y):
        for left in range(0, cols, capacity_x):
            page = []
            for r in range(top, min(rows, top + capacity_y)):
                for c in range(left, min(cols, left + capacity_x)):
                    index = r * cols + c
                    if index >= len(patches):
                        continue
                    p = patches[index].copy()
                    p['rect_mm'] = [margin + (c-left)*(size+gap), paper[1]-margin-size-(r-top)*(size+label_space+gap), size, size]
                    if labels:
                        p['label'] = patch_label(p)
                        font_size = min(7, 7*size*mm/stringWidth(p['label'], LABEL_FONT, 7))
                        if font_size < MIN_LABEL_PT:
                            raise EngineError('layout.label_size', target='patch_size', value=size, minimum=MIN_LABEL_PT)
                        p['label_font_pt'] = font_size
                    page.append(p)
            pages.append(dict(patches=page, number=len(pages)+1))
    settings['labels'] = labels
    return dict(settings=settings, stem=stem, paper_mm=paper, pages=pages,
                warnings=[Message("warning.clamped", count=sum(p.get("clamped", False) for p in patches))] if any(p.get('clamped') for p in patches) else [])


def ramp_columns(cols, size, width, gap):
    """Row-wise modes: auto is 7 with auto size, otherwise as many as fit on one line."""
    if cols not in (None, 'auto'):
        return cols
    if size is None:
        return 7
    fit = capacity(width + gap, size + gap)
    if fit < 1:
        raise EngineError('layout.patch_fit', target='patch_size', value=size)
    return fit


def input_errors(mode, **values):
    """Return field-keyed errors using the same scalar validators as layout().

    Keys use argument names, with .index for CMYK and paper components.
    Cross-field/layout errors remain the responsibility of layout().
    """
    errors = {}
    def check(key, validator, *args):
        try:
            validator(*args)
        except ValueError as exc:
            exc.target = key
            errors[key] = exc
    for key in (('start', 'end') if mode == 'ramp' else ('cmyk',)):
        for i, value in enumerate(values[key]):
            check(f'{key}.{i}', integer, value, 'CMYK'[i], 0, 100)
    for i, value in enumerate(values['paper']):
        check(f'paper.{i}', number, value, 'paper')
    for key in ('margin', 'gap'):
        check(key, number, values[key], key)
    if values['patch_size'] is not None:
        check('patch_size', number, values['patch_size'], 'patch-size', 5)
    for key in MODE_INPUTS[mode]:
        if key == 'cols' and mode != 'grid' and values[key] == 'auto':
            continue
        check(key, integer, values[key], key, 2 if key == 'count' else 1)
    return errors


# Per-mode scalar inputs, in screen order; the color inputs are separate.
MODE_INPUTS = {'grid': ('step', 'cols', 'rows'), 'ramp': ('count', 'cols'),
               'chroma': ('step', 'steps', 'cols'), 'strength': ('step', 'steps', 'cols')}


MAX_NAME_LENGTH = 100
_NAME_FORBIDDEN = re.compile(r'[\\/:*?"<>|\x00-\x1f]')
_NAME_RESERVED = re.compile(r'(con|prn|aux|nul|com[1-9]|lpt[1-9])(\..*)?', re.IGNORECASE)


def file_name(value):
    """User file base name, or None for the automatic name.

    Names Windows cannot store are rejected, never rewritten. A trailing
    ".pdf" (any case) is dropped because the extension is added per file.
    """
    if value is None or value == '':
        return None
    name = value[:-4] if value.lower().endswith('.pdf') else value
    if name == '':
        raise EngineError('name.empty', target='name', value=value)
    if _NAME_FORBIDDEN.search(name):
        raise EngineError('name.characters', target='name', value=value)
    if name != name.strip():
        raise EngineError('name.spaces', target='name', value=value)
    if name.endswith('.'):
        raise EngineError('name.trailing_dot', target='name', value=value)
    if _NAME_RESERVED.fullmatch(name):
        raise EngineError('name.reserved', target='name', value=value, name=name)
    if len(name) > MAX_NAME_LENGTH:
        raise EngineError('name.length', target='name', value=value, maximum=MAX_NAME_LENGTH)
    return name


def output_names(document, name=None):
    """PDF names before filesystem collision handling; name overrides the stem."""
    count = len(document['pages'])
    base = file_name(name) or document['stem']
    return [base + (f'_{i+1:02}' if count > 1 else '') + '.pdf' for i in range(count)]


def patch_label(patch):
    """Printed CMYK line; identifiers remain separate manifest/GUI data."""
    suffix = ' *' if patch.get('reference') else ''
    if patch.get('endpoint'):
        suffix = ' >' if patch['endpoint'] == 'start' else ' <'
    return color_name(patch['cmyk']).replace('_', ' ') + suffix
