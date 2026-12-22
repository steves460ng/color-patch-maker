"""2-10: label display off (DESIGN.md 3.6), menu bar and reopening work (5.2)."""
import os
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
import json
from pathlib import Path

import pikepdf
import pytest
from PySide6.QtCore import QSettings, Qt
from PySide6.QtGui import QKeySequence
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QWidget, QCheckBox
from color_patch_maker.engine import layout, template_values, validate_template
from color_patch_maker.engine.messages import EngineError
from color_patch_maker.engine.pdf import export, verify
from color_patch_maker.engine.work import read_work
from color_patch_maker.gui.window import MainWindow
from color_patch_maker.gui.dialogs import MessageBox
import color_patch_maker.gui.work as work_module

CARD = dict(paper=[85.6, 54], margin=2, gap=1)


def patches(doc):
    return [p for page in doc['pages'] for p in page['patches']]


def shown_text(pdf_path):
    with pikepdf.open(pdf_path) as pdf:
        return [str(args[0]) for args, op in pikepdf.parse_content_stream(pdf.pages[0]) if str(op) == 'Tj']


# ---------- engine: labels off ----------

def test_labels_off_same_values_no_label_space():
    on = layout('grid', cmyk=[40, 70, 20, 0], patch_size=30)
    off = layout('grid', cmyk=[40, 70, 20, 0], patch_size=30, labels=False)
    assert [(p['id'], p['cmyk'], p['reference']) for p in patches(on)] == [(p['id'], p['cmyk'], p['reference']) for p in patches(off)]
    assert on['stem'] == off['stem'] and off['settings']['labels'] is False and on['settings']['labels'] is True
    assert all('label' not in p and 'label_font_pt' not in p for p in patches(off))
    # Rows are patch + gap apart instead of patch + 6 mm + gap.
    ys = sorted({p['rect_mm'][1] for p in off['pages'][0]['patches']}, reverse=True)
    assert ys[0] - ys[1] == pytest.approx(30 + 3)
    ys_on = sorted({p['rect_mm'][1] for p in on['pages'][0]['patches']}, reverse=True)
    assert ys_on[0] - ys_on[1] == pytest.approx(30 + 6 + 3)
    # Height-bound automatic size grows by the label strip that is no longer needed.
    auto_on = layout('grid', cmyk=[40] * 4, cols=3, rows=9)['pages'][0]['patches'][0]['rect_mm'][2]
    auto_off = layout('grid', cmyk=[40] * 4, cols=3, rows=9, labels=False)['pages'][0]['patches'][0]['rect_mm'][2]
    assert auto_off > auto_on


@pytest.mark.parametrize('size,per_sheet', [(18, 8), (12, 18), (10, 28), (8, 45), (5, 104)])
def test_card_capacity_without_labels(size, per_sheet):
    doc = layout('grid', cmyk=[50] * 4, cols=15, rows=15, patch_size=size, labels=False, **CARD)
    assert len(doc['pages'][0]['patches']) == per_sheet


def test_small_patch_needs_labels_off():
    with pytest.raises(EngineError) as caught:
        layout('grid', cmyk=[40, 70, 20, 0], patch_size=8, **CARD)
    assert caught.value.code == 'layout.label_size'
    assert layout('grid', cmyk=[40, 70, 20, 0], patch_size=5, labels=False, **CARD)
    with pytest.raises(EngineError) as caught:
        layout('grid', cmyk=[40, 70, 20, 0], patch_size=4.99, labels=False, **CARD)
    assert caught.value.code == 'input.finite'


@pytest.mark.parametrize('value', ['false', 0, 1, None])
def test_labels_must_be_bool(value):
    with pytest.raises(EngineError) as caught:
        layout('grid', cmyk=[40] * 4, labels=value)
    assert caught.value.code == 'input.labels'


@pytest.mark.parametrize('mode,inputs', [('grid', dict(cmyk=[40, 70, 20, 0])),
                                         ('ramp', dict(start=[40, 70, 20, 0], end=[30, 75, 30, 5], count=11))])
def test_label_free_pdf_and_verify(tmp_path, mode, inputs):
    doc = layout(mode, **inputs, patch_size=8, labels=False, **CARD)
    files = export(doc, tmp_path)
    for pdf, manifest in zip(files[::2], files[1::2]):
        assert shown_text(pdf) == []
        data = json.loads(Path(manifest).read_text(encoding='utf-8'))
        assert data['settings']['labels'] is False and all('label' not in p for p in data['patches'])
        assert verify(pdf, manifest)


def test_verify_rejects_text_in_label_free_pdf(tmp_path):
    files = export(layout('grid', cmyk=[40] * 4, cols=2, rows=1, labels=False), tmp_path)
    with pikepdf.open(files[0], allow_overwriting_input=True) as pdf:
        content = pdf.pages[0].Contents.read_bytes() + b'\nBT /F1 7 Tf 1 0 0 1 10 10 Tm (C40 M40 Y40 K40) Tj ET'
        pdf.pages[0].Contents = pdf.make_stream(content)
        pdf.save(files[0])
    with pytest.raises(EngineError):
        verify(files[0], files[1])


def test_verify_rejects_label_data_or_bad_flag(tmp_path):
    files = export(layout('grid', cmyk=[40] * 4, cols=2, rows=1, labels=False), tmp_path)
    manifest = json.loads(Path(files[1]).read_text(encoding='utf-8'))
    for change in ('label', 'flag'):
        bad = json.loads(json.dumps(manifest))
        if change == 'label':
            bad['patches'][0]['label'] = 'C40 M40 Y40 K40'
        else:
            bad['settings']['labels'] = 'false'
        path = tmp_path / f'{change}.json'
        path.write_text(json.dumps(bad), encoding='utf-8')
        with pytest.raises(EngineError):
            verify(files[0], path)
    # A labelled PDF checked against a label-free manifest fails too.
    labelled = export(layout('grid', cmyk=[40] * 4, cols=2, rows=1), tmp_path / 'on')
    with pytest.raises(EngineError):
        verify(labelled[0], files[1])


def test_templates_carry_labels():
    assert template_values('default')['labels'] is True and template_values('card')['labels'] is True
    legacy = validate_template(dict(paper=[85.6, 54], margin=2, gap=1, patch_size=18))
    assert legacy['labels'] is True
    assert validate_template(dict(paper=[85.6, 54], margin=2, gap=1, patch_size=5, labels=False))['patch_size'] == 5
    with pytest.raises(EngineError):
        validate_template(dict(paper=[85.6, 54], margin=2, gap=1, patch_size=5, labels=True))
    with pytest.raises(EngineError):
        validate_template(dict(paper=[85.6, 54], margin=2, gap=1, patch_size=5, labels='no'))


# ---------- engine: read_work ----------

def manifests(files):
    return [f for f in files if f.endswith('.json')]


@pytest.mark.parametrize('mode,inputs', [
    ('grid', dict(cmyk=[0, 100, 20, 0], channels='MK', step=3, cols=4, rows=5)),
    ('ramp', dict(start=[40, 70, 20, 0], end=[30, 75, 30, 5], count=11)),
    ('ramp', dict(start=[40, 70, 20, 0], end=[30, 75, 30, 5], count=30, patch_size=8, labels=False, **CARD)),
    ('grid', dict(cmyk=[40, 70, 20, 0], patch_size=18, **CARD)),
])
def test_read_work_round_trip(tmp_path, mode, inputs):
    doc = layout(mode, **inputs)
    files = manifests(export(doc, tmp_path))
    for index, path in enumerate(files):
        before = Path(path).read_bytes()
        work = read_work(path)
        assert work['mode'] == mode and work['page_index'] == index and work['matches']
        assert work['document']['pages'] == doc['pages'] and work['arguments']['labels'] == doc['settings']['labels']
        assert Path(path).read_bytes() == before


def test_read_work_old_schema_means_labels(tmp_path):
    path = manifests(export(layout('grid', cmyk=[40] * 4), tmp_path))[0]
    data = json.loads(Path(path).read_text(encoding='utf-8'))
    for version in (1, 2):
        old = dict(data, schema_version=version)
        old.pop('auto_name')
        old['settings'] = {k: v for k, v in data['settings'].items() if k != 'labels'}
        target = tmp_path / f'v{version}.json'
        target.write_text(json.dumps(old), encoding='utf-8')
        work = read_work(target)
        assert work['arguments']['labels'] is True and work['matches']


def write(tmp_path, name, data):
    path = tmp_path / name
    path.write_text(data if isinstance(data, str) else json.dumps(data), encoding='utf-8')
    return path


@pytest.mark.parametrize('change,code', [
    (lambda m: m['settings'].update(cmyk=[40.5, 70, 20, 0]), 'input.integer'),
    (lambda m: m['settings'].update(cmyk=[40.0, 70, 20, 0]), 'input.integer'),
    (lambda m: m['settings'].update(cmyk=[101, 70, 20, 0]), 'input.range'),
    (lambda m: m['settings'].update(step=True), 'input.integer'),
    (lambda m: m['settings'].pop('rows'), 'work.missing'),
    (lambda m: m['settings'].pop('patch_size'), 'work.missing'),
    (lambda m: m['settings'].update(mode='other'), 'work.format'),
    (lambda m: m.update(schema_version=5), 'work.format'),
    (lambda m: m.update(schema_version='3'), 'work.format'),
    (lambda m: m.pop('settings'), 'work.format'),
    (lambda m: m['settings'].update(labels='false'), 'input.labels'),
    (lambda m: m['settings'].update(cmyk=None), 'input.color_count'),
    (lambda m: m['settings'].update(cmyk=123), 'input.color_count'),
    (lambda m: m['settings'].update(cmyk='1234'), 'input.color_count'),
    (lambda m: m['settings'].update(paper=None), 'input.paper_count'),
    (lambda m: m['settings'].update(paper={'305': 1, '505': 2}), 'input.paper_count'),
    (lambda m: m['settings'].update(margin=True), 'input.number'),
    (lambda m: m['settings'].update(paper=[True, 505]), 'input.number'),
])
def test_read_work_rejects(tmp_path, change, code):
    path = manifests(export(layout('grid', cmyk=[40, 70, 20, 0]), tmp_path / 'out'))[0]
    data = json.loads(Path(path).read_text(encoding='utf-8'))
    change(data)
    with pytest.raises(EngineError) as caught:
        read_work(write(tmp_path, 'bad.json', data))
    assert caught.value.code == code


def test_read_work_unreadable(tmp_path):
    for path, code in [(write(tmp_path, 'text.json', 'not json'), 'work.format'), (write(tmp_path, 'list.json', [1]), 'work.format'),
                       (tmp_path / 'missing.json', 'work.read')]:
        with pytest.raises(EngineError) as caught:
            read_work(path)
        assert caught.value.code == code
    (tmp_path / 'binary.json').write_bytes(b'\xff\xfe\x00')
    with pytest.raises(EngineError):
        read_work(tmp_path / 'binary.json')


def test_read_work_mismatch_still_opens(tmp_path):
    path = manifests(export(layout('grid', cmyk=[40, 70, 20, 0], patch_size=60), tmp_path / 'out'))[1]
    data = json.loads(Path(path).read_text(encoding='utf-8'))
    data['patches'][0]['cmyk'] = [0, 0, 0, 0]
    work = read_work(write(tmp_path, 'changed.json', data))
    assert not work['matches'] and work['page_index'] == 1
    data['page'] = 99
    work = read_work(write(tmp_path, 'page.json', data))
    assert not work['matches'] and work['page_index'] == 0


# ---------- GUI ----------

@pytest.fixture(scope='module')
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def window(app, tmp_path):
    w = MainWindow(QSettings(str(tmp_path / 'gui.ini'), QSettings.Format.IniFormat)); w.show(); app.processEvents()
    yield w
    w.close(); w.deleteLater(); app.processEvents()


def wid(w, name):
    return w.findChild(QWidget, name)


def test_menu_bar_and_corner(window):
    bar = window.menuBar()
    assert [a.text() for a in bar.actions()] == ['파일']
    action = window.open_work_action
    assert action.text() == '작업 열기…' and action.shortcut() == QKeySequence(QKeySequence.StandardKey.Open)
    corner = bar.cornerWidget(Qt.Corner.TopRightCorner)
    assert corner.isAncestorOf(wid(window, 'paper_info')) and corner.isAncestorOf(wid(window, 'language_selector'))
    assert wid(window, 'paper_info').text() == '305×505mm · DeviceCMYK'


def test_gui_label_checkbox(window):
    box = window.findChild(QCheckBox, 'layout_labels')
    assert box.isChecked() and box.text() == '패치 라벨 표시'
    wid(window, 'layout_width').setText('85.6'); wid(window, 'layout_height').setText('54')
    wid(window, 'layout_margin').setText('2'); wid(window, 'layout_gap').setText('1'); wid(window, 'layout_patch_size').setText('8')
    assert window.controller.document is None and '4.5' in wid(window, 'warning_list').text()
    box.setChecked(False)
    doc = window.controller.document
    assert doc and doc['settings']['labels'] is False and len(doc['pages']) == 2
    assert wid(window, 'layout_summary').text().endswith('· 라벨 없음')
    assert doc['pages'] == layout('grid', cmyk=[40, 70, 20, 0], patch_size=8, labels=False, **CARD)['pages']
    wid(window, 'reset_layout_button').click()
    assert box.isChecked() and wid(window, 'layout_template').currentData() == 'default'


def test_gui_labels_persist_and_template(app, tmp_path, monkeypatch):
    settings = QSettings(str(tmp_path / 'persist.ini'), QSettings.Format.IniFormat)
    w = MainWindow(settings)
    try:
        w.findChild(QCheckBox, 'layout_labels').setChecked(False)
        from color_patch_maker.gui.dialogs import InputDialog
        monkeypatch.setattr(InputDialog, 'getText', lambda *a: ('라벨 없는 기본', True))
        wid(w, 'save_template_button').click()
        assert json.loads(settings.value('layout_templates'))['라벨 없는 기본']['labels'] is False
        w.findChild(QCheckBox, 'layout_labels').setChecked(True)
        assert wid(w, 'layout_template').currentData() == 'default'
        combo = wid(w, 'layout_template'); index = combo.findData('user:라벨 없는 기본')
        combo.setCurrentIndex(index); combo.activated.emit(index)
        assert not w.findChild(QCheckBox, 'layout_labels').isChecked()
    finally:
        w.close()
    w = MainWindow(settings)
    try:
        assert not w.findChild(QCheckBox, 'layout_labels').isChecked()
        assert wid(w, 'layout_template').currentData() == 'user:라벨 없는 기본'
    finally:
        w.close()


def answer(monkeypatch, reply):
    calls = []
    def question(parent, title, prompt, buttons, default):
        calls.append(prompt)
        return MessageBox.StandardButton.Yes if reply else MessageBox.StandardButton.No
    monkeypatch.setattr(work_module.MessageBox, 'question', staticmethod(question))
    return calls


def test_open_work_applies_inputs(window, tmp_path, monkeypatch):
    files = export(layout('ramp', start=[10, 20, 30, 40], end=[50, 60, 70, 80], count=100, patch_size=8, labels=False, **CARD), tmp_path / 'out', '이전 작업')
    target = manifests(files)[1]
    wid(window, 'output_folder').setText(str(tmp_path))
    wid(window, 'grid_cmyk_c').setText('12')
    wid(window, 'file_name').setText('다른 이름')
    calls = answer(monkeypatch, True)
    window.work.open(target)
    assert calls == ['현재 입력을 이 작업의 값으로 바꿀까요?\n이전 작업_02.json']
    assert window.sidebar.tabs.currentIndex() == 1 and window.sidebar.mode_panels.currentIndex() == 1
    assert [wid(window, f'ramp_start_{c}').text() for c in 'cmyk'] == ['10', '20', '30', '40']
    assert [wid(window, f'ramp_end_{c}').text() for c in 'cmyk'] == ['50', '60', '70', '80']
    assert wid(window, 'ramp_count').text() == '100' and wid(window, 'ramp_cols').text() == '9'
    assert [wid(window, n).text() for n in ('layout_width', 'layout_height', 'layout_margin', 'layout_gap', 'layout_patch_size')] == ['85.6', '54', '2', '1', '8']
    assert not window.findChild(QCheckBox, 'layout_labels').isChecked()
    # Other tab, folder unchanged; file name back to automatic.
    assert wid(window, 'grid_cmyk_c').text() == '12' and wid(window, 'output_folder').text() == str(tmp_path)
    assert wid(window, 'file_name').text() == ''
    assert window.controller.page_index == 1 and wid(window, 'page_indicator').text() == '장 2 / 3'
    status = wid(window, 'output_status').text()
    assert '작업을 열었습니다: 이전 작업_02.json (장 2/3)' in status and 'PDF 역검사 통과' in status
    assert '다릅니다' not in status


def test_open_work_cancel_and_invalid(window, tmp_path, monkeypatch):
    target = manifests(export(layout('grid', cmyk=[1, 2, 3, 4]), tmp_path / 'out'))[0]
    before = {n: wid(window, n).text() for n in ('grid_cmyk_c', 'grid_cmyk_m', 'layout_width')}
    calls = answer(monkeypatch, False)
    window.work.open(target)
    assert len(calls) == 1 and {n: wid(window, n).text() for n in before} == before
    bad = write(tmp_path, 'bad.json', {'schema_version': 3, 'settings': {'mode': 'grid', 'cmyk': [40.5, 70, 20, 0], 'channels': 'CM',
                'step': 1, 'cols': 7, 'rows': 7, 'paper': [305, 505], 'margin': 20, 'gap': 3, 'patch_size': None}})
    window.work.open(str(bad))
    assert len(calls) == 1  # No confirmation for a file that cannot be opened.
    assert {n: wid(window, n).text() for n in before} == before
    status = wid(window, 'output_status').text()
    assert status.startswith('작업을 열 수 없습니다. 입력은 바뀌지 않았습니다.') and '정수' in status


def test_open_work_pdf_missing_or_changed(window, tmp_path, monkeypatch):
    files = export(layout('grid', cmyk=[40, 70, 20, 0]), tmp_path / 'out')
    answer(monkeypatch, True)
    Path(files[0]).rename(tmp_path / 'moved.pdf')
    window.work.open(files[1])
    assert '같은 이름의 PDF가 없어' in wid(window, 'output_status').text()
    files = export(layout('grid', cmyk=[40, 70, 20, 0]), tmp_path / 'changed')
    data = json.loads(Path(files[1]).read_text(encoding='utf-8'))
    data['patches'][0]['cmyk'] = [0, 0, 0, 0]
    Path(files[1]).write_text(json.dumps(data), encoding='utf-8')
    window.work.open(files[1])
    status = wid(window, 'output_status').text()
    assert '다시 계산한 배치가 매니페스트와 다릅니다' in status and 'PDF 역검사 실패' in status


def test_open_work_menu_uses_file_dialog_and_lock(window, tmp_path, monkeypatch):
    target = manifests(export(layout('grid', cmyk=[5, 6, 7, 8]), tmp_path / 'out'))[0]
    answer(monkeypatch, True)
    seen = []
    monkeypatch.setattr(work_module.QFileDialog, 'getOpenFileName', lambda parent, title, start, filters: (seen.append((title, filters)) or (target, filters)))
    window.open_work_action.trigger()
    assert seen == [('작업 열기', '매니페스트 JSON (*.json)')] and wid(window, 'grid_cmyk_c').text() == '5'
    window.controller.output.lock(True)
    assert not window.open_work_action.isEnabled()
    window.controller.output.lock(False)
    assert window.open_work_action.isEnabled()
    monkeypatch.setattr(work_module.QFileDialog, 'getOpenFileName', lambda *a: ('', ''))
    wid(window, 'grid_cmyk_c').setText('9')
    window.open_work_action.trigger()
    assert wid(window, 'grid_cmyk_c').text() == '9'


@pytest.mark.parametrize('language', ['ko', 'en'])
def test_notice_clearance_with_menu_bar_and_open_status(app, tmp_path, monkeypatch, language):
    from PySide6.QtGui import QFont
    settings = QSettings(str(tmp_path / 'clear.ini'), QSettings.Format.IniFormat)
    settings.setValue('language', language)
    w = MainWindow(settings)
    try:
        w.setFont(QFont('DejaVu Sans', 10)); w.resize(1024, 720); w.show()
        target = manifests(export(layout('grid', cmyk=[40, 70, 20, 0], patch_size=60), tmp_path / 'out'))[2]
        answer(monkeypatch, True)
        w.window().work.open(target)
        w.findChild(QCheckBox, 'layout_labels')  # present in both languages
        app.processEvents(); QTest.qWait(30)
        panel = wid(w, 'warnings_panel'); viewport = w.sidebar.scroll.viewport()
        rect = panel.rect().translated(panel.mapTo(viewport, panel.rect().topLeft()))
        assert viewport.rect().contains(rect) and viewport.height() - rect.bottom() - 1 >= 16
        assert (w.width(), w.height()) == (1024, 720)
        assert wid(w, 'output_status').text()
    finally:
        w.close()
