"""Chroma and strength modes (DESIGN.md 3.7): ratio patches around the input color."""
import os
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
import json
from pathlib import Path

import pytest
from PySide6.QtCore import QSettings
from PySide6.QtWidgets import QApplication, QWidget, QCheckBox
from color_patch_maker.engine import layout, input_errors
from color_patch_maker.engine.messages import EngineError
from color_patch_maker.engine.pdf import export, verify
from color_patch_maker.engine.work import read_work
from color_patch_maker.gui.window import MainWindow
from color_patch_maker.gui.dialogs import MessageBox
import color_patch_maker.gui.work as work_module


def patches(doc):
    return [p for page in doc['pages'] for p in page['patches']]


def values(doc):
    return [p['cmyk'] for p in patches(doc)]


# DESIGN.md 3.7 example table: C40 M70 Y20 K0, step 10, 5 steps each side (50%..150%).
CHROMA = [[30, 45, 20, 0], [32, 50, 20, 0], [34, 55, 20, 0], [36, 60, 20, 0], [38, 65, 20, 0], [40, 70, 20, 0],
          [42, 75, 20, 0], [44, 80, 20, 0], [46, 85, 20, 0], [48, 90, 20, 0], [50, 95, 20, 0]]
STRENGTH = [[20, 35, 10, 0], [24, 42, 12, 0], [28, 49, 14, 0], [32, 56, 16, 0], [36, 63, 18, 0], [40, 70, 20, 0],
            [44, 77, 22, 0], [48, 84, 24, 0], [52, 91, 26, 0], [56, 98, 28, 0], [60, 100, 30, 0]]


@pytest.mark.parametrize('mode,expected', [('chroma', CHROMA), ('strength', STRENGTH)])
def test_example_values(mode, expected):
    doc = layout(mode, cmyk=[40, 70, 20, 0], step=10, steps=5)
    assert values(doc) == expected
    ps = patches(doc)
    assert [p['id'] for p in ps] == [f'{v}%' for v in range(50, 151, 10)]
    assert [p['percent'] for p in ps] == list(range(50, 151, 10))
    reference = [p for p in ps if p['reference']]
    assert len(reference) == 1 and reference[0] is ps[5] and reference[0]['cmyk'] == [40, 70, 20, 0]
    assert reference[0]['label'] == 'C40 M70 Y20 K0 *'
    assert doc['stem'] == f'C40_M70_Y20_K0_{mode}_s10_n11'
    assert doc['settings'] == dict(mode=mode, paper=[305.0, 505.0], margin=20.0, gap=3.0, patch_size=None,
                                   cmyk=[40, 70, 20, 0], step=10, steps=5, cols=11, labels=True)


def test_chroma_keeps_gray_component_and_k():
    doc = layout('chroma', cmyk=[90, 15, 75, 10], step=10, steps=5)
    for p in patches(doc):
        assert p['cmyk'][1] == 15 and p['cmyk'][3] == 10  # M is the gray component here.
    # Exactly 0%: the gray component in all three channels.
    zero = layout('chroma', cmyk=[40, 70, 20, 5], step=25, steps=4)
    assert values(zero)[0] == [20, 20, 20, 5] and values(zero)[-1] == [60, 100, 20, 5]


def test_strength_scales_all_channels_down_to_paper():
    doc = layout('strength', cmyk=[90, 15, 75, 10], step=50, steps=2)
    assert values(doc) == [[0, 0, 0, 0], [45, 8, 38, 5], [90, 15, 75, 10], [100, 23, 100, 15], [100, 30, 100, 20]]


def test_half_up_rounding():
    # 15 x 90% = 13.5 -> 14 and 15 x 110% = 16.5 -> 17 (0.5 rounds up, never banker's rounding).
    doc = layout('strength', cmyk=[15, 15, 15, 15], step=10, steps=1)
    assert values(doc) == [[14] * 4, [15] * 4, [17] * 4]
    # Chroma: gray 20, color part 15 -> 20 + 15 x 0.9 = 33.5 -> 34.
    assert values(layout('chroma', cmyk=[35, 20, 20, 0], step=10, steps=1))[0] == [34, 20, 20, 0]


@pytest.mark.parametrize('mode', ['chroma', 'strength'])
def test_clamping_warns_and_keeps_raw(mode):
    doc = layout(mode, cmyk=[90, 15, 75, 10], step=10, steps=5)
    ps = patches(doc)
    clamped = [p for p in ps if p['clamped']]
    assert len(clamped) == 4 and all(p['percent'] >= 120 for p in clamped)
    assert all(max(p['raw']) > 100 and p['cmyk'] == [min(100, v) for v in p['raw']] for p in clamped)
    assert [w.code for w in doc['warnings']] == ['warning.clamped'] and doc['warnings'][0].values == {'count': 4}
    assert all(0 <= v <= 100 for p in ps for v in p['cmyk'])
    assert not layout(mode, cmyk=[40, 70, 20, 0], step=10, steps=3)['warnings']


@pytest.mark.parametrize('mode', ['chroma', 'strength'])
def test_decreasing_half_and_ramp(mode):
    """With an exact lowest-ratio color the lower half equals a ramp to it (DESIGN.md 3.7)."""
    for cmyk in ([40, 70, 20, 0], [90, 15, 75, 10]):
        lower = values(layout(mode, cmyk=cmyk, step=10, steps=5))[:6][::-1]
        assert values(layout('ramp', start=cmyk, end=lower[-1], count=6)) == lower
    # Strength of C3 at 50% is 1.5 -> 2: the ramp starts from the rounded end and differs by 1.
    lower = values(layout('strength', cmyk=[3, 97, 51, 22], step=10, steps=5))[:6][::-1]
    ramp = values(layout('ramp', start=[3, 97, 51, 22], end=lower[-1], count=6))
    assert ramp != lower and all(abs(a - b) <= 1 for x, y in zip(ramp, lower) for a, b in zip(x, y))


@pytest.mark.parametrize('mode,cmyk,code', [
    ('chroma', [40, 70, 20, 0], None),
    ('chroma', [30, 30, 30, 10], 'input.no_chroma'),
    ('strength', [30, 30, 30, 10], None),
    ('strength', [0, 0, 0, 0], 'input.no_ink'),
    ('chroma', [0, 0, 0, 0], 'input.no_chroma'),
])
def test_input_without_anything_to_change(mode, cmyk, code):
    if code is None:
        assert layout(mode, cmyk=cmyk)
        return
    with pytest.raises(EngineError) as caught:
        layout(mode, cmyk=cmyk)
    assert caught.value.code == code


@pytest.mark.parametrize('kwargs,code', [
    (dict(step=30, steps=4), 'input.scale_floor'),
    (dict(step=101, steps=1), 'input.scale_floor'),
    (dict(step='10.5'), 'input.integer'),
    (dict(step=10.0), 'input.integer'),
    (dict(step=0), 'input.minimum'),
    (dict(steps=0), 'input.minimum'),
    (dict(steps='2.0'), 'input.integer'),
    (dict(cmyk=[40.5, 70, 20, 0]), 'input.integer'),
    (dict(cmyk=[101, 70, 20, 0]), 'input.range'),
    (dict(cols=0), 'input.minimum'),
])
@pytest.mark.parametrize('mode', ['chroma', 'strength'])
def test_rejects_bad_inputs(mode, kwargs, code):
    arguments = dict(cmyk=[40, 70, 20, 0], step=10, steps=3)
    arguments.update(kwargs)
    with pytest.raises(EngineError) as caught:
        layout(mode, **arguments)
    assert caught.value.code == code


def test_step_times_steps_may_reach_exactly_100():
    assert patches(layout('strength', cmyk=[40, 70, 20, 0], step=20, steps=5))[0]['cmyk'] == [0, 0, 0, 0]


def test_layout_one_line_auto_and_row_split():
    auto = layout('chroma', cmyk=[40, 70, 20, 0], step=5, steps=5)
    assert len(auto['pages']) == 1 and auto['settings']['cols'] == 11
    assert len({p['rect_mm'][1] for p in patches(auto)}) == 1  # one line, base in the middle
    # Too many patches on one line for 4.5 pt labels: the usual label error.
    with pytest.raises(EngineError) as caught:
        layout('chroma', cmyk=[40, 70, 20, 0], step=5, steps=8)
    assert caught.value.code == 'layout.label_size'
    assert layout('chroma', cmyk=[40, 70, 20, 0], step=5, steps=8, labels=False)['settings']['cols'] == 17
    # Patch size given: as many as fit on one line, then rows, then single-page PDFs by row.
    card = layout('strength', cmyk=[40, 70, 20, 0], step=10, steps=5, patch_size=18, paper=[85.6, 54], margin=2, gap=1)
    assert card['settings']['cols'] == 4 and [len(p['patches']) for p in card['pages']] == [8, 3]
    assert [p['id'] for p in patches(card)] == [f'{v}%' for v in range(50, 151, 10)]
    with pytest.raises(EngineError) as caught:
        layout('strength', cmyk=[40, 70, 20, 0], cols=5, patch_size=18, paper=[85.6, 54], margin=2, gap=1)
    assert caught.value.code == 'layout.columns' and caught.value.values == {'maximum': 4}
    rows = layout('chroma', cmyk=[40, 70, 20, 0], steps=5, cols=4)
    assert len(rows['pages']) == 1 and len({p['rect_mm'][1] for p in patches(rows)}) == 3


@pytest.mark.parametrize('cols', ['auto', None])
@pytest.mark.parametrize('mode,inputs', [
    ('ramp', dict(start=[40, 70, 20, 0], end=[30, 75, 30, 5], count=5)),
    ('chroma', dict(cmyk=[40, 70, 20, 0], step=10, steps=3)),
    ('strength', dict(cmyk=[40, 70, 20, 0], step=10, steps=3)),
])
def test_oversized_patch_with_auto_cols_raises_patch_fit(mode, inputs, cols):
    with pytest.raises(EngineError) as caught:
        layout(mode, **inputs, cols=cols, patch_size=100, paper=[85.6, 54], margin=2, gap=1)
    assert caught.value.code == 'layout.patch_fit' and caught.value.target == 'patch_size'


@pytest.mark.parametrize('mode', ['chroma', 'strength'])
def test_input_errors_keys(mode):
    errors = input_errors(mode, cmyk=['40.5', 70, 20, 0], step='1.5', steps='0', cols='auto',
                          paper=[305, 505], margin=20, gap=3, patch_size=None)
    assert set(errors) == {'cmyk.0', 'step', 'steps'}
    assert not input_errors(mode, cmyk=[40, 70, 20, 0], step=10, steps=3, cols='auto',
                            paper=[305, 505], margin=20, gap=3, patch_size=None)
    assert set(input_errors(mode, cmyk=[40, 70, 20, 0], step=10, steps=3, cols='x',
                            paper=[305, 505], margin=20, gap=3, patch_size=None)) == {'cols'}


@pytest.mark.parametrize('mode', ['chroma', 'strength'])
@pytest.mark.parametrize('labels', [True, False])
def test_export_verify_and_reopen(tmp_path, mode, labels):
    doc = layout(mode, cmyk=[90, 15, 75, 10], step=10, steps=5, patch_size=18, paper=[85.6, 54], margin=2, gap=1, labels=labels)
    files = export(doc, tmp_path)
    assert [Path(f).name for f in files] == [f'C90_M15_Y75_K10_{mode}_s10_n11_0{i}.{ext}' for i in (1, 2) for ext in ('pdf', 'json')]
    for pdf, manifest in zip(files[::2], files[1::2]):
        assert verify(pdf, manifest)
        data = json.loads(Path(manifest).read_text(encoding='utf-8'))
        assert data['schema_version'] == 4 and data['settings']['mode'] == mode and data['settings']['steps'] == 5
    work = read_work(files[3])
    assert work['mode'] == mode and work['matches'] and work['page_index'] == 1
    assert work['arguments'] == dict(cmyk=[90, 15, 75, 10], step=10, steps=5, cols=4, paper=[85.6, 54.0], margin=2.0,
                                     gap=1.0, patch_size=18.0, labels=labels)
    # Tampered values are detected by the reverse check.
    data = json.loads(Path(files[1]).read_text(encoding='utf-8'))
    data['patches'][0]['cmyk'][0] += 1
    Path(files[1]).write_text(json.dumps(data), encoding='utf-8')
    with pytest.raises(EngineError):
        verify(files[0], files[1])


@pytest.mark.parametrize('change,code', [
    (lambda m: m.update(schema_version=3), 'work.format'),  # schema 3 has no ratio modes
    (lambda m: m['settings'].pop('steps'), 'work.missing'),
    (lambda m: m['settings'].update(step=10.5), 'input.integer'),
    (lambda m: m['settings'].update(steps=0), 'input.minimum'),
    (lambda m: m['settings'].update(step=60, steps=2), 'input.scale_floor'),
])
def test_reopen_rejects(tmp_path, change, code):
    files = export(layout('chroma', cmyk=[40, 70, 20, 0], step=10, steps=3), tmp_path / 'out')
    data = json.loads(Path(files[1]).read_text(encoding='utf-8'))
    change(data)
    path = tmp_path / 'bad.json'
    path.write_text(json.dumps(data), encoding='utf-8')
    with pytest.raises(EngineError) as caught:
        read_work(path)
    assert caught.value.code == code


# ---------- GUI ----------

@pytest.fixture(scope='module')
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def window(app, tmp_path):
    settings = QSettings(str(tmp_path / 'settings.ini'), QSettings.Format.IniFormat)
    settings.setValue('language', 'ko')
    w = MainWindow(settings)
    w.show()
    app.processEvents()
    yield w
    w.close()
    w.deleteLater()
    app.processEvents()


def wid(w, name):
    return w.findChild(QWidget, name)


@pytest.mark.parametrize('tab,mode', [(2, 'chroma'), (3, 'strength')])
def test_tab_shows_panel_and_matches_engine(window, app, tab, mode):
    s = window.sidebar
    s.tabs.setCurrentIndex(tab)
    app.processEvents()
    assert s.mode == mode and wid(window, f'{mode}_panel').isVisible()
    assert not s.grid_panel.isVisible() and not s.ramp_panel.isVisible()
    assert s.use_base.isVisible() and not s.ramp_actions.isVisible()
    expected = layout(mode, cmyk=[40, 70, 20, 0], step=10, steps=3)
    assert window.controller.document['pages'] == expected['pages']
    assert window.preview.paper.patches == expected['pages'][0]['patches']
    assert wid(window, 'summary_patch_count').text() == '7'
    assert wid(window, 'file_name').placeholderText() == f'C40_M70_Y20_K0_{mode}_s10_n7'
    wid(window, f'{mode}_cmyk_c').setText('90')
    wid(window, f'{mode}_cmyk_m').setText('15')
    wid(window, f'{mode}_cmyk_y').setText('75')
    wid(window, f'{mode}_steps').setText('5')
    assert wid(window, 'warning_list').text() == '4개 패치 0/100 고정'
    # Grid inputs stay as they were.
    assert wid(window, 'grid_cmyk_c').text() == '40'


@pytest.mark.parametrize('values,part', [
    ({'chroma_cmyk_m': '40', 'chroma_cmyk_y': '40', 'chroma_cmyk_c': '40'}, '색 성분'),
    ({'chroma_step': '40'}, '100을 넘습니다'),
])
def test_cross_field_errors_shown(window, app, values, part):
    window.sidebar.tabs.setCurrentIndex(2)
    for name, value in values.items():
        wid(window, name).setText(value)
    assert part in wid(window, 'warning_list').text() and window.controller.document is None


@pytest.mark.parametrize('language', ['ko', 'en'])
def test_four_tabs_fit_without_scrolling(app, tmp_path, language):
    settings = QSettings(str(tmp_path / f'{language}.ini'), QSettings.Format.IniFormat)
    settings.setValue('language', language)
    w = MainWindow(settings)
    try:
        w.resize(1024, 720)
        w.show()
        app.processEvents()
        tabs = w.sidebar.tabs
        assert tabs.count() == 4
        assert all(tabs.tabRect(i).right() < tabs.width() for i in range(4))
        assert sum(tabs.tabSizeHint(i).width() for i in range(4)) <= tabs.width()
    finally:
        w.close()


def test_open_chroma_work(window, app, tmp_path, monkeypatch):
    files = export(layout('chroma', cmyk=[90, 15, 75, 10], step=5, steps=4, labels=False), tmp_path / 'out')
    monkeypatch.setattr(work_module.MessageBox, 'question',
                        staticmethod(lambda *a: MessageBox.StandardButton.Yes))
    wid(window, 'grid_cmyk_c').setText('12')
    wid(window, 'strength_cmyk_c').setText('13')
    window.work.open(files[1])
    assert window.sidebar.tabs.currentIndex() == 2 and window.sidebar.mode_panels.currentIndex() == 2
    assert [wid(window, f'chroma_cmyk_{c}').text() for c in 'cmyk'] == ['90', '15', '75', '10']
    assert [wid(window, f'chroma_{k}').text() for k in ('step', 'steps', 'cols')] == ['5', '4', '9']
    assert not window.findChild(QCheckBox, 'layout_labels').isChecked()
    assert wid(window, 'grid_cmyk_c').text() == '12' and wid(window, 'strength_cmyk_c').text() == '13'
    assert window.controller.document['pages'] == read_work(files[1])['document']['pages']
    assert 'PDF 역검사 통과' in wid(window, 'output_status').text()


@pytest.mark.parametrize('language', ['ko', 'en'])
@pytest.mark.parametrize('wide', [False, True])
def test_scale_panels_fit_like_ramp(app, tmp_path, language, wide):
    """All mode pages share the largest page's size, so the new panels must not be the largest.

    `wide` imitates the Windows CI fallback font (about 12 px per character): with it the first
    English version ("Steps each side" in a three-field row, 18 px tab padding) made the settings
    wider than the viewport and the four tabs wider than the tab bar.
    """
    settings = QSettings(str(tmp_path / f'{language}.ini'), QSettings.Format.IniFormat)
    settings.setValue('language', language)
    w = MainWindow(settings)
    try:
        if wide:
            from PySide6.QtGui import QFontDatabase
            if 'DejaVu Sans Mono' not in QFontDatabase.families():
                pytest.skip('wide-font stand-in needs DejaVu Sans Mono; real fonts are checked by wide=False')
            w.setStyleSheet(w.styleSheet() + "QWidget { font-family: 'DejaVu Sans Mono'; font-size: 20px; }")
        w.resize(1024, 720); w.show(); app.processEvents()
        tabs = w.sidebar.tabs
        for index in [*range(tabs.count()), 0]:  # polish every page with the current style
            tabs.setCurrentIndex(index); app.processEvents()
        stack = w.sidebar.mode_panels
        pages = [stack.widget(i) for i in range(stack.count())]
        widths = [page.minimumSizeHint().width() for page in pages]
        assert max(widths[2:]) <= widths[1], widths
        heights = [page.heightForWidth(stack.width()) if page.hasHeightForWidth() else page.sizeHint().height() for page in pages]
        assert max(heights[2:]) + 30 <= heights[1], heights
        assert sum(tabs.tabSizeHint(i).width() for i in range(tabs.count())) <= tabs.width()
        assert wid(w, 'chroma_cols').toolTip() and wid(w, 'strength_cols').toolTip()
    finally:
        w.close()
