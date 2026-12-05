from __future__ import annotations

from pathlib import Path
from typing import Optional

from PySide6.QtCore import Qt
from PySide6.QtGui import QCloseEvent, QColor
from PySide6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QCheckBox,
    QComboBox,
    QFileDialog,
    QFormLayout,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QHeaderView,
    QInputDialog,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QSpinBox,
    QStackedWidget,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from focusflow.charts import AnalyticsChartWidget
from focusflow.database import DatabaseManager
from focusflow.models import AppSettings, FocusSession, Task
from focusflow.timer_engine import FocusTimerEngine, SessionMode, TimerState
from focusflow.ui.task_dialog import TaskDialog


def format_duration(seconds: int) -> str:
    seconds = max(0, int(seconds))
    hours = seconds // 3600
    minutes = (seconds % 3600) // 60
    if hours > 0:
        return f"{hours} 小時 {minutes} 分"
    return f"{minutes} 分鐘"


class MainWindow(QMainWindow):
    """FocusFlow 主視窗：整合專注計時、任務管理、歷史紀錄、統計圖表與設定備份。"""

    def __init__(self, db: DatabaseManager) -> None:
        super().__init__()
        self.db = db
        self.settings: AppSettings = self.db.get_settings()
        self.engine = FocusTimerEngine(self.settings, self)

        self.setWindowTitle("FocusFlow 個人專注與任務管理系統")
        self.resize(1180, 740)
        self.setMinimumSize(980, 640)

        self._build_ui()
        self._connect_signals()
        self.refresh_all()

    def _build_ui(self) -> None:
        root = QWidget()
        self.setCentralWidget(root)
        main_layout = QHBoxLayout(root)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        # 左側導航欄
        sidebar = QFrame()
        sidebar.setObjectName("Sidebar")
        sidebar.setFixedWidth(215)
        side_layout = QVBoxLayout(sidebar)
        side_layout.setContentsMargins(16, 24, 16, 20)
        side_layout.setSpacing(8)

        title_lbl = QLabel("FocusFlow")
        title_lbl.setObjectName("AppTitle")
        sub_lbl = QLabel("個人專注與任務管理系統")
        sub_lbl.setObjectName("AppSubtitle")
        side_layout.addWidget(title_lbl)
        side_layout.addWidget(sub_lbl)
        side_layout.addSpacing(20)

        self.nav_buttons: list[QPushButton] = []
        nav_items = [
            "專注與任務工作台",
            "專注歷史紀錄",
            "效率統計分析",
            "系統設定與備份",
        ]
        for idx, text in enumerate(nav_items):
            btn = QPushButton(text)
            btn.setObjectName("NavButton")
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.clicked.connect(lambda checked=False, i=idx: self._switch_page(i))
            side_layout.addWidget(btn)
            self.nav_buttons.append(btn)

        side_layout.addStretch()

        self.sidebar_status_lbl = QLabel("狀態：待命中")
        self.sidebar_status_lbl.setObjectName("AppSubtitle")
        self.sidebar_status_lbl.setWordWrap(True)
        side_layout.addWidget(self.sidebar_status_lbl)

        main_layout.addWidget(sidebar)

        # 右側多頁面堆疊區
        self.pages = QStackedWidget()
        self.pages.addWidget(self._build_workspace_page())
        self.pages.addWidget(self._build_history_page())
        self.pages.addWidget(self._build_analytics_page())
        self.pages.addWidget(self._build_settings_page())
        main_layout.addWidget(self.pages, stretch=1)

        self._switch_page(0)

    # ---------------- Page 0: 專注與任務工作台 ----------------

    def _build_workspace_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(24, 20, 24, 20)
        layout.setSpacing(16)

        # 頂部專注計時面板
        timer_card = QFrame()
        timer_card.setObjectName("Card")
        t_layout = QHBoxLayout(timer_card)
        t_layout.setContentsMargins(22, 18, 22, 18)
        t_layout.setSpacing(24)

        left_timer = QVBoxLayout()
        mode_row = QHBoxLayout()
        self.mode_focus_btn = QPushButton("專注時段")
        self.mode_short_btn = QPushButton("短休息")
        self.mode_long_btn = QPushButton("長休息")
        for btn, mode in [
            (self.mode_focus_btn, SessionMode.FOCUS),
            (self.mode_short_btn, SessionMode.SHORT_BREAK),
            (self.mode_long_btn, SessionMode.LONG_BREAK),
        ]:
            btn.setObjectName("ModeChip")
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.clicked.connect(lambda checked=False, m=mode: self.engine.set_mode(m))
            mode_row.addWidget(btn)
        mode_row.addStretch()
        left_timer.addLayout(mode_row)

        self.clock_lbl = QLabel("25:00")
        self.clock_lbl.setObjectName("TimerClock")
        left_timer.addWidget(self.clock_lbl)

        self.timer_progress = QProgressBar()
        self.timer_progress.setRange(0, 1000)
        self.timer_progress.setValue(0)
        self.timer_progress.setTextVisible(False)
        left_timer.addWidget(self.timer_progress)

        t_layout.addLayout(left_timer, stretch=2)

        right_timer = QVBoxLayout()
        right_timer.setSpacing(10)

        bind_title = QLabel("目前專注綁定任務：")
        bind_title.setObjectName("CardTitle")
        right_timer.addWidget(bind_title)

        bind_row = QHBoxLayout()
        self.active_task_combo = QComboBox()
        self.active_task_combo.setMinimumWidth(260)
        self.active_task_combo.currentIndexChanged.connect(self._on_active_task_changed)
        bind_row.addWidget(self.active_task_combo, stretch=1)
        right_timer.addLayout(bind_row)

        self.notice_lbl = QLabel("選擇任務後點擊「開始專注」，完成時將自動累計進度。")
        self.notice_lbl.setObjectName("MutedText")
        self.notice_lbl.setWordWrap(True)
        right_timer.addWidget(self.notice_lbl)

        ctrl_row = QHBoxLayout()
        self.start_pause_btn = QPushButton("開始專注")
        self.start_pause_btn.setObjectName("PrimaryButton")
        self.start_pause_btn.setMinimumHeight(38)
        self.start_pause_btn.setCursor(Qt.CursorShape.PointingHandCursor)

        self.stop_btn = QPushButton("提前結束並結算")
        self.stop_btn.setObjectName("DangerButton")
        self.stop_btn.setMinimumHeight(38)
        self.stop_btn.setEnabled(False)
        self.stop_btn.setCursor(Qt.CursorShape.PointingHandCursor)

        ctrl_row.addWidget(self.start_pause_btn, stretch=2)
        ctrl_row.addWidget(self.stop_btn, stretch=1)
        right_timer.addLayout(ctrl_row)

        t_layout.addLayout(right_timer, stretch=3)
        layout.addWidget(timer_card)

        # 下方任務管理區
        task_card = QFrame()
        task_card.setObjectName("Card")
        task_layout = QVBoxLayout(task_card)
        task_layout.setContentsMargins(20, 16, 20, 16)
        task_layout.setSpacing(12)

        header_row = QHBoxLayout()
        sec_lbl = QLabel("任務清單與進度追蹤")
        sec_lbl.setObjectName("SectionTitle")
        header_row.addWidget(sec_lbl)
        header_row.addStretch()

        self.add_task_btn = QPushButton("+ 新增任務")
        self.add_task_btn.setObjectName("PrimaryButton")
        self.focus_selected_btn = QPushButton("專注此任務")
        self.edit_task_btn = QPushButton("編輯")
        self.toggle_done_btn = QPushButton("標記完成 / 重開")
        self.toggle_done_btn.setObjectName("SuccessButton")
        self.del_task_btn = QPushButton("刪除")

        for b in [
            self.add_task_btn,
            self.focus_selected_btn,
            self.edit_task_btn,
            self.toggle_done_btn,
            self.del_task_btn,
        ]:
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            header_row.addWidget(b)
        task_layout.addLayout(header_row)

        # 搜尋與篩選列
        filter_row = QHBoxLayout()
        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("搜尋任務名稱、備註或分類...")
        self.status_filter_combo = QComboBox()
        self.status_filter_combo.addItem("進行中與待辦", "active")
        self.status_filter_combo.addItem("全部狀態", "all")
        self.status_filter_combo.addItem("待辦", "todo")
        self.status_filter_combo.addItem("進行中", "in_progress")
        self.status_filter_combo.addItem("已完成", "completed")

        self.priority_filter_combo = QComboBox()
        self.priority_filter_combo.addItem("全部重要度", "all")
        self.priority_filter_combo.addItem("高", "高")
        self.priority_filter_combo.addItem("中", "中")
        self.priority_filter_combo.addItem("低", "低")

        self.sort_combo = QComboBox()
        self.sort_combo.addItem("排序：狀態與重要度", "priority")
        self.sort_combo.addItem("排序：截止日期", "due_date")
        self.sort_combo.addItem("排序：累計專注時長", "focus_desc")
        self.sort_combo.addItem("排序：最新建立", "created_desc")

        filter_row.addWidget(self.search_input, stretch=3)
        filter_row.addWidget(self.status_filter_combo, stretch=1)
        filter_row.addWidget(self.priority_filter_combo, stretch=1)
        filter_row.addWidget(self.sort_combo, stretch=1)
        task_layout.addLayout(filter_row)

        self.task_table = QTableWidget(0, 7)
        self.task_table.setHorizontalHeaderLabels(
            ["狀態", "重要度", "分類", "任務名稱", "番茄進度", "累計專注", "截止日期"]
        )
        self.task_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.task_table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.task_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.task_table.verticalHeader().setVisible(False)
        self.task_table.setAlternatingRowColors(True)

        header = self.task_table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(4, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(5, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(6, QHeaderView.ResizeMode.ResizeToContents)

        task_layout.addWidget(self.task_table, stretch=1)
        layout.addWidget(task_card, stretch=1)
        return page

    # ---------------- Page 1: 專注歷史紀錄 ----------------

    def _build_history_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(24, 20, 24, 20)
        layout.setSpacing(16)

        card = QFrame()
        card.setObjectName("Card")
        c_layout = QVBoxLayout(card)
        c_layout.setContentsMargins(20, 18, 20, 18)
        c_layout.setSpacing(12)

        top_row = QHBoxLayout()
        title = QLabel("專注歷史紀錄")
        title.setObjectName("SectionTitle")
        top_row.addWidget(title)
        top_row.addStretch()

        self.export_csv_btn = QPushButton("匯出 CSV 報表")
        self.export_csv_btn.setObjectName("PrimaryButton")
        self.del_session_btn = QPushButton("刪除選取紀錄")
        top_row.addWidget(self.export_csv_btn)
        top_row.addWidget(self.del_session_btn)
        c_layout.addLayout(top_row)

        filter_row = QHBoxLayout()
        self.hist_search_input = QLineEdit()
        self.hist_search_input.setPlaceholderText("搜尋任務名稱或備註...")

        self.hist_type_combo = QComboBox()
        self.hist_type_combo.addItem("全部時段類型", "all")
        self.hist_type_combo.addItem("專注時段", "focus")
        self.hist_type_combo.addItem("短休息", "short_break")
        self.hist_type_combo.addItem("長休息", "long_break")

        self.hist_status_combo = QComboBox()
        self.hist_status_combo.addItem("全部結果", "all")
        self.hist_status_combo.addItem("完整完成", "completed")
        self.hist_status_combo.addItem("中途結束", "interrupted")

        self.hist_days_combo = QComboBox()
        self.hist_days_combo.addItem("最近 7 天", 7)
        self.hist_days_combo.addItem("最近 30 天", 30)
        self.hist_days_combo.addItem("最近 90 天", 90)
        self.hist_days_combo.addItem("全部歷史", 0)
        self.hist_days_combo.setCurrentIndex(1)

        filter_row.addWidget(self.hist_search_input, stretch=3)
        filter_row.addWidget(self.hist_type_combo, stretch=1)
        filter_row.addWidget(self.hist_status_combo, stretch=1)
        filter_row.addWidget(self.hist_days_combo, stretch=1)
        c_layout.addLayout(filter_row)

        self.history_table = QTableWidget(0, 6)
        self.history_table.setHorizontalHeaderLabels(
            ["開始時間", "時段類型", "關聯任務", "狀態", "實際專注/計畫", "備註"]
        )
        self.history_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.history_table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.history_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.history_table.verticalHeader().setVisible(False)
        self.history_table.setAlternatingRowColors(True)

        h_header = self.history_table.horizontalHeader()
        h_header.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        h_header.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        h_header.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        h_header.setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
        h_header.setSectionResizeMode(4, QHeaderView.ResizeMode.ResizeToContents)
        h_header.setSectionResizeMode(5, QHeaderView.ResizeMode.Stretch)

        c_layout.addWidget(self.history_table, stretch=1)
        layout.addWidget(card, stretch=1)
        return page

    # ---------------- Page 2: 效率統計分析 ----------------

    def _build_analytics_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(24, 20, 24, 20)
        layout.setSpacing(16)

        top_bar = QHBoxLayout()
        title = QLabel("個人工作效率統計與視覺化")
        title.setObjectName("SectionTitle")
        top_bar.addWidget(title)
        top_bar.addStretch()

        self.chart_range_combo = QComboBox()
        self.chart_range_combo.addItem("近 7 天趨勢", 7)
        self.chart_range_combo.addItem("近 14 天趨勢", 14)
        self.chart_range_combo.addItem("近 30 天趨勢", 30)
        self.chart_range_combo.setCurrentIndex(1)
        top_bar.addWidget(self.chart_range_combo)
        layout.addLayout(top_bar)

        # 4 張 KPI 卡片
        kpi_grid = QGridLayout()
        kpi_grid.setSpacing(14)
        self.kpi_today_lbl = QLabel("0 分鐘")
        self.kpi_total_lbl = QLabel("0 分鐘")
        self.kpi_rate_lbl = QLabel("0.0%")
        self.kpi_tasks_lbl = QLabel("0 / 0")

        kpi_defs = [
            ("今日有效專注", self.kpi_today_lbl, "今日完成與有效累計專注"),
            ("歷史總專注時長", self.kpi_total_lbl, "全部有效專注紀錄加總"),
            ("專注時段完整率", self.kpi_rate_lbl, "完整倒數結束 / 總有效專注次數"),
            ("任務完成進度", self.kpi_tasks_lbl, "已完成任務數 / 總任務數"),
        ]
        for idx, (head, val_lbl, desc) in enumerate(kpi_defs):
            card = QFrame()
            card.setObjectName("Card")
            v = QVBoxLayout(card)
            v.setContentsMargins(16, 14, 16, 14)
            h_lbl = QLabel(head)
            h_lbl.setObjectName("CardTitle")
            val_lbl.setObjectName("MetricValue")
            d_lbl = QLabel(desc)
            d_lbl.setObjectName("MutedText")
            v.addWidget(h_lbl)
            v.addWidget(val_lbl)
            v.addWidget(d_lbl)
            kpi_grid.addWidget(card, 0, idx)
        layout.addLayout(kpi_grid)

        chart_card = QFrame()
        chart_card.setObjectName("Card")
        chart_layout = QVBoxLayout(chart_card)
        chart_layout.setContentsMargins(16, 16, 16, 16)
        self.chart_widget = AnalyticsChartWidget()
        chart_layout.addWidget(self.chart_widget)
        layout.addWidget(chart_card, stretch=1)

        return page

    # ---------------- Page 3: 系統設定與備份 ----------------

    def _build_settings_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(24, 20, 24, 20)
        layout.setSpacing(16)

        timer_set_card = QFrame()
        timer_set_card.setObjectName("Card")
        ts_layout = QVBoxLayout(timer_set_card)
        ts_layout.setContentsMargins(22, 18, 22, 18)
        ts_layout.setSpacing(14)

        sec1 = QLabel("專注與休息時間參數")
        sec1.setObjectName("SectionTitle")
        ts_layout.addWidget(sec1)

        form = QFormLayout()
        form.setSpacing(12)

        self.set_focus_spin = QSpinBox()
        self.set_focus_spin.setRange(1, 180)
        self.set_focus_spin.setSuffix(" 分鐘")

        self.set_short_spin = QSpinBox()
        self.set_short_spin.setRange(1, 60)
        self.set_short_spin.setSuffix(" 分鐘")

        self.set_long_spin = QSpinBox()
        self.set_long_spin.setRange(1, 90)
        self.set_long_spin.setSuffix(" 分鐘")

        self.set_interval_spin = QSpinBox()
        self.set_interval_spin.setRange(2, 10)
        self.set_interval_spin.setSuffix(" 次專注後進入長休息")

        self.set_auto_break_chk = QCheckBox("專注完整結束後自動開始休息倒數")
        self.set_auto_focus_chk = QCheckBox("休息結束後自動開始下一輪專注")
        self.set_beep_chk = QCheckBox("計時結束時發出系統提示音（無外部音效依賴）")

        form.addRow("單次專注時長：", self.set_focus_spin)
        form.addRow("短休息時長：", self.set_short_spin)
        form.addRow("長休息時長：", self.set_long_spin)
        form.addRow("長休息週期：", self.set_interval_spin)
        form.addRow("自動化流程：", self.set_auto_break_chk)
        form.addRow("", self.set_auto_focus_chk)
        form.addRow("提示通知：", self.set_beep_chk)
        ts_layout.addLayout(form)

        save_row = QHBoxLayout()
        self.save_settings_btn = QPushButton("儲存參數設定")
        self.save_settings_btn.setObjectName("PrimaryButton")
        save_row.addWidget(self.save_settings_btn)
        save_row.addStretch()
        ts_layout.addLayout(save_row)

        layout.addWidget(timer_set_card)

        # 資料管理與備份卡片
        data_card = QFrame()
        data_card.setObjectName("Card")
        d_layout = QVBoxLayout(data_card)
        d_layout.setContentsMargins(22, 18, 22, 18)
        d_layout.setSpacing(12)

        sec2 = QLabel("SQLite 本地資料庫管理與備份")
        sec2.setObjectName("SectionTitle")
        d_layout.addWidget(sec2)

        db_path_lbl = QLabel(f"目前資料庫路徑：{self.db.db_path.resolve()}")
        db_path_lbl.setObjectName("MutedText")
        db_path_lbl.setWordWrap(True)
        d_layout.addWidget(db_path_lbl)

        db_btn_row = QHBoxLayout()
        self.backup_db_btn = QPushButton("備份資料庫 (.db)")
        self.restore_db_btn = QPushButton("從備份檔還原資料庫")
        self.export_csv_btn2 = QPushButton("匯出專注紀錄 (.csv)")
        db_btn_row.addWidget(self.backup_db_btn)
        db_btn_row.addWidget(self.restore_db_btn)
        db_btn_row.addWidget(self.export_csv_btn2)
        db_btn_row.addStretch()
        d_layout.addLayout(db_btn_row)

        layout.addWidget(data_card)
        layout.addStretch()
        return page

    # ---------------- Signal Wiring ----------------

    def _connect_signals(self) -> None:
        self.engine.tick.connect(self._on_timer_tick)
        self.engine.state_changed.connect(self._on_timer_state_changed)
        self.engine.session_finished.connect(self._on_session_finished)
        self.engine.notice.connect(self._on_engine_notice)

        self.start_pause_btn.clicked.connect(self._on_start_pause_clicked)
        self.stop_btn.clicked.connect(self._on_stop_clicked)

        self.add_task_btn.clicked.connect(self._on_add_task)
        self.focus_selected_btn.clicked.connect(self._on_focus_selected_task)
        self.edit_task_btn.clicked.connect(self._on_edit_task)
        self.toggle_done_btn.clicked.connect(self._on_toggle_task_done)
        self.del_task_btn.clicked.connect(self._on_delete_task)
        self.task_table.doubleClicked.connect(self._on_task_double_clicked)

        self.search_input.textChanged.connect(self.refresh_tasks)
        self.status_filter_combo.currentIndexChanged.connect(self.refresh_tasks)
        self.priority_filter_combo.currentIndexChanged.connect(self.refresh_tasks)
        self.sort_combo.currentIndexChanged.connect(self.refresh_tasks)

        self.hist_search_input.textChanged.connect(self.refresh_history)
        self.hist_type_combo.currentIndexChanged.connect(self.refresh_history)
        self.hist_status_combo.currentIndexChanged.connect(self.refresh_history)
        self.hist_days_combo.currentIndexChanged.connect(self.refresh_history)
        self.del_session_btn.clicked.connect(self._on_delete_session)
        self.export_csv_btn.clicked.connect(self._on_export_csv)
        self.export_csv_btn2.clicked.connect(self._on_export_csv)

        self.chart_range_combo.currentIndexChanged.connect(self.refresh_analytics)

        self.save_settings_btn.clicked.connect(self._on_save_settings)
        self.backup_db_btn.clicked.connect(self._on_backup_db)
        self.restore_db_btn.clicked.connect(self._on_restore_db)

    def _switch_page(self, index: int) -> None:
        self.pages.setCurrentIndex(index)
        for i, btn in enumerate(self.nav_buttons):
            btn.setProperty("active", "true" if i == index else "false")
            btn.style().unpolish(btn)
            btn.style().polish(btn)

        if index == 1:
            self.refresh_history()
        elif index == 2:
            self.refresh_analytics()
        elif index == 3:
            self._load_settings_form()

    # ---------------- Timer Handlers ----------------

    def _on_start_pause_clicked(self) -> None:
        if self.engine.state == TimerState.RUNNING:
            self.engine.pause()
        else:
            self.engine.start_or_resume()

    def _on_stop_clicked(self) -> None:
        if self.engine.state == TimerState.IDLE:
            return
        reply = QMessageBox.question(
            self,
            "提前結束計時",
            "確定要提前結束目前時段嗎？\n（專注時段若已滿 1 分鐘將記錄為中途結束並計入有效時長）",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if reply != QMessageBox.StandardButton.Yes:
            return

        note = ""
        if self.engine.mode == SessionMode.FOCUS:
            text, ok = QInputDialog.getText(
                self, "中斷原因備註（選填）", "可簡短記錄中斷原因或目前進度："
            )
            if ok:
                note = text.strip()
        self.engine.stop_and_settle(note=note)

    def _on_timer_tick(self, remaining: int, planned: int) -> None:
        mins = remaining // 60
        secs = remaining % 60
        self.clock_lbl.setText(f"{mins:02d}:{secs:02d}")
        if planned > 0:
            ratio = int(((planned - remaining) / planned) * 1000)
            self.timer_progress.setValue(max(0, min(1000, ratio)))
        else:
            self.timer_progress.setValue(0)

    def _on_timer_state_changed(self, mode_val: str, state_val: str) -> None:
        for btn, m in [
            (self.mode_focus_btn, SessionMode.FOCUS.value),
            (self.mode_short_btn, SessionMode.SHORT_BREAK.value),
            (self.mode_long_btn, SessionMode.LONG_BREAK.value),
        ]:
            btn.setProperty("selected", "true" if mode_val == m else "false")
            btn.style().unpolish(btn)
            btn.style().polish(btn)

        is_idle = state_val == TimerState.IDLE.value
        is_running = state_val == TimerState.RUNNING.value

        self.active_task_combo.setEnabled(is_idle or mode_val != SessionMode.FOCUS.value)
        self.stop_btn.setEnabled(not is_idle)

        mode_names = {
            SessionMode.FOCUS.value: "專注",
            SessionMode.SHORT_BREAK.value: "短休息",
            SessionMode.LONG_BREAK.value: "長休息",
        }
        m_name = mode_names.get(mode_val, "專注")

        if is_running:
            self.start_pause_btn.setText("暫停計時")
            self.sidebar_status_lbl.setText(f"狀態：{m_name}進行中")
        elif state_val == TimerState.PAUSED.value:
            self.start_pause_btn.setText("繼續計時")
            self.sidebar_status_lbl.setText(f"狀態：{m_name}已暫停")
        else:
            self.start_pause_btn.setText(f"開始{m_name}")
            self.sidebar_status_lbl.setText("狀態：待命中")

    def _on_session_finished(self, payload: dict) -> None:
        if payload.get("should_record"):
            session = FocusSession(
                id=None,
                task_id=payload["task_id"],
                task_title=payload["task_title"],
                session_type=payload["session_type"],
                planned_seconds=payload["planned_seconds"],
                actual_seconds=payload["actual_seconds"],
                status=payload["status"],
                started_at=payload["started_at"],
                ended_at=payload["ended_at"],
                note=payload["note"],
            )
            self.db.record_session(session)
            self.refresh_all()

        if self.settings.enable_beep:
            QApplication.beep()

        if payload["status"] == "completed":
            kind = "專注時段" if payload["session_type"] == "focus" else "休息時段"
            self.notice_lbl.setText(f"{kind}已完成並自動寫入紀錄！")
        else:
            if payload.get("should_record"):
                self.notice_lbl.setText("已將有效專注時長寫入歷史紀錄（狀態：中途結束）。")

    def _on_engine_notice(self, message: str) -> None:
        self.notice_lbl.setText(message)

    def _on_active_task_changed(self, index: int) -> None:
        if index < 0:
            return
        task_id = self.active_task_combo.itemData(index)
        title = self.active_task_combo.itemText(index)
        self.engine.bind_task(task_id, title)

    # ---------------- Task Handlers ----------------

    def _selected_task_id(self) -> Optional[int]:
        selected = self.task_table.selectedItems()
        if not selected:
            return None
        row = self.task_table.currentRow()
        if row < 0:
            return None
        item = self.task_table.item(row, 0)
        if item is None:
            return None
        val = item.data(Qt.ItemDataRole.UserRole)
        return int(val) if val is not None else None

    def _on_focus_selected_task(self) -> None:
        task_id = self._selected_task_id()
        if task_id is None:
            QMessageBox.information(self, "提示", "請先在任務列表中點選一個要執行的任務。")
            return
        if self.engine.state != TimerState.IDLE:
            QMessageBox.warning(self, "計時進行中", "目前已有計時正在進行，請先結束或重置後再切換。")
            return
        if self.engine.mode != SessionMode.FOCUS:
            self.engine.set_mode(SessionMode.FOCUS)
        idx = self.active_task_combo.findData(task_id)
        if idx >= 0:
            self.active_task_combo.setCurrentIndex(idx)
            self.engine.start_or_resume()
        else:
            QMessageBox.information(self, "提示", "該任務可能已標記為完成，請先重開任務後再開始專注。")

    def _on_add_task(self) -> None:
        dlg = TaskDialog(self.db.list_categories(), parent=self)
        if dlg.exec():
            new_task = dlg.build_task()
            new_id = self.db.create_task(new_task)
            self.refresh_all()
            if self.engine.state == TimerState.IDLE:
                idx = self.active_task_combo.findData(new_id)
                if idx >= 0:
                    self.active_task_combo.setCurrentIndex(idx)

    def _on_edit_task(self) -> None:
        task_id = self._selected_task_id()
        if task_id is None:
            QMessageBox.information(self, "提示", "請先在列表中選取要編輯的任務。")
            return
        task = self.db.get_task(task_id)
        if task is None:
            return
        dlg = TaskDialog(self.db.list_categories(), task=task, parent=self)
        if dlg.exec():
            self.db.update_task(dlg.build_task())
            self.refresh_all()

    def _on_toggle_task_done(self) -> None:
        task_id = self._selected_task_id()
        if task_id is None:
            QMessageBox.information(self, "提示", "請先選取要切換狀態的任務。")
            return
        task = self.db.get_task(task_id)
        if task is None:
            return
        next_status = "todo" if task.status == "completed" else "completed"
        self.db.update_task_status(task_id, next_status)
        self.refresh_all()

    def _on_delete_task(self) -> None:
        task_id = self._selected_task_id()
        if task_id is None:
            QMessageBox.information(self, "提示", "請先選取要刪除的任務。")
            return
        if self.engine.state != TimerState.IDLE and self.engine.active_task_id == task_id:
            QMessageBox.warning(self, "無法刪除", "此任務正在專注計時中，請先結束計時再刪除。")
            return
        reply = QMessageBox.question(
            self,
            "確認刪除",
            "確定要刪除此任務嗎？（既有的歷史專注紀錄將會保留）",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if reply == QMessageBox.StandardButton.Yes:
            self.db.delete_task(task_id)
            self.refresh_all()

    def _on_task_double_clicked(self) -> None:
        task_id = self._selected_task_id()
        if task_id is None:
            return
        if self.engine.state == TimerState.IDLE:
            idx = self.active_task_combo.findData(task_id)
            if idx >= 0:
                self.active_task_combo.setCurrentIndex(idx)
                self.notice_lbl.setText(f"已切換專注任務：{self.active_task_combo.currentText()}")
        else:
            self._on_edit_task()

    # ---------------- History & Export Handlers ----------------

    def _on_delete_session(self) -> None:
        if not self.history_table.selectedItems():
            QMessageBox.information(self, "提示", "請先選取要刪除的歷史紀錄。")
            return
        row = self.history_table.currentRow()
        if row < 0:
            return
        item = self.history_table.item(row, 0)
        if item is None:
            return
        session_id = int(item.data(Qt.ItemDataRole.UserRole))
        reply = QMessageBox.question(
            self,
            "確認刪除紀錄",
            "確定要刪除這筆專注歷史紀錄嗎？此操作無法復原。",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if reply == QMessageBox.StandardButton.Yes:
            self.db.delete_session(session_id)
            self.refresh_all()

    def _on_export_csv(self) -> None:
        path_str, _ = QFileDialog.getSaveFileName(
            self,
            "匯出專注紀錄 CSV",
            str(Path.home() / "FocusFlow_專注紀錄.csv"),
            "CSV 檔案 (*.csv)",
        )
        if not path_str:
            return
        try:
            count = self.db.export_sessions_csv(path_str)
            QMessageBox.information(self, "匯出成功", f"已成功匯出 {count} 筆紀錄至：\n{path_str}")
        except Exception as exc:
            QMessageBox.critical(self, "匯出失敗", f"匯出過程發生錯誤：\n{exc}")

    # ---------------- Settings & Backup Handlers ----------------

    def _load_settings_form(self) -> None:
        self.settings = self.db.get_settings()
        self.set_focus_spin.setValue(self.settings.focus_minutes)
        self.set_short_spin.setValue(self.settings.short_break_minutes)
        self.set_long_spin.setValue(self.settings.long_break_minutes)
        self.set_interval_spin.setValue(self.settings.long_break_interval)
        self.set_auto_break_chk.setChecked(self.settings.auto_start_break)
        self.set_auto_focus_chk.setChecked(self.settings.auto_start_focus)
        self.set_beep_chk.setChecked(self.settings.enable_beep)

    def _on_save_settings(self) -> None:
        new_settings = AppSettings(
            focus_minutes=self.set_focus_spin.value(),
            short_break_minutes=self.set_short_spin.value(),
            long_break_minutes=self.set_long_spin.value(),
            long_break_interval=self.set_interval_spin.value(),
            auto_start_break=self.set_auto_break_chk.isChecked(),
            auto_start_focus=self.set_auto_focus_chk.isChecked(),
            enable_beep=self.set_beep_chk.isChecked(),
        )
        self.db.save_settings(new_settings)
        self.settings = new_settings
        self.engine.update_settings(new_settings)
        QMessageBox.information(
            self,
            "設定已儲存",
            "計時器參數已更新（若目前正在計時中，將於下一輪時段套用新時長）。",
        )

    def _on_backup_db(self) -> None:
        path_str, _ = QFileDialog.getSaveFileName(
            self,
            "備份 SQLite 資料庫",
            str(Path.home() / "FocusFlow_Backup.db"),
            "SQLite 資料庫 (*.db)",
        )
        if not path_str:
            return
        try:
            self.db.backup_database(path_str)
            QMessageBox.information(self, "備份完成", f"資料庫已成功備份至：\n{path_str}")
        except Exception as exc:
            QMessageBox.critical(self, "備份失敗", f"備份資料庫時發生錯誤：\n{exc}")

    def _on_restore_db(self) -> None:
        if self.engine.state != TimerState.IDLE:
            QMessageBox.warning(self, "無法還原", "請先結束目前的專注計時，再進行資料庫還原。")
            return
        path_str, _ = QFileDialog.getOpenFileName(
            self,
            "選擇資料庫備份檔",
            str(Path.home()),
            "SQLite 資料庫 (*.db)",
        )
        if not path_str:
            return
        reply = QMessageBox.warning(
            self,
            "確認還原資料庫",
            "還原將會覆蓋目前所有任務與專注紀錄，確定要繼續嗎？",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if reply != QMessageBox.StandardButton.Yes:
            return
        try:
            self.db.restore_database(path_str)
            self._load_settings_form()
            self.engine.update_settings(self.settings)
            self.refresh_all()
            QMessageBox.information(self, "還原成功", "資料庫已成功還原並重新載入。")
        except Exception as exc:
            QMessageBox.critical(self, "還原失敗", f"還原過程發生錯誤：\n{exc}")

    # ---------------- Data Refresh ----------------

    def refresh_all(self) -> None:
        self.refresh_tasks()
        self.refresh_history()
        self.refresh_analytics()
        self._on_timer_tick(self.engine.remaining_seconds, self.engine.planned_seconds)
        self._on_timer_state_changed(self.engine.mode.value, self.engine.state.value)

    def refresh_tasks(self) -> None:
        tasks = self.db.list_tasks(
            keyword=self.search_input.text(),
            status_filter=str(self.status_filter_combo.currentData()),
            priority_filter=str(self.priority_filter_combo.currentData()),
            sort_by=str(self.sort_combo.currentData()),
        )

        status_label_map = {
            "todo": "待辦",
            "in_progress": "進行中",
            "completed": "已完成",
        }
        priority_color_map = {
            "高": QColor("#DC2626"),
            "中": QColor("#D97706"),
            "低": QColor("#2563EB"),
        }

        self.task_table.setRowCount(len(tasks))
        for row_idx, t in enumerate(tasks):
            st_item = QTableWidgetItem(status_label_map.get(t.status, t.status))
            st_item.setData(Qt.ItemDataRole.UserRole, t.id)
            st_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)

            pr_item = QTableWidgetItem(t.priority)
            pr_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            if t.priority in priority_color_map:
                pr_item.setForeground(priority_color_map[t.priority])

            cat_item = QTableWidgetItem(t.category)
            cat_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)

            title_text = t.title if not t.description else f"{t.title}  —  {t.description}"
            title_item = QTableWidgetItem(title_text)
            if t.status == "completed":
                font = title_item.font()
                font.setStrikeOut(True)
                title_item.setFont(font)
                title_item.setForeground(QColor("#94A3B8"))

            pomo_item = QTableWidgetItem(f"{t.completed_pomodoros} / {t.estimated_pomodoros} 顆")
            pomo_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)

            focus_item = QTableWidgetItem(format_duration(t.total_focus_seconds))
            focus_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)

            due_item = QTableWidgetItem(t.due_date if t.due_date else "無期限")
            due_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            if not t.due_date:
                due_item.setForeground(QColor("#94A3B8"))

            self.task_table.setItem(row_idx, 0, st_item)
            self.task_table.setItem(row_idx, 1, pr_item)
            self.task_table.setItem(row_idx, 2, cat_item)
            self.task_table.setItem(row_idx, 3, title_item)
            self.task_table.setItem(row_idx, 4, pomo_item)
            self.task_table.setItem(row_idx, 5, focus_item)
            self.task_table.setItem(row_idx, 6, due_item)

        # 清除預設焦點與選取狀態，避免開啟時出現突兀的深藍已選取列
        self.task_table.clearSelection()
        self.task_table.setCurrentCell(-1, -1)

        # 同步更新上方專注綁定下拉選單（保留目前選取項）
        prev_id = self.engine.active_task_id
        active_tasks = self.db.list_tasks(status_filter="active", sort_by="priority")
        self.active_task_combo.blockSignals(True)
        self.active_task_combo.clear()
        self.active_task_combo.addItem("自由專注（未綁定任務）", None)
        for t in active_tasks:
            self.active_task_combo.addItem(f"[{t.category}] {t.title}", t.id)

        target_idx = self.active_task_combo.findData(prev_id)
        if target_idx >= 0:
            self.active_task_combo.setCurrentIndex(target_idx)
        else:
            self.active_task_combo.setCurrentIndex(0)
            if self.engine.state == TimerState.IDLE:
                self.engine.bind_task(None, "自由專注（未綁定任務）")
        self.active_task_combo.blockSignals(False)

    def refresh_history(self) -> None:
        sessions = self.db.list_sessions(
            keyword=self.hist_search_input.text(),
            session_type=str(self.hist_type_combo.currentData()),
            status_filter=str(self.hist_status_combo.currentData()),
            days=int(self.hist_days_combo.currentData()),
        )
        type_map = {
            "focus": "專注時段",
            "short_break": "短休息",
            "long_break": "長休息",
        }
        status_map = {
            "completed": "完整完成",
            "interrupted": "中途結束",
        }

        self.history_table.setRowCount(len(sessions))
        for row_idx, s in enumerate(sessions):
            time_item = QTableWidgetItem(s.started_at)
            time_item.setData(Qt.ItemDataRole.UserRole, s.id)
            time_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)

            type_item = QTableWidgetItem(type_map.get(s.session_type, s.session_type))
            type_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)

            task_item = QTableWidgetItem(s.task_title)

            st_item = QTableWidgetItem(status_map.get(s.status, s.status))
            st_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            if s.status == "completed":
                st_item.setForeground(QColor("#059669"))
            else:
                st_item.setForeground(QColor("#D97706"))

            act_min = round(s.actual_seconds / 60, 1)
            plan_min = round(s.planned_seconds / 60, 1)
            dur_item = QTableWidgetItem(f"{act_min} / {plan_min} 分鐘")
            dur_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)

            note_item = QTableWidgetItem(s.note or "—")

            self.history_table.setItem(row_idx, 0, time_item)
            self.history_table.setItem(row_idx, 1, type_item)
            self.history_table.setItem(row_idx, 2, task_item)
            self.history_table.setItem(row_idx, 3, st_item)
            self.history_table.setItem(row_idx, 4, dur_item)
            self.history_table.setItem(row_idx, 5, note_item)

        self.history_table.clearSelection()
        self.history_table.setCurrentCell(-1, -1)

    def refresh_analytics(self) -> None:
        metrics = self.db.get_summary_metrics()
        self.kpi_today_lbl.setText(format_duration(metrics["today_seconds"]))
        self.kpi_total_lbl.setText(format_duration(metrics["total_seconds"]))
        self.kpi_rate_lbl.setText(f"{metrics['completion_rate']}%")
        self.kpi_tasks_lbl.setText(f"{metrics['done_tasks']} / {metrics['total_tasks']}")

        days = int(self.chart_range_combo.currentData() or 14)
        daily_data = self.db.get_daily_focus_minutes(days=days)
        category_data = self.db.get_focus_by_category(days=30)
        self.chart_widget.update_charts(daily_data, category_data)

    def closeEvent(self, event: QCloseEvent) -> None:
        if self.engine.state != TimerState.IDLE:
            reply = QMessageBox.question(
                self,
                "專注計時進行中",
                "目前仍有專注或休息計時進行中。\n離開前是否將已累計的有效時長結算並儲存？",
                QMessageBox.StandardButton.Yes
                | QMessageBox.StandardButton.No
                | QMessageBox.StandardButton.Cancel,
                QMessageBox.StandardButton.Yes,
            )
            if reply == QMessageBox.StandardButton.Cancel:
                event.ignore()
                return
            if reply == QMessageBox.StandardButton.Yes:
                self.engine.stop_and_settle(note="關閉程式前自動結算")
        event.accept()