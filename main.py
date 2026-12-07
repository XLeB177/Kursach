"""Запуск приложения и обработка неожиданных ошибок."""
import logging
import sys
import traceback
from pathlib import Path
from queue import Empty, SimpleQueue
from subprocess import CalledProcessError
from threading import Thread

from PyQt6.QtCore import QTimer
from PyQt6.QtWidgets import QApplication, QMessageBox, QPushButton

from scripts.local_postgres import project_database_config, start_for_app, startup_error_detail
from ui.windows.shop import ShopWindow

LOG_DIR = Path(__file__).resolve().parent / "logs"
logger = logging.getLogger("board_games_shop")


def handle_exception(exc_type, exc_value, exc_traceback):
    if not issubclass(exc_type, Exception):
        sys.__excepthook__(exc_type, exc_value, exc_traceback)
        return
    frames = traceback.extract_tb(exc_traceback)
    location = " → ".join(f"{Path(frame.filename).name}:{frame.lineno}" for frame in frames)
    logger.error("%s (%s)", exc_type.__name__, location)
    if QApplication.instance():
        QMessageBox.critical(None, "Ошибка", "Произошла непредвиденная ошибка. Повторите действие.")


def connect_project_database(window):
    config = project_database_config()
    if config is None:
        QTimer.singleShot(0, window.restore_session)
        return

    status = window.statusBar()
    retry = QPushButton("Повторить подключение", status)
    status.addPermanentWidget(retry)
    timer = QTimer(window, interval=100)
    results = SimpleQueue()

    def start_database():
        try:
            start_for_app(config)
        except (OSError, ValueError, CalledProcessError) as exc:
            logger.error("Сбой запуска локального PostgreSQL: %s", startup_error_detail(exc))
            results.put(False)
        else:
            results.put(True)

    def check_result():
        try:
            ready = results.get_nowait()
        except Empty:
            return

        timer.stop()
        window.centralWidget().setEnabled(True)
        if ready:
            status.clearMessage()
            status.hide()
            window.restore_session()
        else:
            status.showMessage("Локальная база недоступна. Подробности в logs/app.log.")
            retry.show()

    def connect():
        retry.hide()
        status.show()
        status.showMessage("Запускаем локальную базу данных…")
        window.centralWidget().setEnabled(False)
        Thread(target=start_database, daemon=True).start()
        timer.start()

    retry.clicked.connect(connect)
    timer.timeout.connect(check_result)
    connect()


def main():
    LOG_DIR.mkdir(exist_ok=True)
    logging.basicConfig(
        filename=LOG_DIR / "app.log", level=logging.INFO, encoding="utf-8",
        format="%(asctime)s [%(levelname)s] %(message)s",
    )
    sys.excepthook = handle_exception
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    window = ShopWindow()
    window.show()
    logger.info("Приложение запущено")
    connect_project_database(window)
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
