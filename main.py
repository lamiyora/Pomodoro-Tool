from __future__ import annotations

import sys
import tempfile
import traceback
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QPainter, QPen, QPixmap
from PySide6.QtWidgets import QApplication, QMessageBox

from focusflow.database import DatabaseManager
from focusflow.ui.main_window import MainWindow
from focusflow.ui.styles import APP_STYLESHEET


def get_default_db_path() -> Path:
    """將資料儲存在專案目錄下的 data/focusflow.db，確保便攜與可預測性。"""
    base_dir = Path(__file__).resolve().parent
    return base_dir / "data" / "focusflow.db"


def _build_checkmark_icon_css() -> str:
    """在系統暫存目錄繪製高對比白勾圖示，供 QCheckBox 勾選時顯示。"""
    pix = QPixmap(18, 18)
    pix.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pix)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    pen = QPen(QColor("#FFFFFF"))
    pen.setWidthF(2.4)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    painter.setPen(pen)
    painter.drawLine(4, 9, 8, 13)
    painter.drawLine(8, 13, 14, 5)
    painter.end()

    icon_path = Path(tempfile.gettempdir()) / "focusflow_check_white.png"
    pix.save(str(icon_path), "PNG")
    posix_path = icon_path.as_posix()
    return f"""
    QCheckBox::indicator:checked {{
        background-color: #2563EB;
        border-color: #1D4ED8;
        image: url("{posix_path}");
    }}
    """


def install_global_exception_hook() -> None:
    def _handle_exception(exc_type, exc_value, exc_tb) -> None:
        if issubclass(exc_type, KeyboardInterrupt):
            sys.__excepthook__(exc_type, exc_value, exc_tb)
            return
        details = "".join(traceback.format_exception(exc_type, exc_value, exc_tb))
        QMessageBox.critical(
            None,
            "應用程式未預期錯誤",
            f"系統發生異常，但您的資料已受 SQLite 交易保護：\n\n{exc_value}\n\n詳細資訊：\n{details[-600:]}",
        )

    sys.excepthook = _handle_exception


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName("FocusFlow")
    app.setStyle("Fusion")
    app.setStyleSheet(APP_STYLESHEET + _build_checkmark_icon_css())

    install_global_exception_hook()

    try:
        db = DatabaseManager(get_default_db_path())
    except Exception as exc:
        QMessageBox.critical(None, "資料庫初始化失敗", f"無法開啟本地資料庫：\n{exc}")
        return 1

    window = MainWindow(db)
    window.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())