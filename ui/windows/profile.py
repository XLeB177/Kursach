"""Личный профиль, тема и история заказов."""
from pathlib import Path

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QDialog, QFrame, QHBoxLayout, QMessageBox, QVBoxLayout, QWidget

from services import auth
from services.permissions import RIGHTS, ROLE_NAMES, allowed
from ui.widgets.common import button, combo, guarded, label, line
from ui.widgets.files import choose_image, copy_image, discard_image
from ui.widgets.images import avatar_pixmap
from ui.windows.orders import OrdersPage


class ProfilePage(QWidget):
    def __init__(self, parent, user, theme, set_theme, on_update):
        super().__init__(parent)
        self.user = user
        self.on_update = on_update
        self.source = None
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(16)
        body = QHBoxLayout()
        body.setSpacing(24)
        outer.addLayout(body)
        self.name = line(user["name"])
        self.phone = line(user["phone"])
        email = line(user["email"])
        email.setReadOnly(True)
        avatar_column = QVBoxLayout()
        avatar_column.setSpacing(8)
        self.avatar = label("")
        self.avatar.setPixmap(avatar_pixmap(user["avatar_path"], user["name"], 112))
        avatar_column.addWidget(self.avatar, alignment=Qt.AlignmentFlag.AlignHCenter)
        avatar_column.addWidget(button("Изменить аватар", self.choose, icon_name="image"))
        self.file_name = label("")
        self.file_name.setWordWrap(True)
        self.file_name.hide()
        avatar_column.addWidget(self.file_name)
        body.addLayout(avatar_column)

        contacts = QVBoxLayout()
        contacts.setSpacing(8)
        for title, field in (("Имя", self.name), ("Телефон", self.phone), ("Электронная почта", email)):
            caption = label(title, "fieldLabel")
            caption.setBuddy(field)
            field.setAccessibleName(title)
            contacts.addWidget(caption)
            contacts.addWidget(field)
        contacts.addWidget(button("Сохранить профиль", self.save, True))
        body.addLayout(contacts, 1)

        style = combo([("Светлая тема", "light"), ("Тёмная тема", "dark")], theme)
        style.setAccessibleName("Тема оформления")
        style.currentIndexChanged.connect(lambda: set_theme(style.currentData()))
        if user["role"] == "client":
            self.header_action = style
            avatar_column.addWidget(button("Мои заказы", self.orders, icon_name="orders"),
                                    alignment=Qt.AlignmentFlag.AlignLeft)
        else:
            avatar_column.addWidget(style)
            rights_panel = QFrame()
            rights_panel.setObjectName("contentPanel")
            rights_panel.setMinimumWidth(204)
            rights_panel.setMaximumWidth(320)
            rights = QVBoxLayout(rights_panel)
            rights.setContentsMargins(16, 16, 16, 16)
            rights.setSpacing(8)
            heading = label("Роль и права доступа", "subheading")
            heading.setWordWrap(True)
            rights.addWidget(heading)
            rights.addWidget(label(ROLE_NAMES[user["role"]], "fieldLabel"))
            for action, (description, _) in RIGHTS.items():
                if allowed(user["role"], action):
                    permission = label(f"•  {description}")
                    permission.setWordWrap(True)
                    rights.addWidget(permission)
            rights.addStretch()
            body.addWidget(rights_panel, 1)
        avatar_column.addStretch()
        contacts.addStretch()
        outer.addStretch()

    def choose(self):
        if path := choose_image(self):
            self.source = path
            self.file_name.setText(Path(path).name)
            self.file_name.show()

    @guarded
    def save(self):
        new_path = copy_image(self.source, "avatars", limit=2 * 1024 * 1024) if self.source else None
        try:
            profile = auth.save_profile(
                self.user["id"], self.name.text(), self.phone.text(), new_path or self.user["avatar_path"],
            )
        except Exception:
            discard_image(new_path)
            raise
        previous = self.user["avatar_path"]
        self.user = profile
        if new_path and previous:
            old_path = Path(previous)
            if old_path.parent.as_posix() == "assets/avatars" and old_path.name != ".gitkeep":
                discard_image(previous)
        self.source = None
        self.file_name.clear()
        self.file_name.hide()
        self.avatar.setPixmap(avatar_pixmap(profile["avatar_path"], profile["name"], 112))
        self.name.setText(profile["name"])
        self.phone.setText(profile["phone"] or "")
        self.on_update(profile)
        QMessageBox.information(self, "Профиль", "Изменения сохранены")

    def orders(self):
        dialog = QDialog(self)
        dialog.setWindowTitle("Ваши заказы")
        dialog.resize(930, 475)
        layout = QVBoxLayout(dialog)
        layout.setContentsMargins(24, 20, 24, 20)
        layout.setSpacing(16)
        layout.addWidget(label("Ваши заказы", "heading"))
        layout.addWidget(OrdersPage(dialog, self.user["id"], own=True))
        dialog.exec()
