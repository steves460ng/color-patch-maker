"""Persist only folder and shared layout; never color or mode inputs."""
from pathlib import Path
from PySide6.QtWidgets import QLineEdit, QCheckBox
from color_patch_maker.engine import validate_template, template_values

def fields_from_values(values):
    def text(value):
        if value is None:
            return 'auto'
        value = float(value)
        return str(int(value)) if value.is_integer() else str(value)
    return dict(zip(('layout_width', 'layout_height', 'layout_margin', 'layout_gap', 'layout_patch_size'),
                    map(text, [*values['paper'], values['margin'], values['gap'], values['patch_size']])))


def values_from_fields(values, labels=True):
    return dict(paper=[values['layout_width'], values['layout_height']],
                margin=values['layout_margin'], gap=values['layout_gap'],
                patch_size=None if values['layout_patch_size']=='auto' else values['layout_patch_size'],
                labels=labels)


def stored_bool(value, default=True):
    """QSettings may return bools or 'true'/'false' strings depending on the backend."""
    if isinstance(value, bool):
        return value
    return {'true': True, 'false': False}.get(str(value).lower(), default)


DEFAULTS = fields_from_values(template_values('default'))


def restore(window, settings):
    values = {name: str(settings.value(name,default)) for name,default in DEFAULTS.items()}
    labels = stored_bool(settings.value('layout_labels', True))
    try:
        validate_template(values_from_fields(values, labels))
    except (ValueError, TypeError, OverflowError):
        values, labels = DEFAULTS, True
    for name,value in values.items():
        window.findChild(QLineEdit,name).setText(value)
    window.findChild(QCheckBox,'layout_labels').setChecked(labels)
    folder = str(settings.value('output_folder',''))
    missing = bool(folder and not Path(folder).is_dir())
    window.findChild(QLineEdit,'output_folder').setText('' if missing else folder)
    return window.t('settings.missing_folder') if missing else ''


def save(window, settings):
    for name in [*DEFAULTS,'output_folder']:
        settings.setValue(name,window.findChild(QLineEdit,name).text())
    settings.setValue('layout_labels','true' if window.findChild(QCheckBox,'layout_labels').isChecked() else 'false')
    settings.sync()
