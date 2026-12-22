import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path

from src.reminder_db import ReminderDatabase


class ReminderDatabaseTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.database = ReminderDatabase(Path(self.temp_dir.name) / "test.db")

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def test_create_filter_and_update_reminders(self) -> None:
        due_at = (datetime.now() + timedelta(hours=1)).isoformat(timespec="seconds")
        reminder_id = self.database.add("Заголовок", "Описание", due_at)

        reminder = self.database.list("Ожидает")[0]
        self.assertEqual(reminder["id"], reminder_id)
        self.assertEqual(reminder["description"], "Описание")

        self.database.set_status(reminder_id, "Готово")
        self.assertEqual(self.database.list("Готово")[0]["title"], "Заголовок")
        self.assertEqual(self.database.list("Ожидает"), [])

    def test_due_reminder_becomes_overdue_and_notified_once(self) -> None:
        due_at = (datetime.now() - timedelta(minutes=1)).isoformat(timespec="seconds")
        reminder_id = self.database.add("Срок прошел", "", due_at)
        now = datetime.now().isoformat(timespec="seconds")

        self.database.mark_overdue(now)
        self.assertEqual(self.database.list("Просрочено")[0]["id"], reminder_id)
        self.assertEqual(len(self.database.due_not_notified(now)), 1)

        self.database.mark_notified(reminder_id)
        self.assertEqual(self.database.due_not_notified(now), [])


if __name__ == "__main__":
    unittest.main()
