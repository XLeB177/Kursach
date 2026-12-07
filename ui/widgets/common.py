"""Общие поля, таблицы и обработка ошибок интерфейса."""
import logging
from functools import wraps

from psycopg2 import Error as DatabaseError
from PyQt6.QtCore import QSize, Qt
from PyQt6.QtGui import QIcon, QPainter
from PyQt6.QtWidgets import (
    QComboBox, QDialog, QDialogButtonBox, QFormLayout, QHBoxLayout, QHeaderView,
    QLabel, QLineEdit, QListView, QMessageBox, QPushButton, QSpinBox, QStyle, QStyleOptionComboBox, QStyleOptionSpinBox,
    QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget,
)

from services.validators import ValidationError
from ui.widgets.images import icon

logger = logging.getLogger(__name__)


def attempt(parent, operation, *args, **kwargs):
    try:
        return True, operation(*args, **kwargs)
    except DatabaseError as exc:
        logger.warning("Ошибка PostgreSQL (%s)", exc.pgcode or type(exc).__name__)
        message = "Не удалось выполнить операцию с базой данных. Проверьте подключение и повторите попытку."
    except ValidationError as exc:
        message = str(exc)
    except ValueError as exc:
        message = str(exc)
    except OSError:
        message = "Не удалось прочитать или сохранить файл"
    QMessageBox.warning(parent, "Не удалось выполнить действие", message)
    return False, None


def guarded(fn):
    @wraps(fn)
    def wrapper(self, *args, **kwargs):
        return attempt(self, fn, self, *args, **kwargs)[1]
    return wrapper


def button(text, callback, primary=False, *, icon_name=None):
    control = QPushButton(text)
    if icon_name:
        control.setIcon(icon(icon_name))
        control.setIconSize(QSize(17, 17))
    if primary:
        control.setProperty("primary", True)
    control.clicked.connect(lambda: callback())
    return control


def icon_button(text, icon_name, callback):
    control = button("", callback, icon_name=icon_name)
    control.setAccessibleName(text)
    control.setToolTip(text)
    control.setObjectName("iconAction")
    control.setFixedWidth(36)
    return control


def label(text, name=None):
    control = QLabel()
    control.setTextFormat(Qt.TextFormat.PlainText)
    control.setText(str(text))
    if name:
        control.setObjectName(name)
    return control


def line(value="", placeholder="", *, search=False):
    widget = QLineEdit(str(value) if value is not None else "")
    widget.setPlaceholderText(placeholder)
    if search:
        widget.addAction(icon("search"), QLineEdit.ActionPosition.LeadingPosition)
    return widget


class StyledComboBox(QComboBox):
    def paintEvent(self, event):
        super().paintEvent(event)
        option = QStyleOptionComboBox()
        self.initStyleOption(option)
        arrow = self.style().subControlRect(
            QStyle.ComplexControl.CC_ComboBox, option, QStyle.SubControl.SC_ComboBoxArrow, self,
        )
        painter = QPainter(self)
        glyph = icon("chevron").pixmap(16, 16)
        painter.drawPixmap(arrow.center().x() - 7, arrow.center().y() - 7, glyph)


class StyledSpinBox(QSpinBox):
    def paintEvent(self, event):
        super().paintEvent(event)
        if self.buttonSymbols() == QSpinBox.ButtonSymbols.NoButtons:
            return

        option = QStyleOptionSpinBox()
        self.initStyleOption(option)
        painter = QPainter(self)
        for control, name in ((QStyle.SubControl.SC_SpinBoxUp, "chevron-up"),
                              (QStyle.SubControl.SC_SpinBoxDown, "chevron")):
            area = self.style().subControlRect(QStyle.ComplexControl.CC_SpinBox, option, control, self)
            mode = QIcon.Mode.Normal if self.isEnabled() else QIcon.Mode.Disabled
            glyph = icon(name).pixmap(13, 13, mode)
            painter.drawPixmap(area.center().x() - 6, area.center().y() - 6, glyph)


def combo(choices, current=None):
    widget = StyledComboBox()
    widget.setView(QListView(widget))
    for text, value in choices:
        widget.addItem(text, value)
    index = widget.findData(current)
    if index >= 0:
        widget.setCurrentIndex(index)
    return widget


def money(amount):
    return f"{amount:,.2f}".replace(",", " ").replace(".", ",") + " ₽"


def date(value):
    return value.strftime("%d.%m.%Y %H:%M")


def confirm(parent, text):
    return QMessageBox.question(parent, "Подтверждение", text) == QMessageBox.StandardButton.Yes


TABLE_ROW_HEIGHT = 48
TABLE_CONTROL_ROW_HEIGHT = 64
NUMBER_COLUMNS = {"Цена", "Количество", "Сумма"}
CENTERED_COLUMNS = {"ID", "Фото", "Аватар", "Чек", "Действия"}
FIXED_COLUMN_WIDTHS = {"Фото": 72, "Аватар": 68, "Чек": 170, "Действия": 122}


def table_alignment(heading):
    if heading in NUMBER_COLUMNS:
        return Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
    if heading in CENTERED_COLUMNS:
        return Qt.AlignmentFlag.AlignCenter
    return Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter


def table(headers, stretch=None):
    widget = QTableWidget(0, len(headers))
    widget.setHorizontalHeaderLabels(headers)
    for index, heading in enumerate(headers):
        widget.horizontalHeaderItem(index).setTextAlignment(table_alignment(heading))
    widget.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
    widget.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
    widget.setAlternatingRowColors(True)
    widget.setWordWrap(True)
    widget.verticalHeader().setMinimumSectionSize(TABLE_ROW_HEIGHT)
    widget.verticalHeader().setDefaultSectionSize(TABLE_ROW_HEIGHT)
    widget.verticalHeader().hide()
    widget.horizontalHeader().setMinimumHeight(40)
    header = widget.horizontalHeader()
    header.setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
    for index, name in enumerate(headers):
        if name in FIXED_COLUMN_WIDTHS:
            header.setSectionResizeMode(index, QHeaderView.ResizeMode.Fixed)
            header.resizeSection(index, FIXED_COLUMN_WIDTHS[name])
    if stretch is None:
        widget.horizontalHeader().setStretchLastSection(True)
    else:
        widget.horizontalHeader().setSectionResizeMode(stretch, QHeaderView.ResizeMode.Stretch)
    return widget


def fill(widget, rows):
    widget.setRowCount(0)
    control_rows = []
    for row, values in enumerate(rows):
        if any(isinstance(value, QWidget) for value in values):
            control_rows.append(row)
        widget.insertRow(row)
        for column, value in enumerate(values):
            if isinstance(value, QWidget):
                if type(value) in (QWidget, QLabel):
                    value.setProperty("tableCell", True)
                widget.setCellWidget(row, column, value)
            else:
                item = QTableWidgetItem(str(value) if value is not None else "—")
                item.setTextAlignment(table_alignment(widget.horizontalHeaderItem(column).text()))
                item.setToolTip(item.text())
                widget.setItem(row, column, item)
    widget.resizeRowsToContents()
    for row in control_rows:
        widget.setRowHeight(row, max(TABLE_CONTROL_ROW_HEIGHT, widget.rowHeight(row)))


def actions(*buttons):
    widget = QWidget()
    layout = QHBoxLayout(widget)
    layout.setContentsMargins(8, 4, 8, 4)
    layout.setSpacing(8)
    for control in buttons:
        layout.addWidget(control)
    return widget


class Form(QDialog):
    def __init__(self, parent, title, save):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.setMinimumWidth(450)
        self.outer = QVBoxLayout(self)
        self.outer.setContentsMargins(24, 24, 24, 24)
        self.outer.setSpacing(16)
        self.form = QFormLayout()
        self.form.setSpacing(12)
        self.outer.addLayout(self.form)
        self.controls = QDialogButtonBox(QDialogButtonBox.StandardButton.Save |
                                         QDialogButtonBox.StandardButton.Cancel)
        self.controls.button(QDialogButtonBox.StandardButton.Save).setText("Сохранить")
        self.controls.button(QDialogButtonBox.StandardButton.Cancel).setText("Отмена")
        self.outer.addWidget(self.controls)
        self.controls.accepted.connect(lambda: self.submit(save))
        self.controls.rejected.connect(self.reject)

    def submit(self, save):
        if attempt(self, save)[0]:
            self.accept()
