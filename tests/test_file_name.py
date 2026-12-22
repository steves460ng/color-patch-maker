"""2-9 user file names (DESIGN.md 5.1) and manifest schema 3."""
import os
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
import json
from pathlib import Path

import pytest
from PySide6.QtGui import QFont
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QWidget
from color_patch_maker.engine import MAX_NAME_LENGTH, file_name, layout, output_names
from color_patch_maker.engine.messages import EngineError
from color_patch_maker.engine.pdf import export, preview_paths, verify
from color_patch_maker.gui.window import MainWindow


@pytest.mark.parametrize('value,expected', [
    (None, None), ('', None), ('chart', 'chart'), ('내 카드', '내 카드'), ('chart.pdf', 'chart'),
    ('chart.PDF', 'chart'), ('v1.2', 'v1.2'), ('a.pdf.pdf', 'a.pdf'), ('console', 'console'),
    ('CON1', 'CON1'), ('x' * MAX_NAME_LENGTH, 'x' * MAX_NAME_LENGTH), ('a b', 'a b'),
])
def test_valid_names(value, expected):
    assert file_name(value) == expected


@pytest.mark.parametrize('value,code', [
    ('.pdf', 'name.empty'), ('.PDF', 'name.empty'),
    *[(f'a{c}b', 'name.characters') for c in '\\/:*?"<>|'],
    ('a\tb', 'name.characters'), ('a\x00b', 'name.characters'), ('a\x1fb', 'name.characters'),
    (' a', 'name.spaces'), ('a ', 'name.spaces'), ('   ', 'name.spaces'), ('a .pdf', 'name.spaces'),
    ('a.', 'name.trailing_dot'), ('a..pdf', 'name.trailing_dot'),
    ('con', 'name.reserved'), ('CON', 'name.reserved'), ('Nul.txt', 'name.reserved'), ('com1', 'name.reserved'),
    ('LPT9.pdf', 'name.reserved'), ('prn', 'name.reserved'), ('aux', 'name.reserved'),
    ('x' * (MAX_NAME_LENGTH + 1), 'name.length'),
])
def test_invalid_names_rejected_not_rewritten(value, code):
    with pytest.raises(EngineError) as caught:
        file_name(value)
    assert caught.value.code == code and caught.value.target == 'name'
    assert caught.value.render('ko') and caught.value.render('en').endswith('.')


def test_named_export_split_collision_and_manifest(tmp_path):
    doc = layout('grid', cmyk=[40, 70, 20, 0], patch_size=60)
    assert output_names(doc, 'v1.2 카드') == [f'v1.2 카드_{i:02}.pdf' for i in range(1, 5)]
    predicted = preview_paths(doc, tmp_path, 'v1.2 카드.pdf')
    first = export(doc, tmp_path, 'v1.2 카드.pdf')
    assert first == predicted
    assert [Path(p).name for p in first[::2]] == [f'v1.2 카드_{i:02}.pdf' for i in range(1, 5)]
    before = {p: Path(p).read_bytes() for p in first}
    second = export(doc, tmp_path, 'v1.2 카드')
    assert [Path(p).name for p in second[::2]] == [f'v1.2 카드_v2_{i:02}.pdf' for i in range(1, 5)]
    assert all(Path(p).read_bytes() == data for p, data in before.items())
    for pdf, manifest in zip(second[::2], second[1::2]):
        data = json.loads(Path(manifest).read_text(encoding='utf-8'))
        assert data['schema_version'] == 4 and data['auto_name'] == doc['stem'] == 'C40_M70_Y20_K0_CM_s1'
        assert verify(pdf, manifest)
    # Blank keeps the automatic name.
    assert [Path(p).name for p in export(doc, tmp_path / 'auto', '')[::2]][0] == 'C40_M70_Y20_K0_CM_s1_01.pdf'


def test_invalid_name_writes_nothing(tmp_path):
    doc = layout('grid', cmyk=[40, 70, 20, 0])
    with pytest.raises(EngineError):
        export(doc, tmp_path / 'out', 'a:b')
    assert not (tmp_path / 'out').exists()


def test_schema_2_manifest_still_verifies(tmp_path):
    files = export(layout('ramp', start=[40, 70, 20, 0], end=[30, 75, 30, 5], count=11), tmp_path)
    manifest = json.loads(Path(files[1]).read_text(encoding='utf-8'))
    del manifest['auto_name']
    manifest['schema_version'] = 2
    old = tmp_path / 'old.json'
    old.write_text(json.dumps(manifest), encoding='utf-8')
    assert verify(files[0], old)
    manifest['schema_version'] = 5
    old.write_text(json.dumps(manifest), encoding='utf-8')
    with pytest.raises(EngineError):
        verify(files[0], old)


@pytest.fixture(scope='module')
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def window(app):
    w = MainWindow(); w.show(); app.processEvents()
    yield w
    for _ in range(500):
        if not w.controller.output.busy:
            break
        QTest.qWait(10)
    w.close(); w.deleteLater(); app.processEvents()


def wid(w, name):
    return w.findChild(QWidget, name)


def wait_idle(w):
    for _ in range(500):
        QApplication.processEvents()
        if not w.controller.output.busy:
            return
        QTest.qWait(10)
    raise AssertionError('worker did not complete')


def test_gui_blank_name_uses_automatic_name(window, tmp_path):
    wid(window, 'output_folder').setText(str(tmp_path))
    assert wid(window, 'file_name').text() == ''
    assert wid(window, 'file_name').placeholderText() == 'C40_M70_Y20_K0_CM_s1'
    assert wid(window, 'filename_preview').text() == 'C40_M70_Y20_K0_CM_s1.pdf'
    wid(window, 'grid_cmyk_c').setText('41')
    assert wid(window, 'file_name').placeholderText() == 'C41_M70_Y20_K0_CM_s1'


def test_gui_name_does_not_rebuild_layout(window, tmp_path):
    wid(window, 'output_folder').setText(str(tmp_path))
    wid(window, 'layout_patch_size').setText('60')
    wid(window, 'next_page_button').click()
    patch = window.controller.document['pages'][1]['patches'][0]
    window.controller.select(patch)
    document = window.controller.document
    wid(window, 'file_name').setText('내 차트')
    assert window.controller.document is document and window.controller.page_index == 1
    assert window.controller.selected is patch
    assert wid(window, 'filename_preview').text() == '내 차트_01.pdf … 내 차트_04.pdf'


def test_gui_invalid_name_blocks_and_recovers(window, tmp_path):
    wid(window, 'output_folder').setText(str(tmp_path))
    assert wid(window, 'make_pdf_button').isEnabled()
    wid(window, 'file_name').setText('a:b')
    error = wid(window, 'file_name_error')
    assert error.isVisible() and '\\ / : * ? " < > |' in error.text()
    assert not wid(window, 'make_pdf_button').isEnabled()
    assert wid(window, 'filename_preview').text() == '–'
    # Settings changes keep the name error (refresh must not clear it).
    wid(window, 'grid_step').setText('2')
    assert error.isVisible() and not wid(window, 'make_pdf_button').isEnabled()
    wid(window, 'file_name').setText('ab')
    assert not error.isVisible() and wid(window, 'make_pdf_button').isEnabled()
    wid(window, 'file_name').setText('')
    assert not error.isVisible() and wid(window, 'make_pdf_button').isEnabled()


def test_gui_name_preview_without_folder(window):
    wid(window, 'output_folder').setText('')
    assert not wid(window, 'make_pdf_button').isEnabled()
    wid(window, 'file_name').setText('내 차트')
    assert wid(window, 'filename_preview').text() == '내 차트.pdf'
    wid(window, 'file_name').setText('a:b')
    assert wid(window, 'filename_preview').text() == '–'
    wid(window, 'file_name').setText('ab')
    assert wid(window, 'filename_preview').text() == 'ab.pdf'
    wid(window, 'file_name').setText('')
    assert wid(window, 'filename_preview').text() == 'C40_M70_Y20_K0_CM_s1.pdf'
    assert not wid(window, 'make_pdf_button').isEnabled()


def test_gui_named_output_twice(window, tmp_path):
    wid(window, 'output_folder').setText(str(tmp_path))
    wid(window, 'file_name').setText('내 차트.pdf')
    assert wid(window, 'filename_preview').text() == '내 차트.pdf'
    wid(window, 'make_pdf_button').click()
    assert not wid(window, 'file_name').isEnabled()
    wait_idle(window)
    assert wid(window, 'file_name').isEnabled()
    assert '내 차트.pdf' in wid(window, 'output_status').text()
    assert (tmp_path / '내 차트.pdf').exists() and (tmp_path / '내 차트.json').exists()
    assert wid(window, 'filename_preview').text() == '내 차트_v2.pdf'
    wid(window, 'make_pdf_button').click(); wait_idle(window)
    assert verify(tmp_path / '내 차트_v2.pdf', tmp_path / '내 차트_v2.json')
    assert wid(window, 'file_name').text() == '내 차트.pdf'


@pytest.mark.parametrize('language', ['ko', 'en'])
@pytest.mark.parametrize('family', ['DejaVu Sans', 'Noto Sans CJK KR'])
def test_name_error_keeps_notice_clearance(app, tmp_path, language, family):
    from PySide6.QtCore import QSettings
    settings = QSettings(str(tmp_path / 'lang.ini'), QSettings.Format.IniFormat)
    settings.setValue('language', language)
    w = MainWindow(settings)
    try:
        w.setFont(QFont(family, 10)); w.resize(1024, 720); w.show()
        wid(w, 'output_folder').setText(str(tmp_path))
        wid(w, 'file_name').setText('x' * (MAX_NAME_LENGTH + 1))
        app.processEvents(); QTest.qWait(30)
        assert wid(w, 'file_name_error').isVisible()
        panel = wid(w, 'warnings_panel'); viewport = w.sidebar.scroll.viewport()
        rect = panel.rect().translated(panel.mapTo(viewport, panel.rect().topLeft()))
        assert viewport.rect().contains(rect)
        assert viewport.height() - rect.bottom() - 1 >= 16
        assert (w.width(), w.height()) == (1024, 720)
    finally:
        w.close()
