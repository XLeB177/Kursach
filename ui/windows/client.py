"""Витрина магазина, карточки и корзина клиента."""
from PyQt6.QtCore import QSignalBlocker, Qt, QTimer
from PyQt6.QtWidgets import (
    QFrame, QGridLayout, QHBoxLayout, QLayout, QMessageBox, QScrollArea, QSpinBox, QStackedWidget,
    QVBoxLayout, QWidget,
)

from services import inventory, order_flow
from services.calculations import totals
from ui.widgets.common import (
    StyledSpinBox, actions, attempt, button, combo, confirm, fill, guarded, icon_button, label, line, money, table,
)
from ui.widgets.images import banner_pixmap, icon, load_pixmap, product_pixmap

TIMES = [("До 30 мин", (0, 30)), ("31–60 мин", (30, 60)),
         ("61–120 мин", (60, 120)), ("Более 120 мин", (120, None))]


class CatalogPage(QWidget):
    def __init__(self, parent, actor_id, mode, navigate):
        super().__init__(parent)
        self.actor_id = actor_id
        self.mode = mode
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        self.views = QStackedWidget()
        layout.addWidget(self.views)
        self.catalog = QWidget()
        self.views.addWidget(self.catalog)
        self.detail = None
        self.card_grid = None
        self.cards = []
        self.card_columns = 0
        self.category_panel = None
        self.outer = QVBoxLayout(self.catalog)
        self.outer.setContentsMargins(0, 0, 0, 0)
        self.outer.setSpacing(12)
        self.search = line(placeholder="Поиск по названию или описанию", search=True)
        self.search.setObjectName("catalogSearch")
        self.category = self.players = self.duration = self.age = None
        if mode == "Главная":
            banner = QFrame()
            banner.setObjectName("banner")
            banner.setMinimumHeight(216)
            content = QHBoxLayout(banner)
            content.setContentsMargins(24, 20, 24, 20)
            content.setSpacing(24)
            copy = QVBoxLayout()
            copy.setAlignment(Qt.AlignmentFlag.AlignVCenter)
            title = label("Настольные игры для всей семьи", "bannerTitle")
            title.setWordWrap(True)
            copy.addWidget(title)
            copy.addWidget(button("Перейти в каталог", lambda: navigate("Каталог"), True),
                           alignment=Qt.AlignmentFlag.AlignLeft)
            content.addLayout(copy, 1)
            pixmap = banner_pixmap()
            if pixmap is not None:
                artwork = label("")
                artwork.setPixmap(pixmap)
                content.addWidget(artwork, alignment=Qt.AlignmentFlag.AlignVCenter)
            self.outer.addWidget(banner)
            self.outer.addWidget(label("Популярные игры", "sectionHeading"))
        else:
            self.outer.addWidget(self.search)
        self.timer = QTimer(self, interval=260, singleShot=True)
        self.timer.timeout.connect(self.refresh)
        self.search.textChanged.connect(lambda: self.timer.start())
        self.results = QHBoxLayout()
        self.results.setSpacing(12)
        if mode == "Каталог":
            self.add_filters()
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.results.addWidget(self.scroll, 1)
        self.outer.addLayout(self.results, 1)
        self.refresh()

    def add_filters(self):
        group = QHBoxLayout()
        group.setSpacing(12)
        self.players = combo([("Все", None)] + [(str(n), n) for n in range(1, 6)] + [("6 и более", 6)])
        self.duration = combo([("Все", None)] + TIMES)
        self.age = combo([("Все", None)] + [(f"{n}+", n) for n in (3, 6, 8, 10, 12, 14, 16)])
        for title, widget in (
            ("Количество игроков", self.players), ("Время игры", self.duration), ("Возраст", self.age),
        ):
            field = QVBoxLayout()
            field.setSpacing(5)
            caption = label(title, "fieldLabel")
            caption.setBuddy(widget)
            widget.setAccessibleName(title)
            field.addWidget(caption)
            field.addWidget(widget)
            group.addLayout(field, 1)
            widget.currentIndexChanged.connect(lambda: self.refresh())
        self.outer.addLayout(group)

        category_panel = QFrame()
        category_panel.setObjectName("contentPanel")
        self.category_panel = category_panel
        category_panel.setFixedWidth(156)
        category_row = QVBoxLayout(category_panel)
        category_row.setContentsMargins(12, 12, 12, 12)
        category_row.setSpacing(8)
        category_row.addWidget(label("Категории", "subheading"))
        choices = [{"name": "Все", "id": None}, *inventory.read_categories(self.actor_id)]
        self.category_buttons = []
        for index, category in enumerate(choices):
            control = button(category["name"], lambda item=category: self.select_category(item["id"]))
            control.setProperty("category", True)
            control.setCheckable(True)
            control.setChecked(index == 0)
            self.category_buttons.append((category["id"], control))
            category_row.addWidget(control)
        category_row.addStretch()
        self.results.addWidget(category_panel)

    def select_category(self, category_id):
        self.category = category_id
        for key, control in self.category_buttons:
            control.setChecked(key == category_id)
        self.refresh()

    @guarded
    def refresh(self):
        filters = {"search": self.search.text(), "popular": self.mode == "Главная"}
        if self.players:
            filters.update(category=self.category, players=self.players.currentData(),
                           play_time=self.duration.currentData(), age=self.age.currentData())
        games = inventory.browse(self.actor_id, favorite=self.mode == "Избранное", **filters)
        favorites = inventory.favorite_ids(self.actor_id)
        body = QWidget()
        grid = QGridLayout(body)
        grid.setSizeConstraint(QLayout.SizeConstraint.SetMinimumSize)
        grid.setAlignment(Qt.AlignmentFlag.AlignTop)
        grid.setContentsMargins(0, 0, 8, 8)
        grid.setSpacing(12)
        self.card_grid = grid
        self.cards = [self.card(game, game["id"] in favorites) for game in games]
        self.card_columns = 0
        if not games:
            grid.addWidget(label("В избранном пока нет подходящих игр" if self.mode == "Избранное"
                                 else "Игры не найдены"), 0, 0)
        self.arrange_cards()
        self.scroll.setWidget(body)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.arrange_cards()

    def arrange_cards(self):
        if self.category_panel is not None:
            self.category_panel.setFixedWidth(132 if self.width() < 800 else 156)
        if self.mode == "Главная":
            columns = max(1, len(self.cards))
        elif self.mode == "Избранное":
            columns = 4 if self.width() >= 854 else 3 if self.width() >= 680 else 2
        else:
            columns = 3 if self.width() >= 800 else 2
        if self.card_grid is None or columns == self.card_columns:
            return
        self.card_columns = columns
        for column in range(max(4, columns)):
            self.card_grid.setColumnStretch(column, int(column < columns))
        for index, card in enumerate(self.cards):
            self.card_grid.removeWidget(card)
            self.card_grid.addWidget(card, index // columns, index % columns)

    def card(self, game, favorite):
        card = QFrame()
        card.setObjectName("gameCard")
        if self.mode == "Главная":
            card.setMinimumWidth(190)
        content = QVBoxLayout(card)
        content.setContentsMargins(12, 12, 12, 12)
        content.setSpacing(8)
        photo = QFrame()
        photo.setObjectName("cardPhoto")
        photo.setMinimumHeight(154)
        photo_layout = QVBoxLayout(photo)
        photo_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        photo_layout.setContentsMargins(8, 4, 8, 4)
        photo_layout.setSpacing(4)
        picture = label("")
        pixmap = load_pixmap(game["image_path"])
        if pixmap is None:
            picture.setPixmap(icon("image").pixmap(22, 22))
            photo_layout.addWidget(picture, alignment=Qt.AlignmentFlag.AlignHCenter)
            photo_layout.addWidget(label("Нет фото", "fieldLabel"), alignment=Qt.AlignmentFlag.AlignHCenter)
        else:
            picture.setPixmap(pixmap.scaled(142, 142, Qt.AspectRatioMode.KeepAspectRatio,
                                            Qt.TransformationMode.SmoothTransformation))
            photo_layout.addWidget(picture, alignment=Qt.AlignmentFlag.AlignHCenter)
        title = label(game["name"], "subheading")
        title.setWordWrap(True)
        title.setMinimumHeight(40)
        players = str(game["players_min"])
        if game["players_max"] != game["players_min"]:
            players += f"–{game['players_max']}"
        specs = label(f"{players} чел.  ·  {game['play_time']} мин  ·  {game['age']}+", "cardSpecs")
        specs.setWordWrap(True)
        stock = label(f"{game['quantity']} шт." if game["quantity"] else "Нет в наличии", "cardStock")
        stock.setProperty("unavailable", not game["quantity"])
        stock.setWordWrap(True)
        info = QHBoxLayout()
        info.addWidget(specs, 1)
        info.addWidget(stock, alignment=Qt.AlignmentFlag.AlignRight)
        price = label(money(game["price"]), "cardPrice")
        content.addWidget(photo)
        content.addWidget(title)
        content.addLayout(info)
        content.addWidget(price)
        content.addWidget(button("Открыть карточку", lambda: self.open_game(game["id"]), True))
        content.addWidget(button(
            "Убрать из избранного" if favorite else "Добавить в избранное",
            lambda: self.toggle_favorite(game["id"], not favorite), icon_name="heart",
        ))
        return card

    @guarded
    def toggle_favorite(self, product_id, checked):
        inventory.toggle_favorite(self.actor_id, product_id, checked)
        self.refresh()

    @guarded
    def open_game(self, product_id):
        games = inventory.browse(self.actor_id, product_id=product_id)
        if not games:
            QMessageBox.information(self, "Карточка товара", "Товар больше недоступен")
            self.refresh()
            return
        game = games[0]
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(12)
        layout.addWidget(button("Назад", self.close_game, icon_name="back"), alignment=Qt.AlignmentFlag.AlignLeft)
        contents = QScrollArea()
        contents.setWidgetResizable(True)
        contents.setFrameShape(QFrame.Shape.NoFrame)
        layout.addWidget(contents, 1)
        card = QWidget()
        contents.setWidget(card)
        summary = QHBoxLayout(card)
        summary.setContentsMargins(0, 0, 0, 0)
        summary.setSpacing(24)
        media = QVBoxLayout()
        media.setSpacing(12)
        photo = label("", "detailPhoto")
        photo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        photo.setMinimumHeight(260)
        photo.setPixmap(product_pixmap(game["image_path"], 216))
        media.addWidget(photo)
        media.addWidget(label("Описание", "sectionHeading"))
        description = label(game["description"])
        description.setWordWrap(True)
        media.addWidget(description)
        media.addStretch()
        summary.addLayout(media, 1)
        fields = QVBoxLayout()
        fields.setSpacing(12)
        summary.addLayout(fields, 1)
        title = label(game["name"], "heading")
        title.setWordWrap(True)
        fields.addWidget(title)
        fields.addWidget(label(money(game["price"]), "detailPrice"))
        fields.addWidget(label(f"{game['players_min']}–{game['players_max']} игроков  ·  "
                               f"{game['play_time']} мин  ·  {game['age']}+"))
        if game["quantity"]:
            amount = StyledSpinBox()
            amount.setRange(1, game["quantity"])
            amount.setButtonSymbols(QSpinBox.ButtonSymbols.NoButtons)
            amount.setFixedWidth(77)
            fields.addWidget(actions(
                button("−", amount.stepDown), amount, button("+", amount.stepUp),
                button("Добавить в корзину", lambda: self.add_to_cart(game["id"], amount.value()), True),
            ), alignment=Qt.AlignmentFlag.AlignLeft)
        else:
            fields.addWidget(label("Нет в наличии"))
        favorites = inventory.favorite_ids(self.actor_id)
        toggle = button("Убрать из избранного" if product_id in favorites else "Добавить в избранное",
                        lambda: self.update_detail_favorite(toggle, product_id))
        toggle.setProperty("favorited", product_id in favorites)
        fields.addWidget(toggle, alignment=Qt.AlignmentFlag.AlignLeft)
        fields.addStretch()

        self.close_game()
        self.detail = page
        self.views.addWidget(page)
        self.views.setCurrentWidget(page)

    def close_game(self):
        if self.detail is not None:
            self.views.setCurrentWidget(self.catalog)
            self.views.removeWidget(self.detail)
            self.detail.deleteLater()
            self.detail = None

    def update_detail_favorite(self, control, product_id):
        checked = not control.property("favorited")
        if attempt(self, inventory.toggle_favorite, self.actor_id, product_id, checked)[0]:
            control.setProperty("favorited", checked)
            control.setText("Убрать из избранного" if checked else "Добавить в избранное")
            self.refresh()

    def add_to_cart(self, product_id, quantity):
        if attempt(self, order_flow.change_cart, self.actor_id, product_id, quantity, add=True)[0]:
            QMessageBox.information(self, "Корзина", "Игра добавлена в корзину")


class CartPage(QWidget):
    def __init__(self, parent, actor_id):
        super().__init__(parent)
        self.actor_id = actor_id
        self.cart_rows = []
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(16)
        self.table = table(("Фото", "Название", "Цена", "Количество", "Действия"), stretch=1)
        layout.addWidget(self.table, 1)
        summary = QVBoxLayout()
        summary.setSpacing(12)
        self.clear = button("Очистить корзину", self.clear_cart, icon_name="trash")
        summary.addWidget(self.clear, alignment=Qt.AlignmentFlag.AlignRight)
        panel = QFrame()
        panel.setObjectName("contentPanel")
        panel.setFixedWidth(212)
        totals_layout = QVBoxLayout(panel)
        totals_layout.setContentsMargins(16, 16, 16, 16)
        totals_layout.setSpacing(8)
        totals_layout.addWidget(label("Итого", "sectionHeading"))
        self.item_count = label("")
        totals_layout.addWidget(self.item_count)
        self.total = label("", "cartTotal")
        self.total.setWordWrap(True)
        totals_layout.addWidget(self.total)
        summary.addWidget(panel)
        self.order = button("Заказать", self.checkout, True)
        summary.addWidget(self.order)
        summary.addStretch()
        layout.addLayout(summary)
        self.refresh()

    @guarded
    def refresh(self):
        games = order_flow.get_cart(self.actor_id)
        self.cart_rows = []
        rows = []
        for game in games:
            photo = label("")
            photo.setPixmap(product_pixmap(game["image_path"], 48))
            name = game["name"]
            if game["stock"] < game["quantity"]:
                name += f" (доступно {game['stock']} шт.)"
            amount = StyledSpinBox()
            amount.setRange(1, max(game["stock"], game["quantity"]))
            amount.setValue(game["quantity"])
            amount.setKeyboardTracking(False)
            amount.valueChanged.connect(lambda value, item=game: self.quantity_changed(item, value))
            self.cart_rows.append((game, amount))
            rows.append((photo, name, money(game["price"]), amount, actions(
                icon_button("Удалить товар", "trash", lambda key=game["id"]: self.remove(key)),
            )))
        fill(self.table, rows)
        self.update_totals()
        self.order.setEnabled(bool(games))
        self.clear.setEnabled(bool(games))

    def update_totals(self):
        count, total = totals([
            {"price": game["price"], "quantity": amount.value()}
            for game, amount in self.cart_rows
        ])
        self.item_count.setText(f"{count} шт.")
        self.total.setText(money(total))

    def save_quantity(self, game, quantity):
        if quantity == game["quantity"]:
            return True
        saved, _ = attempt(self, order_flow.change_cart, self.actor_id, game["id"], quantity)
        if saved:
            game["quantity"] = quantity
        return saved

    def quantity_changed(self, game, quantity):
        self.update_totals()
        self.save_quantity(game, quantity)

    @guarded
    def remove(self, product_id):
        if confirm(self, "Удалить игру из корзины?"):
            order_flow.change_cart(self.actor_id, product_id, 0)
            self.refresh()

    @guarded
    def clear_cart(self):
        if confirm(self, "Очистить корзину?"):
            order_flow.clear_cart(self.actor_id)
            self.refresh()

    @guarded
    def checkout(self):
        for _, amount in self.cart_rows:
            with QSignalBlocker(amount):
                amount.interpretText()
        self.update_totals()
        for game, amount in self.cart_rows:
            if not self.save_quantity(game, amount.value()):
                return
        order_id = order_flow.checkout(self.actor_id)
        self.refresh()
        QMessageBox.information(self, "Заказ оформлен", f"Заказ № {order_id} оформлен. Получение в магазине.")
