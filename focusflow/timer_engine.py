from __future__ import annotations

import time
from datetime import datetime
from enum import Enum
from typing import Optional

from PySide6.QtCore import QObject, QTimer, Signal

from focusflow.models import AppSettings


class SessionMode(str, Enum):
    FOCUS = "focus"
    SHORT_BREAK = "short_break"
    LONG_BREAK = "long_break"


class TimerState(str, Enum):
    IDLE = "idle"
    RUNNING = "running"
    PAUSED = "paused"


class FocusTimerEngine(QObject):
    """基於 monotonic 時鐘的專注計時狀態機，防止時間飄移。"""

    tick = Signal(int, int)  # (remaining_seconds, planned_seconds)
    state_changed = Signal(str, str)  # (mode.value, state.value)
    session_finished = Signal(dict)  # 結算資料字典
    notice = Signal(str)  # 狀態提示訊息

    MIN_VALID_FOCUS_SECONDS = 60

    def __init__(self, settings: AppSettings, parent: Optional[QObject] = None) -> None:
        super().__init__(parent)
        self.settings = settings
        self.mode: SessionMode = SessionMode.FOCUS
        self.state: TimerState = TimerState.IDLE

        self.active_task_id: Optional[int] = None
        self.active_task_title: str = "自由專注（未綁定任務）"
        self.completed_focus_cycle: int = 0

        self._planned_seconds: int = self._duration_for_mode(self.mode)
        self._remaining_seconds: int = self._planned_seconds
        self._accumulated_elapsed: float = 0.0
        self._segment_start_mono: Optional[float] = None
        self._session_started_at: Optional[str] = None

        self._ticker = QTimer(self)
        self._ticker.setInterval(250)
        self._ticker.timeout.connect(self._on_timeout)

    def _duration_for_mode(self, mode: SessionMode) -> int:
        if mode == SessionMode.FOCUS:
            return self.settings.focus_minutes * 60
        if mode == SessionMode.SHORT_BREAK:
            return self.settings.short_break_minutes * 60
        return self.settings.long_break_minutes * 60

    @property
    def planned_seconds(self) -> int:
        return self._planned_seconds

    @property
    def remaining_seconds(self) -> int:
        return self._remaining_seconds

    def update_settings(self, settings: AppSettings) -> None:
        self.settings = settings
        if self.state == TimerState.IDLE:
            self._planned_seconds = self._duration_for_mode(self.mode)
            self._remaining_seconds = self._planned_seconds
            self.tick.emit(self._remaining_seconds, self._planned_seconds)

    def bind_task(self, task_id: Optional[int], task_title: str) -> None:
        if self.state != TimerState.IDLE and self.mode == SessionMode.FOCUS:
            self.notice.emit("計時進行中，請先結束或重置目前時段再切換任務。")
            return
        self.active_task_id = task_id
        self.active_task_title = task_title if task_id is not None else "自由專注（未綁定任務）"

    def set_mode(self, mode: SessionMode) -> None:
        if self.state != TimerState.IDLE:
            self.notice.emit("請先結束目前進行中的計時，再切換模式。")
            return
        self.mode = mode
        self._planned_seconds = self._duration_for_mode(mode)
        self._remaining_seconds = self._planned_seconds
        self._accumulated_elapsed = 0.0
        self._session_started_at = None
        self.state_changed.emit(self.mode.value, self.state.value)
        self.tick.emit(self._remaining_seconds, self._planned_seconds)

    def start_or_resume(self) -> None:
        if self.state == TimerState.RUNNING:
            return
        if self.state == TimerState.IDLE:
            self._planned_seconds = self._duration_for_mode(self.mode)
            self._remaining_seconds = self._planned_seconds
            self._accumulated_elapsed = 0.0
            self._session_started_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        self._segment_start_mono = time.monotonic()
        self.state = TimerState.RUNNING
        self._ticker.start()
        self.state_changed.emit(self.mode.value, self.state.value)
        self.tick.emit(self._remaining_seconds, self._planned_seconds)

    def pause(self) -> None:
        if self.state != TimerState.RUNNING:
            return
        if self._segment_start_mono is not None:
            self._accumulated_elapsed += time.monotonic() - self._segment_start_mono
            self._segment_start_mono = None
        self._ticker.stop()
        self.state = TimerState.PAUSED
        self.state_changed.emit(self.mode.value, self.state.value)

    def stop_and_settle(self, note: str = "") -> None:
        """手動提前結束目前計時並依規則結算。"""
        if self.state == TimerState.IDLE:
            return
        elapsed = self._current_elapsed_seconds()
        self._ticker.stop()
        self._finalize_session(
            actual_seconds=elapsed,
            completed=False,
            note=note,
        )

    def _current_elapsed_seconds(self) -> int:
        total = self._accumulated_elapsed
        if self.state == TimerState.RUNNING and self._segment_start_mono is not None:
            total += time.monotonic() - self._segment_start_mono
        return min(self._planned_seconds, max(0, int(round(total))))

    def _on_timeout(self) -> None:
        if self.state != TimerState.RUNNING:
            return
        elapsed = self._current_elapsed_seconds()
        rem = max(0, self._planned_seconds - elapsed)
        if rem != self._remaining_seconds:
            self._remaining_seconds = rem
            self.tick.emit(self._remaining_seconds, self._planned_seconds)

        if elapsed >= self._planned_seconds:
            self._ticker.stop()
            self._finalize_session(
                actual_seconds=self._planned_seconds,
                completed=True,
                note="",
            )

    def _finalize_session(self, actual_seconds: int, completed: bool, note: str) -> None:
        finished_mode = self.mode
        started_at = self._session_started_at or datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        ended_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        should_record = False
        if finished_mode == SessionMode.FOCUS:
            if completed or actual_seconds >= self.MIN_VALID_FOCUS_SECONDS:
                should_record = True
            else:
                self.notice.emit("專注未滿 1 分鐘，本次不計入有效統計。")
        else:
            # 休息時段僅在完整完成時記錄，避免跳過休息產生雜訊
            should_record = completed

        payload = {
            "should_record": should_record,
            "task_id": self.active_task_id if finished_mode == SessionMode.FOCUS else None,
            "task_title": (
                self.active_task_title
                if finished_mode == SessionMode.FOCUS
                else ("短休息" if finished_mode == SessionMode.SHORT_BREAK else "長休息")
            ),
            "session_type": finished_mode.value,
            "planned_seconds": self._planned_seconds,
            "actual_seconds": actual_seconds,
            "status": "completed" if completed else "interrupted",
            "started_at": started_at,
            "ended_at": ended_at,
            "note": note,
        }

        # 決定下一個預設模式
        auto_next = False
        if finished_mode == SessionMode.FOCUS and completed:
            self.completed_focus_cycle += 1
            if self.completed_focus_cycle % self.settings.long_break_interval == 0:
                next_mode = SessionMode.LONG_BREAK
            else:
                next_mode = SessionMode.SHORT_BREAK
            auto_next = self.settings.auto_start_break
        elif finished_mode in (SessionMode.SHORT_BREAK, SessionMode.LONG_BREAK):
            next_mode = SessionMode.FOCUS
            auto_next = completed and self.settings.auto_start_focus
        else:
            next_mode = SessionMode.FOCUS

        self.mode = next_mode
        self.state = TimerState.IDLE
        self._planned_seconds = self._duration_for_mode(self.mode)
        self._remaining_seconds = self._planned_seconds
        self._accumulated_elapsed = 0.0
        self._segment_start_mono = None
        self._session_started_at = None

        self.session_finished.emit(payload)
        self.state_changed.emit(self.mode.value, self.state.value)
        self.tick.emit(self._remaining_seconds, self._planned_seconds)

        if auto_next:
            self.start_or_resume()