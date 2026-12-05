from __future__ import annotations

from typing import Optional

from PySide6.QtCore import QDate, Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDateEdit,
    QDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from focusflow.models import Task


class TaskDialog(QDialog):
    """新增或編輯任務的對話框，支援無截止日期之例行事項與欄位驗證。"""

    def __init__(
        self,
        categories: list[str],
        task: Optional[Task] = None,
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(parent)
        self._task = task
        self.setWindowTitle("編輯任務" if task else "新增任務")
        self.setMinimumWidth(450)

        layout = QVBoxLayout(self)
        layout.setSpacing(14)

        form = QFormLayout()
        form.setSpacing(12)
        form.setLabelAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)

        self.title_edit = QLineEdit()
        self.title_edit.setPlaceholderText("請輸入任務名稱（必填，例如：每日單字複習）")
        self.title_edit.setMaxLength(120)

        self.category_combo = QComboBox()
        self.category_combo.setEditable(True)
        self.category_combo.addItems(categories)

        self.priority_combo = QComboBox()
        self.priority_combo.addItems(["高", "中", "低"])
        self.priority_combo.setCurrentText("中")

        self.status_combo = QComboBox()
        self.status_combo.addItem("待辦", "todo")
        self.status_combo.addItem("進行中", "in_progress")
        self.status_combo.addItem("已完成", "completed")

        self.est_pomo_spin = QSpinBox()
        self.est_pomo_spin.setRange(1, 50)
        self.est_pomo_spin.setValue(1)
        self.est_pomo_spin.setSuffix(" 個番茄鐘")

        # 使用 QWidget 容器包裹截止日期控制項，確保 QFormLayout 中滑鼠點擊事件正常傳遞
        due_container = QWidget(self)
        due_row = QHBoxLayout(due_container)
        due_row.setContentsMargins(0, 0, 0, 0)
        due_row.setSpacing(10)

        self.enable_due_check = QCheckBox("設定截止日", due_container)
        self.enable_due_check.setCursor(Qt.CursorShape.PointingHandCursor)

        self.due_date_edit = QDateEdit(due_container)
        self.due_date_edit.setCalendarPopup(True)
        self.due_date_edit.setDisplayFormat("yyyy-MM-dd")
        self.due_date_edit.setDate(QDate.currentDate().addDays(1))
        self.due_date_edit.setMinimumWidth(130)
        self.due_date_edit.setEnabled(False)

        self.no_due_hint = QLabel("未勾選（無期限／例行事項）", due_container)
        self.no_due_hint.setObjectName("MutedText")

        self.enable_due_check.toggled.connect(self._on_due_toggled)

        due_row.addWidget(self.enable_due_check)
        due_row.addWidget(self.due_date_edit)
        due_row.addWidget(self.no_due_hint)
        due_row.addStretch()

        self.desc_edit = QTextEdit()
        self.desc_edit.setPlaceholderText("補充任務細節、驗收條件或備註（選填）")
        self.desc_edit.setMaximumHeight(90)

        form.addRow("任務名稱 *：", self.title_edit)
        form.addRow("分類標籤：", self.category_combo)
        form.addRow("重要程度：", self.priority_combo)
        form.addRow("目前進度：", self.status_combo)
        form.addRow("預估專注數：", self.est_pomo_spin)
        form.addRow("截止日期：", due_container)
        form.addRow("任務備註：", self.desc_edit)
        layout.addLayout(form)

        btn_row = QHBoxLayout()
        btn_row.addStretch()
        cancel_btn = QPushButton("取消")
        save_btn = QPushButton("儲存任務")
        save_btn.setObjectName("PrimaryButton")
        cancel_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        save_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        cancel_btn.clicked.connect(self.reject)
        save_btn.clicked.connect(self._on_save)
        btn_row.addWidget(cancel_btn)
        btn_row.addWidget(save_btn)
        layout.addLayout(btn_row)

        if task is not None:
            self._populate(task)

    def _on_due_toggled(self, checked: bool) -> None:
        self.due_date_edit.setEnabled(checked)
        self.no_due_hint.setVisible(not checked)
        if checked:
            self.due_date_edit.setFocus()

    def _populate(self, task: Task) -> None:
        self.title_edit.setText(task.title)
        self.category_combo.setCurrentText(task.category)
        self.priority_combo.setCurrentText(task.priority)
        idx = self.status_combo.findData(task.status)
        if idx >= 0:
            self.status_combo.setCurrentIndex(idx)
        self.est_pomo_spin.setValue(max(1, task.estimated_pomodoros))
        self.desc_edit.setPlainText(task.description)
        if task.due_date:
            parsed = QDate.fromString(task.due_date, "yyyy-MM-dd")
            if parsed.isValid():
                self.enable_due_check.setChecked(True)
                self.due_date_edit.setDate(parsed)
        else:
            self.enable_due_check.setChecked(False)

    def _on_save(self) -> None:
        if not self.title_edit.text().strip():
            QMessageBox.warning(self, "欄位驗證", "請輸入任務名稱，不可為空白。")
            self.title_edit.setFocus()
            return
        self.accept()

    def build_task(self) -> Task:
        due_str = (
            self.due_date_edit.date().toString("yyyy-MM-dd")
            if self.enable_due_check.isChecked()
            else ""
        )
        return Task(
            id=self._task.id if self._task else None,
            title=self.title_edit.text().strip(),
            description=self.desc_edit.toPlainText().strip(),
            category=self.category_combo.currentText().strip() or "一般",
            priority=self.priority_combo.currentText(),
            status=str(self.status_combo.currentData()),
            estimated_pomodoros=self.est_pomo_spin.value(),
            completed_pomodoros=self._task.completed_pomodoros if self._task else 0,
            total_focus_seconds=self._task.total_focus_seconds if self._task else 0,
            due_date=due_str,
        )