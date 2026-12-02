"""Frozen GUI entry point; optional offscreen packaging smoke checks.

Packaging checks run only with QT_QPA_PLATFORM=offscreen and a temporary
settings directory (CPM_OFFSCREEN_SMOKE_SETTINGS). With
CPM_OFFSCREEN_SMOKE_OUTPUT the frozen app also writes and verifies sample
PDFs through the bundled engine, records result.json there and exits with
0 (pass) or 2 (fail). Normal launches never take these paths.
"""
import json
import os
import sys
from pathlib import Path
from PySide6.QtCore import QTimer, QSettings
from PySide6.QtWidgets import QApplication
from color_patch_maker.gui.window import MainWindow, app_icon


def packaging_output_check(folder):
    """Bundled engine check: grid, ramp, split output, verify, decimal rejection."""
    from color_patch_maker.engine import layout
    from color_patch_maker.engine.pdf import export, verify
    folder = Path(folder)
    cases = {
        'grid': dict(mode='grid', cmyk=[40, 70, 20, 0], channels='CM', step=1, cols=7, rows=7),
        'ramp': dict(mode='ramp', start=[40, 70, 20, 0], end=[30, 75, 30, 5], count=11),
        'split': dict(mode='grid', cmyk=[40, 70, 20, 0], channels='CM', step=1, cols=7, rows=7, patch_size=50),
    }
    result = {'ok': False, 'pdfs': {}, 'rejected': []}
    for name, arguments in cases.items():
        files = export(layout(**arguments), folder / name)
        pdfs = files[::2]
        if (name == 'split') != (len(pdfs) > 1):
            raise AssertionError(f'{name}: unexpected PDF count {len(pdfs)}')
        for pdf, manifest in zip(pdfs, files[1::2]):
            verify(pdf, manifest)
        result['pdfs'][name] = len(pdfs)
    for decimal in ('40.5', '40.0'):
        try:
            layout('grid', cmyk=[decimal, 70, 20, 0])
        except ValueError:
            result['rejected'].append(decimal)
        else:
            raise AssertionError(f'decimal input accepted: {decimal}')
    result['ok'] = True
    return result


app = QApplication(sys.argv)
app.setWindowIcon(app_icon())
# Packaging checks use a temporary settings directory, never user settings.
offscreen = os.environ.get('QT_QPA_PLATFORM') == 'offscreen'
smoke_settings = os.environ.get('CPM_OFFSCREEN_SMOKE_SETTINGS') if offscreen else None
smoke_output = os.environ.get('CPM_OFFSCREEN_SMOKE_OUTPUT') if smoke_settings else None
if smoke_settings:
    QSettings.setDefaultFormat(QSettings.Format.IniFormat)
    QSettings.setPath(QSettings.Format.IniFormat, QSettings.Scope.UserScope, smoke_settings)
window = MainWindow()
window.show()
if smoke_output:
    def run_output_check():
        try:
            result = packaging_output_check(smoke_output)
        except Exception as exc:
            result = {'ok': False, 'error': f'{type(exc).__name__}: {exc}'}
        Path(smoke_output).mkdir(parents=True, exist_ok=True)
        (Path(smoke_output) / 'result.json').write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
        window.close()
        app.exit(0 if result['ok'] else 2)
    QTimer.singleShot(500, run_output_check)
elif smoke_settings:
    QTimer.singleShot(500, window.close)
sys.exit(app.exec())
