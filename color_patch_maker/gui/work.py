"""Open earlier output (DESIGN.md 5.2): read, check, confirm, then apply."""
from pathlib import Path
from PySide6.QtCore import QSignalBlocker
from PySide6.QtWidgets import QFileDialog
from color_patch_maker.engine.work import read_work, pdf_beside
from color_patch_maker.engine.pdf import verify
from .dialogs import MessageBox
from .language import error_text
from .settings import fields_from_values
from .sidebar import TAB_MODES


class WorkController:
    def __init__(self, window):
        self.window = window
        self.controller = window.controller
        self.t = window.t
        self.language = window.language
        self.widget = self.controller.widget

    def choose_file(self):
        start = self.widget('output_folder').text()
        path, _ = QFileDialog.getOpenFileName(self.window, self.t('work.title'), start, self.t('work.filter'))
        return path

    def open(self, path=None):
        output = self.controller.output
        if output.busy:
            return
        path = path or self.choose_file()
        if not path:
            return
        try:
            work = read_work(path)
        except ValueError as exc:
            # Unreadable or invalid: inputs stay as they are, no confirmation needed.
            output.status(self.t('work.open_failed', error=error_text(exc, self.language)))
            return
        if MessageBox.question(self.window, self.t('work.title'), self.t('work.confirm', file=Path(path).name),
                               MessageBox.StandardButton.Yes | MessageBox.StandardButton.No,
                               MessageBox.StandardButton.No) != MessageBox.StandardButton.Yes:
            return
        self.apply(work)
        lines = [self.t('work.opened', file=Path(path).name, page=self.controller.page_index + 1,
                        total=len(self.controller.document['pages']))]
        if not work['matches']:
            lines.append(self.t('work.mismatch'))
        pdf = pdf_beside(path)
        if pdf is None:
            lines.append(self.t('work.pdf_missing'))
        else:
            # One small page: checked here so the result always belongs to this opening.
            try:
                verify(pdf, path)
                lines.append(self.t('work.verified'))
            except Exception as exc:
                lines.append(self.t('work.verify_failed', error=error_text(exc, self.language)))
        output.status('\n'.join(lines))

    def apply(self, work):
        """Fill the opened mode's inputs and the shared layout; other tab and folder stay."""
        mode, arguments = work['mode'], work['arguments']
        texts = {}
        if mode == 'grid':
            texts.update({f'grid_cmyk_{c}': arguments['cmyk'][i] for i, c in enumerate('cmyk')})
            texts.update(grid_step=arguments['step'], grid_cols=arguments['cols'], grid_rows=arguments['rows'])
        elif mode != 'ramp':
            texts.update({f'{mode}_cmyk_{c}': arguments['cmyk'][i] for i, c in enumerate('cmyk')})
            texts.update({f'{mode}_{key}': arguments[key] for key in ('step', 'steps', 'cols')})
        else:
            texts.update({f'ramp_start_{c}': arguments['start'][i] for i, c in enumerate('cmyk')})
            texts.update({f'ramp_end_{c}': arguments['end'][i] for i, c in enumerate('cmyk')})
            texts.update(ramp_count=arguments['count'], ramp_cols=arguments['cols'])
        texts.update(fields_from_values({key: arguments[key] for key in ('paper', 'margin', 'gap', 'patch_size')}))
        texts['file_name'] = ''
        tabs = self.window.sidebar.tabs
        channels = self.widget('grid_channels')
        labels = self.widget('layout_labels')
        blockers = [QSignalBlocker(self.widget(name)) for name in texts] + [
            QSignalBlocker(tabs), QSignalBlocker(channels), QSignalBlocker(labels)]
        for name, value in texts.items():
            self.widget(name).setText(str(value))
        if mode == 'grid':
            channels.setCurrentText(arguments['channels'])
        labels.setChecked(arguments['labels'])
        tabs.setCurrentIndex(TAB_MODES.index(mode))
        del blockers
        self.window.sidebar.set_mode(tabs.currentIndex())
        self.controller.refresh()
        if self.controller.document and work['page_index'] < len(self.controller.document['pages']):
            self.controller.page_index = work['page_index']
            self.controller.show_page()
