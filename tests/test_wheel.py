"""Mouse wheel scrolls the settings; it never changes a selected option (DESIGN.md 4.3)."""
import os
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
import pytest
from PySide6.QtCore import QPoint, QPointF, QSettings, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QComboBox, QTabBar
from color_patch_maker.gui.window import MainWindow


@pytest.fixture
def window(tmp_path):
    app = QApplication.instance() or QApplication([])
    w = MainWindow(QSettings(str(tmp_path / 'settings.ini'), QSettings.Format.IniFormat), 'ko_KR')
    w.resize(1024, 720)
    w.show()
    w.sidebar.layout_toggle.setChecked(True)
    app.processEvents()
    yield w
    w.close()
    w.deleteLater()
    app.processEvents()


def wheel(widget, delta):
    """Like a real wheel: only system-originated events reach the parents when ignored."""
    window = widget.window()
    position = QPointF(widget.mapTo(window, widget.rect().center()))
    assert window.childAt(position.toPoint()) is widget
    QTest.wheelEvent(window.windowHandle(), position, QPoint(0, delta))
    QApplication.processEvents()


@pytest.mark.parametrize('focused', [False, True])
@pytest.mark.parametrize('delta', [-120, 120])
@pytest.mark.parametrize('name', ['grid_channels', 'layout_template', 'language_selector'])
def test_wheel_keeps_combo_value(window, name, delta, focused):
    combo = window.findChild(QComboBox, name)
    combo.setCurrentIndex(1)  # An option on both sides, so either direction could change it.
    if name != 'language_selector':
        window.sidebar.scroll.ensureWidgetVisible(combo)
    if focused:
        combo.setFocus()
    QApplication.processEvents()
    assert combo.count() > 1 and combo.currentIndex() == 1
    wheel(combo, delta)
    assert combo.currentIndex() == 1


@pytest.mark.parametrize('delta', [-120, 120])
def test_wheel_keeps_mode_tab(window, delta):
    tabs = window.findChild(QTabBar, 'mode_tabs')
    tabs.setCurrentIndex(1)
    QApplication.processEvents()
    wheel(tabs, delta)
    assert tabs.currentIndex() == 1


@pytest.mark.parametrize('name', ['grid_channels', 'layout_template'])
def test_wheel_over_combo_scrolls_settings(window, name):
    bar = window.sidebar.scroll.verticalScrollBar()
    assert bar.maximum() > 0
    combo = window.findChild(QComboBox, name)
    window.sidebar.scroll.ensureWidgetVisible(combo)
    QApplication.processEvents()
    before = bar.value()
    assert before < bar.maximum()
    wheel(combo, -120)
    assert bar.value() > before


def test_keyboard_still_changes_options(window):
    combo = window.findChild(QComboBox, 'grid_channels')
    QTest.keyClick(combo, Qt.Key.Key_Down)
    assert combo.currentIndex() == 1
    tabs = window.findChild(QTabBar, 'mode_tabs')
    QTest.keyClick(tabs, Qt.Key.Key_Right)
    assert tabs.currentIndex() == 1
