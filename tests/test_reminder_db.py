import sqlite3
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import Mock, patch

from src.database import ReminderDatabase
from src.notifications import NotificationManager


class RepeatingReminderTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.database = ReminderDatabase(Path(self.temp_dir.name) / "test.db")

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def test_daily_repeat_completes_and_creates_next_occurrence(self) -> None:
        due_at = datetime(2026, 1, 10, 9, 30)
        reminder_id = self.database.add_reminder(
            "Ежедневное", "Описание", due_at, "Ежедневно"
        )

        next_id = self.database.complete_and_schedule_next(
            reminder_id, due_at + timedelta(seconds=10)
        )

        self.assertIsNotNone(next_id)
        completed = self.database.get_reminder_by_id(reminder_id)
        next_reminder = self.database.get_reminder_by_id(next_id)
        self.assertIsNotNone(completed)
        self.assertIsNotNone(next_reminder)
        assert completed is not None and next_reminder is not None
        self.assertEqual(completed["status"], "Готово")
        self.assertEqual(completed["notified"], 1)
        self.assertEqual(
            datetime.fromisoformat(next_reminder["due_at"]),
            due_at + timedelta(days=1),
        )
        self.assertEqual(next_reminder["status"], "Ожидает")
        self.assertEqual(next_reminder["repeat_rule"], "Ежедневно")

    def test_monthly_repeat_keeps_original_day_after_short_month(self) -> None:
        due_at = datetime(2026, 1, 31, 8, 0)
        reminder_id = self.database.add_reminder(
            "Ежемесячное", "", due_at, "Ежемесячно"
        )

        february_id = self.database.complete_and_schedule_next(
            reminder_id, due_at + timedelta(seconds=1)
        )
        self.assertIsNotNone(february_id)
        february = self.database.get_reminder_by_id(february_id)
        self.assertIsNotNone(february)
        assert february is not None
        self.assertEqual(
            datetime.fromisoformat(february["due_at"]), datetime(2026, 2, 28, 8, 0)
        )

        march_id = self.database.complete_and_schedule_next(
            february_id, datetime(2026, 2, 28, 8, 0, 1)
        )
        self.assertIsNotNone(march_id)
        march = self.database.get_reminder_by_id(march_id)
        self.assertIsNotNone(march)
        assert march is not None
        self.assertEqual(
            datetime.fromisoformat(march["due_at"]), datetime(2026, 3, 31, 8, 0)
        )

    def test_overdue_reminders_are_not_notified(self) -> None:
        now = datetime(2026, 1, 10, 10, 0)
        exactly_one_minute_ago = self.database.add_reminder(
            "Еще ожидает", "", now - timedelta(minutes=1)
        )
        overdue_id = self.database.add_reminder(
            "Просрочено", "", now - timedelta(seconds=61)
        )

        self.database.mark_overdue(now)

        recent = self.database.get_reminder_by_id(exactly_one_minute_ago)
        overdue = self.database.get_reminder_by_id(overdue_id)
        self.assertIsNotNone(recent)
        self.assertIsNotNone(overdue)
        assert recent is not None and overdue is not None
        self.assertEqual(recent["status"], "Ожидает")
        self.assertEqual(overdue["status"], "Просрочено")
        self.assertEqual(
            [row["id"] for row in self.database.get_due_reminders(now)],
            [exactly_one_minute_ago],
        )

    def test_notification_completes_reminder_and_schedules_repeat(self) -> None:
        now = datetime.now().replace(microsecond=0)
        due_at = now - timedelta(seconds=10)
        reminder_id = self.database.add_reminder(
            "Еженедельное", "Описание", due_at, "Еженедельно"
        )
        overdue_id = self.database.add_reminder(
            "Не показывать", "", now - timedelta(seconds=61)
        )
        root = Mock()
        root.after.return_value = "next-check"
        refresh = Mock()
        manager = NotificationManager(root, self.database, refresh)
        manager._running = True

        with patch.object(manager, "_show_notification") as show_notification:
            manager._check_reminders()

        show_notification.assert_called_once_with("Еженедельное", "Описание")
        completed = self.database.get_reminder_by_id(reminder_id)
        overdue = self.database.get_reminder_by_id(overdue_id)
        self.assertIsNotNone(completed)
        self.assertIsNotNone(overdue)
        assert completed is not None and overdue is not None
        self.assertEqual(completed["status"], "Готово")
        self.assertEqual(overdue["status"], "Просрочено")
        self.assertEqual(self.database.get_reminders_count("Ожидает"), 1)
        self.assertEqual(self.database.get_reminders_count("Готово"), 1)
        self.assertEqual(self.database.get_reminders_count("Просрочено"), 1)
        refresh.assert_called_once_with()
        root.after.assert_called_once()

    def test_existing_database_is_migrated(self) -> None:
        legacy_path = Path(self.temp_dir.name) / "legacy.db"
        connection = sqlite3.connect(legacy_path)
        with connection:
            connection.execute(
                """
                CREATE TABLE reminders (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    title TEXT NOT NULL,
                    description TEXT NOT NULL DEFAULT '',
                    due_at TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT 'Ожидает',
                    created_at TEXT NOT NULL,
                    notified INTEGER NOT NULL DEFAULT 0
                )
                """
            )
        connection.close()

        migrated = ReminderDatabase(legacy_path)
        reminder_id = migrated.add_reminder(
            "После миграции",
            "",
            datetime(2026, 1, 10, 10, 0),
            "Еженедельно",
        )
        reminder = migrated.get_reminder_by_id(reminder_id)

        self.assertIsNotNone(reminder)
        assert reminder is not None
        self.assertEqual(reminder["repeat_rule"], "Еженедельно")
        self.assertIsNone(reminder["repeat_day"])


if __name__ == "__main__":
    unittest.main()
