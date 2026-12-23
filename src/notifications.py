import importlib.util
import logging
import tkinter as tk
from tkinter import ttk

from .database import ReminderDatabase

CHECK_INTERVAL_MS = 1000
POPUP_DURATION_MS = 30_000


class NotificationManager:
    def __init__(
        self,
        root: tk.Tk,
        database: ReminderDatabase,
        on_reminders_changed=None,
    ) -> None:
        self.root = root
        self.database = database
        self.on_reminders_changed = on_reminders_changed
        self._after_id: str | None = None
        self._running = False
        self._toast_notifier = None

        if importlib.util.find_spec("win10toast") is not None:
            try:
                from win10toast import ToastNotifier

                self._toast_notifier = ToastNotifier()
            except ImportError:
                logging.exception(
                    "Не удалось загрузить win10toast; используется popup."
                )

    @property
    def system_notifications_available(self) -> bool:
        return self._toast_notifier is not None

    def start(self) -> None:
        if not self._running:
            self._running = True
            self._check_reminders()

    def stop(self) -> None:
        self._running = False
        if self._after_id is not None:
            self.root.after_cancel(self._after_id)
            self._after_id = None

    def _check_reminders(self) -> None:
        if not self._running:
            return
        try:
            changed = bool(self.database.mark_overdue())
            for reminder in self.database.get_due_reminders():
                self._show_notification(reminder["title"], reminder["description"])
                self.database.complete_and_schedule_next(reminder["id"])
                changed = True
            if changed and self.on_reminders_changed is not None:
                self.on_reminders_changed()
        finally:
            if self._running:
                self._after_id = self.root.after(
                    CHECK_INTERVAL_MS, self._check_reminders
                )

    def _show_notification(self, title: str, message: str) -> None:
        if self._toast_notifier is not None:
            try:
                result = self._toast_notifier.show_toast(
                    title,
                    message or "Время выполнить напоминание.",
                    duration=8,
                    threaded=True,
                )
                if result is not False:
                    return
                logging.warning(
                    "Системное уведомление не запущено; показываю popup."
                )
            except (OSError, RuntimeError, TypeError, AttributeError):
                logging.exception(
                    "Ошибка системного уведомления; показываю popup."
                )
        self._show_popup(title, message)

    def _show_popup(self, title: str, message: str) -> None:
        popup = tk.Toplevel(self.root)
        popup.title("Напоминание")
        popup.attributes("-topmost", True)
        popup.resizable(False, False)
        width, height = 360, 170
        x = self.root.winfo_screenwidth() - width - 24
        y = self.root.winfo_screenheight() - height - 70
        popup.geometry(f"{width}x{height}+{x}+{y}")

        frame = ttk.Frame(popup, padding=14)
        frame.pack(fill="both", expand=True)
        ttk.Label(frame, text=title, font=("", 12, "bold")).pack(anchor="w")
        ttk.Label(
            frame,
            text=message or "Время выполнить напоминание.",
            wraplength=320,
            justify="left",
        ).pack(anchor="w", pady=10)
        ttk.Button(frame, text="Закрыть", command=popup.destroy).pack(anchor="e")
        popup.lift()
        popup.focus_force()
        popup.after(POPUP_DURATION_MS, popup.destroy)

    def show_manual_notification(self) -> None:
        self._show_notification("Тестовое напоминание", "Проверка уведомлений.")

    def test_notification(self) -> None:
        self.show_manual_notification()
