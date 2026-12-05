from __future__ import annotations

import csv
import shutil
import sqlite3
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Optional

from focusflow.models import AppSettings, FocusSession, Task


class DatabaseManager:
    """負責 SQLite 資料持久化、交易控制、統計聚合與備份匯出。"""

    def __init__(self, db_path: Path | str) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path, timeout=10.0)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        conn.execute("PRAGMA journal_mode = WAL;")
        return conn

    def _init_schema(self) -> None:
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS tasks (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    title TEXT NOT NULL,
                    description TEXT NOT NULL DEFAULT '',
                    category TEXT NOT NULL DEFAULT '一般',
                    priority TEXT NOT NULL DEFAULT '中',
                    status TEXT NOT NULL DEFAULT 'todo',
                    estimated_pomodoros INTEGER NOT NULL DEFAULT 1,
                    completed_pomodoros INTEGER NOT NULL DEFAULT 0,
                    total_focus_seconds INTEGER NOT NULL DEFAULT 0,
                    due_date TEXT NOT NULL DEFAULT '',
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS focus_sessions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    task_id INTEGER NULL,
                    task_title TEXT NOT NULL,
                    session_type TEXT NOT NULL,
                    planned_seconds INTEGER NOT NULL,
                    actual_seconds INTEGER NOT NULL,
                    status TEXT NOT NULL,
                    started_at TEXT NOT NULL,
                    ended_at TEXT NOT NULL,
                    note TEXT NOT NULL DEFAULT '',
                    FOREIGN KEY (task_id) REFERENCES tasks(id) ON DELETE SET NULL
                );

                CREATE TABLE IF NOT EXISTS settings (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL
                );

                CREATE INDEX IF NOT EXISTS idx_tasks_status ON tasks(status);
                CREATE INDEX IF NOT EXISTS idx_sessions_started_at ON focus_sessions(started_at);
                CREATE INDEX IF NOT EXISTS idx_sessions_task_id ON focus_sessions(task_id);
                """
            )
            self._ensure_default_settings(conn)

    def _ensure_default_settings(self, conn: sqlite3.Connection) -> None:
        defaults = {
            "focus_minutes": "25",
            "short_break_minutes": "5",
            "long_break_minutes": "15",
            "long_break_interval": "4",
            "auto_start_break": "0",
            "auto_start_focus": "0",
            "enable_beep": "1",
        }
        for key, value in defaults.items():
            conn.execute(
                "INSERT OR IGNORE INTO settings (key, value) VALUES (?, ?);",
                (key, value),
            )

    @staticmethod
    def _now_str() -> str:
        return datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    # ---------------- Settings ----------------

    def get_settings(self) -> AppSettings:
        with self._connect() as conn:
            rows = conn.execute("SELECT key, value FROM settings;").fetchall()
        data = {row["key"]: row["value"] for row in rows}
        return AppSettings(
            focus_minutes=max(1, int(data.get("focus_minutes", 25))),
            short_break_minutes=max(1, int(data.get("short_break_minutes", 5))),
            long_break_minutes=max(1, int(data.get("long_break_minutes", 15))),
            long_break_interval=max(2, int(data.get("long_break_interval", 4))),
            auto_start_break=data.get("auto_start_break", "0") == "1",
            auto_start_focus=data.get("auto_start_focus", "0") == "1",
            enable_beep=data.get("enable_beep", "1") == "1",
        )

    def save_settings(self, settings: AppSettings) -> None:
        pairs = [
            ("focus_minutes", str(settings.focus_minutes)),
            ("short_break_minutes", str(settings.short_break_minutes)),
            ("long_break_minutes", str(settings.long_break_minutes)),
            ("long_break_interval", str(settings.long_break_interval)),
            ("auto_start_break", "1" if settings.auto_start_break else "0"),
            ("auto_start_focus", "1" if settings.auto_start_focus else "0"),
            ("enable_beep", "1" if settings.enable_beep else "0"),
        ]
        with self._connect() as conn:
            conn.executemany(
                "INSERT OR REPLACE INTO settings (key, value) VALUES (?, ?);",
                pairs,
            )

    # ---------------- Tasks ----------------

    def create_task(self, task: Task) -> int:
        now = self._now_str()
        with self._connect() as conn:
            cursor = conn.execute(
                """
                INSERT INTO tasks (
                    title, description, category, priority, status,
                    estimated_pomodoros, completed_pomodoros, total_focus_seconds,
                    due_date, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
                """,
                (
                    task.title.strip(),
                    task.description.strip(),
                    task.category.strip() or "一般",
                    task.priority,
                    task.status,
                    max(1, int(task.estimated_pomodoros)),
                    max(0, int(task.completed_pomodoros)),
                    max(0, int(task.total_focus_seconds)),
                    task.due_date.strip(),
                    now,
                    now,
                ),
            )
            return int(cursor.lastrowid)

    def update_task(self, task: Task) -> None:
        if task.id is None:
            raise ValueError("更新任務時必須提供有效的任務 ID。")
        now = self._now_str()
        with self._connect() as conn:
            conn.execute(
                """
                UPDATE tasks
                SET title = ?,
                    description = ?,
                    category = ?,
                    priority = ?,
                    status = ?,
                    estimated_pomodoros = ?,
                    due_date = ?,
                    updated_at = ?
                WHERE id = ?;
                """,
                (
                    task.title.strip(),
                    task.description.strip(),
                    task.category.strip() or "一般",
                    task.priority,
                    task.status,
                    max(1, int(task.estimated_pomodoros)),
                    task.due_date.strip(),
                    now,
                    task.id,
                ),
            )

    def update_task_status(self, task_id: int, status: str) -> None:
        now = self._now_str()
        with self._connect() as conn:
            conn.execute(
                "UPDATE tasks SET status = ?, updated_at = ? WHERE id = ?;",
                (status, now, task_id),
            )

    def delete_task(self, task_id: int) -> None:
        with self._connect() as conn:
            conn.execute("DELETE FROM tasks WHERE id = ?;", (task_id,))

    def get_task(self, task_id: int) -> Optional[Task]:
        with self._connect() as conn:
            row = conn.execute("SELECT * FROM tasks WHERE id = ?;", (task_id,)).fetchone()
        return self._row_to_task(row) if row else None

    def list_tasks(
        self,
        keyword: str = "",
        status_filter: str = "all",
        priority_filter: str = "all",
        category_filter: str = "all",
        sort_by: str = "priority",
    ) -> list[Task]:
        conditions: list[str] = []
        params: list[Any] = []

        if keyword.strip():
            conditions.append("(title LIKE ? OR description LIKE ? OR category LIKE ?)")
            like_kw = f"%{keyword.strip()}%"
            params.extend([like_kw, like_kw, like_kw])

        if status_filter != "all":
            if status_filter == "active":
                conditions.append("status IN ('todo', 'in_progress')")
            else:
                conditions.append("status = ?")
                params.append(status_filter)

        if priority_filter != "all":
            conditions.append("priority = ?")
            params.append(priority_filter)

        if category_filter != "all":
            conditions.append("category = ?")
            params.append(category_filter)

        where_clause = f"WHERE {' AND '.join(conditions)}" if conditions else ""

        order_map = {
            "priority": """
                CASE status
                    WHEN 'in_progress' THEN 1
                    WHEN 'todo' THEN 2
                    WHEN 'completed' THEN 3
                    ELSE 4
                END ASC,
                CASE priority
                    WHEN '高' THEN 1
                    WHEN '中' THEN 2
                    WHEN '低' THEN 3
                    ELSE 4
                END ASC,
                updated_at DESC
            """,
            "due_date": """
                CASE WHEN due_date = '' THEN 1 ELSE 0 END ASC,
                due_date ASC,
                id DESC
            """,
            "created_desc": "created_at DESC, id DESC",
            "focus_desc": "total_focus_seconds DESC, id DESC",
        }
        order_clause = order_map.get(sort_by, order_map["priority"])

        query = f"SELECT * FROM tasks {where_clause} ORDER BY {order_clause};"
        with self._connect() as conn:
            rows = conn.execute(query, params).fetchall()
        return [self._row_to_task(r) for r in rows]

    def list_categories(self) -> list[str]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT DISTINCT category FROM tasks WHERE category <> '' ORDER BY category ASC;"
            ).fetchall()
        base = ["工作", "學習", "專案", "生活", "一般"]
        existing = [r["category"] for r in rows]
        merged: list[str] = []
        for item in base + existing:
            if item not in merged:
                merged.append(item)
        return merged

    @staticmethod
    def _row_to_task(row: sqlite3.Row) -> Task:
        return Task(
            id=int(row["id"]),
            title=str(row["title"]),
            description=str(row["description"]),
            category=str(row["category"]),
            priority=str(row["priority"]),
            status=str(row["status"]),
            estimated_pomodoros=int(row["estimated_pomodoros"]),
            completed_pomodoros=int(row["completed_pomodoros"]),
            total_focus_seconds=int(row["total_focus_seconds"]),
            due_date=str(row["due_date"]),
            created_at=str(row["created_at"]),
            updated_at=str(row["updated_at"]),
        )

    # ---------------- Focus Sessions ----------------

    def record_session(self, session: FocusSession) -> int:
        now = self._now_str()
        with self._connect() as conn:
            cursor = conn.execute(
                """
                INSERT INTO focus_sessions (
                    task_id, task_title, session_type, planned_seconds,
                    actual_seconds, status, started_at, ended_at, note
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?);
                """,
                (
                    session.task_id,
                    session.task_title,
                    session.session_type,
                    max(0, int(session.planned_seconds)),
                    max(0, int(session.actual_seconds)),
                    session.status,
                    session.started_at,
                    session.ended_at,
                    session.note.strip(),
                ),
            )
            session_id = int(cursor.lastrowid)

            if session.session_type == "focus" and session.task_id is not None:
                add_pomo = 1 if session.status == "completed" else 0
                conn.execute(
                    """
                    UPDATE tasks
                    SET completed_pomodoros = completed_pomodoros + ?,
                        total_focus_seconds = total_focus_seconds + ?,
                        status = CASE WHEN status = 'todo' THEN 'in_progress' ELSE status END,
                        updated_at = ?
                    WHERE id = ?;
                    """,
                    (add_pomo, max(0, int(session.actual_seconds)), now, session.task_id),
                )
            return session_id

    def list_sessions(
        self,
        keyword: str = "",
        session_type: str = "all",
        status_filter: str = "all",
        days: int = 30,
    ) -> list[FocusSession]:
        conditions: list[str] = []
        params: list[Any] = []

        if days > 0:
            cutoff = (datetime.now() - timedelta(days=days)).strftime("%Y-%m-%d 00:00:00")
            conditions.append("started_at >= ?")
            params.append(cutoff)

        if keyword.strip():
            conditions.append("(task_title LIKE ? OR note LIKE ?)")
            kw = f"%{keyword.strip()}%"
            params.extend([kw, kw])

        if session_type != "all":
            conditions.append("session_type = ?")
            params.append(session_type)

        if status_filter != "all":
            conditions.append("status = ?")
            params.append(status_filter)

        where_clause = f"WHERE {' AND '.join(conditions)}" if conditions else ""
        query = f"SELECT * FROM focus_sessions {where_clause} ORDER BY started_at DESC, id DESC;"
        with self._connect() as conn:
            rows = conn.execute(query, params).fetchall()

        return [
            FocusSession(
                id=int(r["id"]),
                task_id=int(r["task_id"]) if r["task_id"] is not None else None,
                task_title=str(r["task_title"]),
                session_type=str(r["session_type"]),
                planned_seconds=int(r["planned_seconds"]),
                actual_seconds=int(r["actual_seconds"]),
                status=str(r["status"]),
                started_at=str(r["started_at"]),
                ended_at=str(r["ended_at"]),
                note=str(r["note"]),
            )
            for r in rows
        ]

    def delete_session(self, session_id: int) -> None:
        with self._connect() as conn:
            conn.execute("DELETE FROM focus_sessions WHERE id = ?;", (session_id,))

    # ---------------- Statistics ----------------

    def get_summary_metrics(self) -> dict[str, Any]:
        today_prefix = f"{datetime.now().strftime('%Y-%m-%d')}%"
        with self._connect() as conn:
            today_row = conn.execute(
                """
                SELECT
                    COALESCE(SUM(actual_seconds), 0) AS sec,
                    COALESCE(SUM(CASE WHEN status = 'completed' THEN 1 ELSE 0 END), 0) AS completed_cnt,
                    COUNT(*) AS total_cnt
                FROM focus_sessions
                WHERE session_type = 'focus' AND started_at LIKE ?;
                """,
                (today_prefix,),
            ).fetchone()

            total_row = conn.execute(
                """
                SELECT
                    COALESCE(SUM(actual_seconds), 0) AS sec,
                    COALESCE(SUM(CASE WHEN status = 'completed' THEN 1 ELSE 0 END), 0) AS completed_cnt,
                    COUNT(*) AS total_cnt
                FROM focus_sessions
                WHERE session_type = 'focus';
                """
            ).fetchone()

            task_row = conn.execute(
                """
                SELECT
                    COUNT(*) AS total_tasks,
                    COALESCE(SUM(CASE WHEN status = 'completed' THEN 1 ELSE 0 END), 0) AS done_tasks
                FROM tasks;
                """
            ).fetchone()

        total_sessions = int(total_row["total_cnt"])
        completed_sessions = int(total_row["completed_cnt"])
        completion_rate = (
            round((completed_sessions / total_sessions) * 100, 1) if total_sessions > 0 else 0.0
        )

        return {
            "today_seconds": int(today_row["sec"]),
            "today_completed": int(today_row["completed_cnt"]),
            "total_seconds": int(total_row["sec"]),
            "total_completed": completed_sessions,
            "completion_rate": completion_rate,
            "total_tasks": int(task_row["total_tasks"]),
            "done_tasks": int(task_row["done_tasks"]),
        }

    def get_daily_focus_minutes(self, days: int = 14) -> list[tuple[str, float]]:
        days = max(1, days)
        start_dt = datetime.now() - timedelta(days=days - 1)
        start_str = start_dt.strftime("%Y-%m-%d 00:00:00")

        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT substr(started_at, 1, 10) AS day_str,
                       COALESCE(SUM(actual_seconds), 0) AS total_sec
                FROM focus_sessions
                WHERE session_type = 'focus' AND started_at >= ?
                GROUP BY day_str;
                """,
                (start_str,),
            ).fetchall()

        lookup = {str(r["day_str"]): round(int(r["total_sec"]) / 60.0, 1) for r in rows}
        result: list[tuple[str, float]] = []
        for i in range(days):
            d = (start_dt + timedelta(days=i)).strftime("%Y-%m-%d")
            result.append((d[5:], lookup.get(d, 0.0)))  # MM-DD
        return result

    def get_focus_by_category(self, days: int = 30) -> list[tuple[str, float]]:
        cutoff = (datetime.now() - timedelta(days=days)).strftime("%Y-%m-%d 00:00:00")
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT COALESCE(t.category, '未分類/已刪除任務') AS cat,
                       COALESCE(SUM(s.actual_seconds), 0) AS total_sec
                FROM focus_sessions s
                LEFT JOIN tasks t ON s.task_id = t.id
                WHERE s.session_type = 'focus' AND s.started_at >= ?
                GROUP BY cat
                HAVING total_sec > 0
                ORDER BY total_sec DESC;
                """,
                (cutoff,),
            ).fetchall()
        return [(str(r["cat"]), round(int(r["total_sec"]) / 60.0, 1)) for r in rows]

    # ---------------- Export & Backup ----------------

    def export_sessions_csv(self, target_path: Path | str) -> int:
        sessions = self.list_sessions(days=0)
        type_map = {
            "focus": "專注",
            "short_break": "短休息",
            "long_break": "長休息",
        }
        status_map = {
            "completed": "完整完成",
            "interrupted": "中途結束",
        }
        with open(target_path, "w", newline="", encoding="utf-8-sig") as f:
            writer = csv.writer(f)
            writer.writerow(
                [
                    "紀錄ID",
                    "關聯任務",
                    "時段類型",
                    "狀態",
                    "計畫時長(秒)",
                    "實際時長(秒)",
                    "開始時間",
                    "結束時間",
                    "備註",
                ]
            )
            for s in sessions:
                writer.writerow(
                    [
                        s.id,
                        s.task_title,
                        type_map.get(s.session_type, s.session_type),
                        status_map.get(s.status, s.status),
                        s.planned_seconds,
                        s.actual_seconds,
                        s.started_at,
                        s.ended_at,
                        s.note,
                    ]
                )
        return len(sessions)

    def backup_database(self, target_path: Path | str) -> None:
        target = Path(target_path)
        with self._connect() as src_conn:
            with sqlite3.connect(target) as dst_conn:
                src_conn.backup(dst_conn)

    def restore_database(self, source_path: Path | str) -> None:
        source = Path(source_path)
        # 先驗證檔案是否為合法 SQLite 資料庫且包含必要資料表
        with sqlite3.connect(source) as check_conn:
            tables = {
                row[0]
                for row in check_conn.execute(
                    "SELECT name FROM sqlite_master WHERE type='table';"
                ).fetchall()
            }
        required = {"tasks", "focus_sessions", "settings"}
        if not required.issubset(tables):
            raise ValueError("所選檔案不是有效的 FocusFlow 資料庫備份檔。")

        with sqlite3.connect(source) as src_conn:
            with self._connect() as dst_conn:
                src_conn.backup(dst_conn)
        self._init_schema()