import sqlite3
from calendar import monthrange
from collections.abc import Generator
from contextlib import contextmanager
from datetime import datetime, timedelta
from pathlib import Path

STATUSES = ("Ожидает", "Готово", "Просрочено", "Отменено")
NO_REPEAT = "Нет"
RECURRENCES = (NO_REPEAT, "Ежедневно", "Еженедельно", "Ежемесячно")
DEFAULT_DB_PATH = Path(__file__).resolve().parent.parent / "reminders.db"


class ReminderDatabase:
    def __init__(self, db_path: str | Path = DEFAULT_DB_PATH) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.initdatabase()

    @contextmanager
    def _connect(self) -> Generator[sqlite3.Connection, None, None]:
        connection = sqlite3.connect(self.db_path)
        connection.row_factory = sqlite3.Row
        try:
            with connection:
                yield connection
        finally:
            connection.close()

    def initdatabase(self) -> None:
        with self._connect() as connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS reminders (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    title TEXT NOT NULL,
                    description TEXT NOT NULL DEFAULT '',
                    due_at TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT 'Ожидает'
                        CHECK (status IN ('Ожидает', 'Готово', 'Просрочено', 'Отменено')),
                    created_at TEXT NOT NULL,
                    notified INTEGER NOT NULL DEFAULT 0
                        CHECK (notified IN (0, 1)),
                    repeat_rule TEXT NOT NULL DEFAULT 'Нет',
                    repeat_day INTEGER
                )
                """
            )
            columns = {
                row["name"]
                for row in connection.execute("PRAGMA table_info(reminders)")
            }
            if "notified" not in columns:
                connection.execute(
                    """
                    ALTER TABLE reminders
                    ADD COLUMN notified INTEGER NOT NULL DEFAULT 0
                        CHECK (notified IN (0, 1))
                    """
                )
            if "repeat_rule" not in columns:
                connection.execute(
                    """
                    ALTER TABLE reminders
                    ADD COLUMN repeat_rule TEXT NOT NULL DEFAULT 'Нет'
                    """
                )
            if "repeat_day" not in columns:
                connection.execute(
                    "ALTER TABLE reminders ADD COLUMN repeat_day INTEGER"
                )

    def add_reminder(
        self,
        title: str,
        description: str,
        due_at: str | datetime,
        repeat_rule: str = NO_REPEAT,
    ) -> int:
        if repeat_rule not in RECURRENCES:
            raise ValueError(f"Недопустимое повторение: {repeat_rule}")
        due_datetime = (
            due_at if isinstance(due_at, datetime) else datetime.fromisoformat(due_at)
        )
        due_value = due_datetime.isoformat(timespec="seconds")
        created_at = datetime.now().isoformat(timespec="seconds")
        repeat_day = due_datetime.day if repeat_rule == "Ежемесячно" else None
        with self._connect() as connection:
            cursor = connection.execute(
                """
                INSERT INTO reminders (
                    title, description, due_at, created_at, repeat_rule, repeat_day
                )
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (title, description, due_value, created_at, repeat_rule, repeat_day),
            )
            if cursor.lastrowid is None:
                raise RuntimeError("Не удалось получить ID созданного напоминания.")
            return cursor.lastrowid

    def get_all_reminders(self, status: str | None = None) -> list[sqlite3.Row]:
        with self._connect() as connection:
            if status is None:
                return connection.execute(
                    "SELECT * FROM reminders ORDER BY due_at, id"
                ).fetchall()
            return connection.execute(
                """
                SELECT * FROM reminders
                WHERE status = ?
                ORDER BY due_at, id
                """,
                (status,),
            ).fetchall()

    def get_due_reminders(self, now: datetime | None = None) -> list[sqlite3.Row]:
        current_time = (now or datetime.now()).isoformat(timespec="seconds")
        with self._connect() as connection:
            return connection.execute(
                """
                SELECT * FROM reminders
                WHERE status = 'Ожидает'
                    AND due_at <= ? AND notified = 0
                ORDER BY due_at, id
                """,
                (current_time,),
            ).fetchall()

    def sort_by_due_time(
        self, reminders: list[sqlite3.Row] | None = None
    ) -> list[sqlite3.Row]:
        items = reminders if reminders is not None else self.get_all_reminders()
        return sorted(items, key=lambda reminder: (reminder["due_at"], reminder["id"]))

    def update_status(self, reminder_id: int, status: str) -> None:
        if status not in STATUSES:
            raise ValueError(f"Недопустимый статус: {status}")
        with self._connect() as connection:
            connection.execute(
                "UPDATE reminders SET status = ? WHERE id = ?",
                (status, reminder_id),
            )

    def delete_reminder(self, reminder_id: int) -> None:
        with self._connect() as connection:
            connection.execute("DELETE FROM reminders WHERE id = ?", (reminder_id,))

    def mark_overdue(self, now: datetime | None = None) -> int:
        cutoff = ((now or datetime.now()) - timedelta(minutes=1)).isoformat()
        with self._connect() as connection:
            cursor = connection.execute(
                """
                UPDATE reminders
                SET status = 'Просрочено'
                WHERE status = 'Ожидает' AND due_at < ?
                """,
                (cutoff,),
            )
            return cursor.rowcount

    @staticmethod
    def _next_occurrence(
        due_at: datetime, repeat_rule: str, repeat_day: int | None
    ) -> datetime:
        if repeat_rule == "Ежедневно":
            return due_at + timedelta(days=1)
        if repeat_rule == "Еженедельно":
            return due_at + timedelta(weeks=1)
        if repeat_rule == "Ежемесячно":
            next_year = due_at.year + (due_at.month == 12)
            next_month = due_at.month % 12 + 1
            day = min(repeat_day or due_at.day, monthrange(next_year, next_month)[1])
            return due_at.replace(year=next_year, month=next_month, day=day)
        raise ValueError(f"Недопустимое повторение: {repeat_rule}")

    def complete_and_schedule_next(
        self, reminder_id: int, now: datetime | None = None
    ) -> int | None:
        completed_at = now or datetime.now()
        with self._connect() as connection:
            reminder = connection.execute(
                "SELECT * FROM reminders WHERE id = ?", (reminder_id,)
            ).fetchone()
            if reminder is None or reminder["status"] not in ("Ожидает", "Просрочено"):
                return None

            connection.execute(
                """
                UPDATE reminders
                SET status = 'Готово', notified = 1
                WHERE id = ?
                """,
                (reminder_id,),
            )
            repeat_rule = reminder["repeat_rule"]
            if repeat_rule == NO_REPEAT:
                return None

            original_due = datetime.fromisoformat(reminder["due_at"])
            next_due = self._next_occurrence(
                original_due, repeat_rule, reminder["repeat_day"]
            )
            while next_due <= completed_at:
                next_due = self._next_occurrence(
                    next_due, repeat_rule, reminder["repeat_day"]
                )

            cursor = connection.execute(
                """
                INSERT INTO reminders (
                    title, description, due_at, status, created_at, repeat_rule,
                    repeat_day
                )
                VALUES (?, ?, ?, 'Ожидает', ?, ?, ?)
                """,
                (
                    reminder["title"],
                    reminder["description"],
                    next_due.isoformat(timespec="seconds"),
                    completed_at.isoformat(timespec="seconds"),
                    repeat_rule,
                    reminder["repeat_day"],
                ),
            )
            if cursor.lastrowid is None:
                raise RuntimeError("Не удалось создать следующее напоминание.")
            return cursor.lastrowid

    def get_reminder_by_id(self, reminder_id: int) -> sqlite3.Row | None:
        with self._connect() as connection:
            return connection.execute(
                "SELECT * FROM reminders WHERE id = ?", (reminder_id,)
            ).fetchone()

    def get_reminders_count(self, status: str | None = None) -> int:
        with self._connect() as connection:
            if status is None:
                row = connection.execute(
                    "SELECT COUNT(*) AS count FROM reminders"
                ).fetchone()
            else:
                row = connection.execute(
                    "SELECT COUNT(*) AS count FROM reminders WHERE status = ?",
                    (status,),
                ).fetchone()
            return int(row["count"])

    def mark_notified(self, reminder_id: int) -> None:
        with self._connect() as connection:
            connection.execute(
                "UPDATE reminders SET notified = 1 WHERE id = ?", (reminder_id,)
            )
