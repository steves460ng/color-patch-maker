"""Capture GUI states with temporary settings/output; no real preferences touched."""
import argparse
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event
from PySide6.QtWidgets import QApplication, QWidget
from PySide6.QtCore import Qt, QSettings
from PySide6.QtTest import QTest
from color_patch_maker.gui.window import MainWindow
import color_patch_maker.gui.output as output
import color_patch_maker.engine.pdf as pdf

parser = argparse.ArgumentParser()
parser.add_argument('--language', choices=['ko', 'en'], default='ko')
language = parser.parse_args().language
app = QApplication([])
folder = Path('docs/ui/screens') / ('en' if language=='en' else '')
folder.mkdir(parents=True, exist_ok=True)
for path in folder.glob('*.png'):
    path.unlink()

def wait_for(predicate):
    for _ in range(500):
        app.processEvents()
        if predicate():return
        QTest.qWait(10)
    raise RuntimeError('Capture worker timeout')

with TemporaryDirectory() as temp:
    for width,height in [(1024,720),(1600,900)]:
        for state in ['grid','clamped','invalid','split','ramp','chroma','strength','selected','generating','completed','failure','templates','card','unlabeled']:
            root=Path(temp)/f'{width}-{state}';root.mkdir()
            settings=QSettings(str(root/'settings.ini'),QSettings.Format.IniFormat)
            settings.setValue('language',language)
            window=MainWindow(settings)
            window.resize(width,height);window.show()
            def field(name,value):window.findChild(QWidget,name).setText(str(value))
            field('output_folder',root)
            if state=='clamped':field('grid_cmyk_c',0);field('grid_cmyk_m',100)
            elif state=='invalid':field('grid_cmyk_c','40.5')
            elif state=='split':
                field('layout_patch_size',60)
                window.findChild(QWidget,'next_page_button').click()
            elif state=='ramp':window.sidebar.tabs.setCurrentIndex(1)
            elif state=='chroma':window.sidebar.tabs.setCurrentIndex(2)
            elif state=='strength':window.sidebar.tabs.setCurrentIndex(3)
            elif state=='unlabeled':
                # Card sheet with labels off and 10 mm patches (DESIGN.md 3.6).
                for name,text in [('layout_width',85.6),('layout_height',54),('layout_margin',2),('layout_gap',1),('layout_patch_size',10)]:
                    field(name,text)
                window.findChild(QWidget,'layout_labels').setChecked(False)
                window.sidebar.layout_toggle.setChecked(True)
                app.processEvents()
                window.sidebar.scroll.ensureWidgetVisible(window.findChild(QWidget,'layout_labels'))
            elif state in ('templates','card'):
                combo=window.findChild(QWidget,'layout_template')
                combo.setCurrentIndex(combo.findData('card'))
                combo.activated.emit(combo.currentIndex())
                if state=='templates':
                    window.sidebar.layout_toggle.setChecked(True)
                    app.processEvents()
                    window.sidebar.scroll.ensureWidgetVisible(combo)
                else:
                    window.findChild(QWidget,'next_page_button').click()
            app.processEvents();QTest.qWait(40)
            if state=='selected':
                paper=window.preview.paper
                QTest.mouseClick(paper,Qt.MouseButton.LeftButton,pos=paper.patch_rect(paper.patches[3]).center().toPoint())
            original_export,original_verify=output.export,pdf.verify
            gate=Event();started=Event()
            try:
                if state=='generating':
                    # Hold a real export until its progress screen is captured.
                    def delayed(document,folder,name=None):
                        started.set()
                        if not gate.wait(10):raise RuntimeError('Capture timeout')
                        return original_export(document,folder,name)
                    output.export=delayed
                elif state=='failure':
                    # Deterministic verification failure after writing output.
                    def failed_verify(*args):raise ValueError('역검사 실패 확인용 오류' if language=='ko' else 'Verification failure for capture')
                    pdf.verify=failed_verify
                if state in ('generating','completed','failure'):
                    window.controller.output.start()
                    wait_for(started.is_set if state=='generating' else lambda:not window.controller.output.busy)
                app.processEvents();QTest.qWait(40)
                assert window.grab().save(str(folder/f'{width}x{height}-{state}.png'))
            finally:
                gate.set()
                wait_for(lambda:not window.controller.output.busy)
                output.export,pdf.verify=original_export,original_verify
                window.close();window.deleteLater();app.processEvents()
