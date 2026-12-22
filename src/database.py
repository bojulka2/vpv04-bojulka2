import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime, timedelta
from pathlib import Path

STATUSES = ("Ожидает", "Готово", "Просрочено", "Отменено")
DEFAULT_DB_PATH = Path(__file__).resolve().parent.parent / "reminders.db"


class ReminderDatabase:
    def __init__(self, db_path: str | Path = DEFAULT_DB_PATH) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.initdatabase()

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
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
                        CHECK (notified IN (0, 1))
                )
                """
            )

    def add_reminder(
        self, title: str, description: str, due_at: str | datetime
    ) -> int:
        due_value = (
            due_at.isoformat(timespec="seconds")
            if isinstance(due_at, datetime)
            else due_at
        )
        created_at = datetime.now().isoformat(timespec="seconds")
        with self._connect() as connection:
            cursor = connection.execute(
                """
                INSERT INTO reminders (title, description, due_at, created_at)
                VALUES (?, ?, ?, ?)
                """,
                (title, description, due_value, created_at),
            )
            return int(cursor.lastrowid)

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
                WHERE status IN ('Ожидает', 'Просрочено')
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
        cutoff = ((now or datetime.now()) - timedelta(minutes=1)).isoformat(
            timespec="seconds"
        )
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
