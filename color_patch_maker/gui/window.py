"""Main window composition and input/preview controller."""
from pathlib import Path
from PySide6.QtCore import QSettings, Qt
from PySide6.QtGui import QIcon, QAction, QKeySequence
from .settings import restore, save
from .language import normalize_preference, resolve_language, translator
from color_patch_maker.engine.messages import t
from PySide6.QtWidgets import QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QLabel
from .sidebar import Sidebar, WheelSafeComboBox, named
from .preview import Preview
from .controller import Controller
from .work import WorkController

ICON_PATH = Path(__file__).with_name('resources') / 'app.ico'


def app_icon():
    """Application icon shared by the window, taskbar and the built executable."""
    return QIcon(str(ICON_PATH))


class MainWindow(QMainWindow):
    def __init__(self, settings=None, locale_name=None):
        super().__init__()
        self.settings = settings if settings is not None else QSettings('ColorPatchMaker', 'ColorPatchMaker')
        self.language_preference = normalize_preference(self.settings.value('language', 'auto'))
        self.locale_name = locale_name
        self.language = resolve_language(self.language_preference, self.locale_name)
        self.t = translator(self.language)
        self.setObjectName('main_window')
        self.setWindowTitle(self.t('app.title'))
        self.setWindowIcon(app_icon())
        self.setMinimumSize(1024, 720)
        self.resize(1200, 800)
        # The menu bar replaces the former title row (DESIGN.md 4.1): menus on the
        # left, paper information and the language selector in its right corner.
        menu_bar = self.menuBar()
        menu_bar.setObjectName('menu_bar')
        file_menu = menu_bar.addMenu(self.t('menu.file'))
        file_menu.setObjectName('file_menu')
        self.open_work_action = QAction(self.t('menu.open_work'), self)
        self.open_work_action.setObjectName('open_work_action')
        self.open_work_action.setShortcut(QKeySequence(QKeySequence.StandardKey.Open))
        file_menu.addAction(self.open_work_action)
        corner = QWidget(menu_bar)
        header = QHBoxLayout(corner)
        header.setContentsMargins(0, 0, 8, 0)
        header.addWidget(named(QLabel('–'), 'paper_info'))
        self.language_combo = named(WheelSafeComboBox(), 'language_selector')
        self.language_combo.setAccessibleName(self.t('language.title'))
        self.language_combo.addItem(self.t('language.auto'), 'auto')
        self.language_combo.addItem(t('language.ko', 'ko'), 'ko')
        self.language_combo.addItem(t('language.en', 'en'), 'en')
        self.language_combo.setCurrentIndex(self.language_combo.findData(self.language_preference))
        header.addWidget(self.language_combo)
        menu_bar.setCornerWidget(corner, Qt.Corner.TopRightCorner)
        central = QWidget()
        box = QVBoxLayout(central)
        box.setContentsMargins(12, 4, 12, 6)
        columns = QHBoxLayout()
        columns.setSpacing(12)
        self.sidebar = Sidebar(self.t)
        self.preview = Preview(self.t)
        columns.addWidget(self.sidebar)
        columns.addWidget(self.preview, 1)
        box.addLayout(columns, 1)
        self.setCentralWidget(central)
        for before, after in zip(self.sidebar.focus_widgets, self.sidebar.focus_widgets[1:]):
            QWidget.setTabOrder(before, after)
        self.setStyleSheet('''
            QWidget { font-size: 12px; }
            QGroupBox { font-weight: bold; border: 1px solid #c5cbd2;
                        border-radius: 5px; margin-top: 7px; padding-top: 5px; }
            QGroupBox::title { subcontrol-origin: margin; left: 9px; }
            QTabBar::tab { padding: 10px 10px; }
            QScrollArea { border: none; }
            QPushButton { min-height: 28px; }
        ''')
        self.restore_notice = restore(self, self.settings)
        self.controller = Controller(self)
        self.work = WorkController(self)
        self.open_work_action.triggered.connect(self.work.open)
        self.language_combo.currentIndexChanged.connect(self.change_language)

    def change_language(self):
        self.language_preference = self.language_combo.currentData()
        self.settings.setValue('language', self.language_preference)
        self.settings.sync()
        restart_notice = self.t('language.restart')
        if resolve_language(self.language_preference, self.locale_name) != self.language:
            self.controller.output.status(restart_notice)
        elif self.controller.widget('output_status').text() == restart_notice:
            self.controller.output.status('')

    def closeEvent(self, event):
        if self.controller.output.busy:
            self.controller.output.status(self.t('output.close_busy'))
            event.ignore()
            return
        save(self, self.settings)
        event.accept()
