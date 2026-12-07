"""Окна входа и регистрации."""
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QColor, QKeySequence, QPainter, QShortcut
from PyQt6.QtWidgets import QCheckBox, QFrame, QHBoxLayout, QLineEdit, QStackedWidget, QVBoxLayout, QWidget

from services import auth
from ui.widgets.common import button, guarded, label, line
from ui.widgets.images import AUTH_BACKGROUND, load_pixmap, set_logo_on_label


class AuthBackground(QWidget):
    def __init__(self, photo):
        super().__init__()
        self.photo = photo

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.fillRect(self.rect(), QColor("#112f2c"))
        if self.photo is not None:
            scaled = self.photo.scaled(
                self.size(), Qt.AspectRatioMode.KeepAspectRatioByExpanding,
                Qt.TransformationMode.SmoothTransformation,
            )
            painter.drawPixmap((self.width() - scaled.width()) // 2,
                               (self.height() - scaled.height()) // 2, scaled)
            painter.fillRect(self.rect(), QColor(10, 25, 23, 120))


class AuthWindow(QStackedWidget):
    def __init__(self, on_login):
        super().__init__()
        self.on_login = on_login
        self.background = load_pixmap(AUTH_BACKGROUND)
        self.addWidget(self.page(False))
        self.addWidget(self.page(True))
        self.currentChanged.connect(self.focus_email)
        self.focus_email(0)

    def focus_email(self, index):
        self.widget(index).findChild(QLineEdit).setFocus()

    def page(self, registration):
        page = AuthBackground(self.background)
        page.setObjectName("authPage")
        outer = QVBoxLayout(page)
        outer.setAlignment(Qt.AlignmentFlag.AlignCenter)
        panel = QFrame()
        panel.setObjectName("authPanel")
        panel.setFixedWidth(480 if registration else 420)
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(32, 24, 32, 24)
        layout.setSpacing(12)
        logo = label("", "brand")
        set_logo_on_label(logo, 82)
        logo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(logo)
        title = label("Регистрация" if registration else "Вход в систему", "heading")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(title)
        email = line(placeholder="Электронная почта")
        password = line(placeholder="Пароль")
        password.setEchoMode(QLineEdit.EchoMode.Password)
        for field in (email, password):
            field.setAccessibleName(field.placeholderText())
        fields = [email, password]
        layout.addWidget(email)
        if registration:
            confirmation = line(placeholder="Подтверждение пароля")
            confirmation.setAccessibleName(confirmation.placeholderText())
            confirmation.setEchoMode(QLineEdit.EchoMode.Password)
            consent = QCheckBox("Согласие на обработку персональных данных")
            passwords = QHBoxLayout()
            passwords.setSpacing(8)
            passwords.addWidget(password, 1)
            passwords.addWidget(confirmation, 1)
            layout.addLayout(passwords)
            layout.addWidget(consent)
            fields.extend((confirmation, consent))

            def submit():
                self.register(email, password, confirmation, consent)
        else:
            layout.addWidget(password)
            self.email = email

            def submit():
                self.login(email, password)

        for before, after in zip(fields, fields[1:]):
            down = QShortcut(QKeySequence(Qt.Key.Key_Down), before)
            down.setContext(Qt.ShortcutContext.WidgetShortcut)
            down.activated.connect(after.setFocus)
            up = QShortcut(QKeySequence(Qt.Key.Key_Up), after)
            up.setContext(Qt.ShortcutContext.WidgetShortcut)
            up.activated.connect(before.setFocus)

        password.returnPressed.connect(submit)
        if registration:
            confirmation.returnPressed.connect(submit)
        layout.addWidget(button("Зарегистрироваться" if registration else "Войти", submit, True))
        switch = button(
            "Уже есть аккаунт? Войти" if registration else "Нет аккаунта? Зарегистрироваться",
            lambda: self.setCurrentIndex(0 if registration else 1),
        )
        switch.setObjectName("authLink")
        layout.addWidget(switch, alignment=Qt.AlignmentFlag.AlignHCenter)
        outer.addWidget(panel)
        return page

    @guarded
    def login(self, email, password):
        user = auth.login(email.text(), password.text(), remember_client=True)
        password.clear()
        self.on_login(user)

    @guarded
    def register(self, email, password, confirmation, consent):
        user = auth.register(email.text(), password.text(), confirmation.text(), consent.isChecked())
        self.email.setText(user["email"])
        for field in (email, password, confirmation):
            field.clear()
        consent.setChecked(False)
        self.setCurrentIndex(0)
