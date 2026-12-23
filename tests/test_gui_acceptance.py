import unittest
from datetime import datetime
from types import SimpleNamespace
from unittest.mock import Mock, patch

from src.gui import ReminderApp


class QuickTimeEntry:
    def __init__(self) -> None:
        self.value = ""

    def delete(self, _start: int, _end: str) -> None:
        self.value = ""

    def insert(self, _index: int, value: str) -> None:
        self.value = value


class ReminderGuiAcceptanceTests(unittest.TestCase):
    def test_plus_one_minute_sets_requested_due_time(self) -> None:
        fixed_now = datetime(2026, 12, 23, 3, 0)
        entry = QuickTimeEntry()
        app = object.__new__(ReminderApp)

        with patch("src.gui.datetime") as clock:
            clock.now.return_value = fixed_now
            app.set_quick_time(entry, 1)

        self.assertEqual(entry.value, "23.12.2026 03:01")

    def test_status_filter_refreshes_rows_with_status_color_tag(self) -> None:
        app = object.__new__(ReminderApp)
        app.database = Mock()
        app.database.get_all_reminders.return_value = [
            {
                "id": 5,
                "title": "Просрочено",
                "description": "",
                "due_at": "2026-12-23T02:00:00",
                "created_at": "2026-12-23T01:00:00",
                "status": "Просрочено",
                "repeat_rule": "Нет",
            }
        ]
        app.database.sort_by_due_time.side_effect = lambda reminders: reminders
        app.database.get_reminders_count.side_effect = [1, 0, 0, 1, 0]
        app.filter_status = Mock()
        app.filter_status.get.return_value = "Просрочено"
        app.reminder_list = Mock()
        app.reminder_list.get_children.return_value = []
        app.summary_label = Mock()
        app.status_bar = Mock()

        app.refresh_reminders()

        app.database.get_all_reminders.assert_called_once_with("Просрочено")
        app.reminder_list.insert.assert_called_once()
        self.assertEqual(
            app.reminder_list.insert.call_args.kwargs["tags"], ("Просрочено",)
        )

    def test_double_click_opens_selected_reminder_details(self) -> None:
        app = object.__new__(ReminderApp)
        app.root = Mock()
        app.database = Mock()
        app.database.get_reminder_by_id.return_value = {
            "id": 7,
            "title": "Задача",
            "description": "Описание",
            "due_at": "2026-12-23T03:00:00",
            "created_at": "2026-12-23T02:00:00",
            "status": "Готово",
            "repeat_rule": "Ежедневно",
        }
        app.reminder_list = Mock()
        app.reminder_list.identify_row.return_value = "7"

        with patch("src.gui.messagebox.showinfo") as showinfo:
            app.on_double_click(SimpleNamespace(y=12))

        app.reminder_list.selection_set.assert_called_once_with("7")
        app.database.get_reminder_by_id.assert_called_once_with(7)
        self.assertIn("Повтор: Ежедневно", showinfo.call_args.args[1])

    def test_close_confirmation_only_exits_after_confirmation(self) -> None:
        app = object.__new__(ReminderApp)
        app.notifications = Mock()
        app.root = Mock()

        with patch("src.gui.messagebox.askyesno", return_value=False):
            app.on_closing()
        app.notifications.stop.assert_not_called()
        app.root.destroy.assert_not_called()

        with patch("src.gui.messagebox.askyesno", return_value=True):
            app.on_closing()
        app.notifications.stop.assert_called_once_with()
        app.root.destroy.assert_called_once_with()


if __name__ == "__main__":
    unittest.main()
