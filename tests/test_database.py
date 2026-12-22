import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path

from src.database import ReminderDatabase


class ReminderDatabaseTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.database = ReminderDatabase(Path(self.temp_dir.name) / "test.db")

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def test_create_fields_filter_and_count(self) -> None:
        due_at = datetime.now() + timedelta(hours=1)
        reminder_id = self.database.add_reminder("Заголовок", "Описание", due_at)

        reminder = self.database.get_reminder_by_id(reminder_id)
        self.assertIsNotNone(reminder)
        assert reminder is not None
        self.assertEqual(reminder["title"], "Заголовок")
        self.assertEqual(reminder["description"], "Описание")
        self.assertEqual(reminder["status"], "Ожидает")
        self.assertTrue(reminder["created_at"])
        self.assertEqual(self.database.get_reminders_count(), 1)
        self.assertEqual(self.database.get_reminders_count("Ожидает"), 1)
        self.assertEqual(len(self.database.get_all_reminders("Ожидает")), 1)

    def test_due_reminders_and_status_updates(self) -> None:
        due_at = datetime.now() - timedelta(seconds=5)
        pending_id = self.database.add_reminder("Сработает", "", due_at)
        done_id = self.database.add_reminder("Завершено", "", due_at)
        cancelled_id = self.database.add_reminder("Отменено", "", due_at)
        self.database.update_status(done_id, "Готово")
        self.database.update_status(cancelled_id, "Отменено")

        self.assertEqual(
            [row["id"] for row in self.database.get_due_reminders()], [pending_id]
        )
        with self.assertRaises(ValueError):
            self.database.update_status(pending_id, "Неизвестный статус")

    def test_overdue_threshold_is_more_than_one_minute(self) -> None:
        almost_one_minute_ago = datetime.now() - timedelta(seconds=50)
        overdue_time = datetime.now() - timedelta(minutes=2)
        recent_id = self.database.add_reminder("Еще ожидает", "", almost_one_minute_ago)
        overdue_id = self.database.add_reminder("Просрочено", "", overdue_time)

        self.database.mark_overdue()
        recent = self.database.get_reminder_by_id(recent_id)
        overdue = self.database.get_reminder_by_id(overdue_id)
        self.assertIsNotNone(recent)
        self.assertIsNotNone(overdue)
        assert recent is not None and overdue is not None
        self.assertEqual(recent["status"], "Ожидает")
        self.assertEqual(overdue["status"], "Просрочено")

    def test_sort_delete_and_notified_flag(self) -> None:
        later = datetime.now() + timedelta(hours=2)
        earlier = datetime.now() + timedelta(hours=1)
        self.database.add_reminder("Позже", "", later)
        earlier_id = self.database.add_reminder("Раньше", "", earlier)

        self.assertEqual(
            [row["title"] for row in self.database.sort_by_due_time()],
            ["Раньше", "Позже"],
        )
        self.database.mark_notified(earlier_id)
        self.assertEqual(self.database.get_due_reminders(), [])

        self.database.delete_reminder(earlier_id)
        self.assertEqual(self.database.get_reminders_count(), 1)


if __name__ == "__main__":
    unittest.main()
