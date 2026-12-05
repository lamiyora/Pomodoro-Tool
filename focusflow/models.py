from __future__ import annotations

from dataclasses import dataclass
from typing import Optional


@dataclass(slots=True)
class Task:
    id: Optional[int]
    title: str
    description: str = ""
    category: str = "一般"
    priority: str = "中"  # 高 / 中 / 低
    status: str = "todo"  # todo / in_progress / completed
    estimated_pomodoros: int = 1
    completed_pomodoros: int = 0
    total_focus_seconds: int = 0
    due_date: str = ""  # YYYY-MM-DD 或空字串
    created_at: str = ""
    updated_at: str = ""


@dataclass(slots=True)
class FocusSession:
    id: Optional[int]
    task_id: Optional[int]
    task_title: str
    session_type: str  # focus / short_break / long_break
    planned_seconds: int
    actual_seconds: int
    status: str  # completed / interrupted
    started_at: str
    ended_at: str
    note: str = ""


@dataclass(slots=True)
class AppSettings:
    focus_minutes: int = 25
    short_break_minutes: int = 5
    long_break_minutes: int = 15
    long_break_interval: int = 4
    auto_start_break: bool = False
    auto_start_focus: bool = False
    enable_beep: bool = True