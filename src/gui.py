import tkinter as tk
from datetime import datetime, timedelta
from tkinter import messagebox, ttk
from typing import Literal

from .database import NO_REPEAT, RECURRENCES, ReminderDatabase, STATUSES
from .notifications import NotificationManager

DATE_FORMAT = "%d.%m.%Y %H:%M"
DISPLAY_DESCRIPTION_LENGTH = 55


class ReminderApp:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.database = ReminderDatabase()
        self.filter_status = tk.StringVar(value="Все")
        self.root.title("Напоминания")
        self.root.geometry("1050x650")
        self.root.minsize(850, 500)
        self._setup_style()
        self.setup_ui()
        self.notifications = NotificationManager(
            self.root, self.database, self.refresh_reminders
        )
        self.refresh_reminders()
        self.notifications.start()
        self.root.protocol("WM_DELETE_WINDOW", self.on_closing)

    def _setup_style(self) -> None:
        style = ttk.Style(self.root)
        style.configure("Treeview", rowheight=30, font=("Segoe UI", 10))
        style.configure(
            "Treeview.Heading", font=("Segoe UI", 10, "bold"), padding=(6, 8)
        )
        style.configure("Toolbar.TButton", padding=(8, 6))

    def setup_ui(self) -> None:
        toolbar = ttk.Frame(self.root, padding=(12, 12, 12, 7))
        toolbar.pack(fill="x")

        actions = (
            ("Добавить", self.add_reminder),
            ("Готово", self.mark_as_done),
            ("Отменить", self.mark_as_cancelled),
            ("Удалить", self.delete_reminder),
            ("Тест уведомления", self.test_notification),
        )
        for label, command in actions:
            ttk.Button(
                toolbar, text=label, command=command, style="Toolbar.TButton"
            ).pack(side="left", padx=(0, 7))

        filter_bar = ttk.Frame(self.root, padding=(12, 5, 12, 10))
        filter_bar.pack(fill="x")
        ttk.Label(filter_bar, text="Фильтр по статусу:").pack(side="left", padx=(0, 7))
        status_filter = ttk.Combobox(
            filter_bar,
            textvariable=self.filter_status,
            values=("Все", *STATUSES),
            state="readonly",
            width=16,
        )
        status_filter.pack(side="left")
        status_filter.bind(
            "<<ComboboxSelected>>", lambda _event: self.refresh_reminders()
        )
        ttk.Button(
            filter_bar, text="Обновить", command=self.refresh_reminders
        ).pack(side="left", padx=(8, 0))

        self.summary_label = ttk.Label(
            filter_bar, text="", font=("Segoe UI", 10, "bold"), anchor="e"
        )
        self.summary_label.pack(side="right", fill="x", expand=True, padx=(12, 0))

        list_frame = ttk.LabelFrame(
            self.root, text="Список напоминаний", padding=(8, 8, 8, 6)
        )
        list_frame.pack(fill="both", expand=True, padx=12, pady=(0, 8))

        columns = (
            "id",
            "title",
            "description",
            "due_at",
            "repeat_rule",
            "status",
            "created_at",
        )
        self.reminder_list = ttk.Treeview(
            list_frame, columns=columns, show="headings", selectmode="browse"
        )
        headings: dict[str, tuple[str, int, Literal["w", "center"]]] = {
            "id": ("ID", 55, "center"),
            "title": ("Заголовок", 190, "w"),
            "description": ("Описание", 300, "w"),
            "due_at": ("Дата/Время", 155, "center"),
            "repeat_rule": ("Повтор", 115, "center"),
            "status": ("Статус", 125, "center"),
            "created_at": ("Создано", 155, "center"),
        }
        for column, (heading, width, anchor) in headings.items():
            self.reminder_list.heading(column, text=heading)
            self.reminder_list.column(column, width=width, minwidth=45, anchor=anchor)

        scrollbar = ttk.Scrollbar(
            list_frame, orient="vertical", command=self.reminder_list.yview
        )
        self.reminder_list.configure(yscrollcommand=scrollbar.set)
        self.reminder_list.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")
        self.reminder_list.tag_configure("Готово", background="#c6efce")
        self.reminder_list.tag_configure("Просрочено", background="#f4c7c3")
        self.reminder_list.tag_configure("Отменено", background="#e5e5e5")
        self.reminder_list.bind("<Double-1>", self.on_double_click)

        self.status_bar = ttk.Label(
            self.root, relief="sunken", anchor="w", padding=(8, 5)
        )
        self.status_bar.pack(fill="x", side="bottom", padx=12, pady=(0, 10))

    def update_status_bar(self) -> None:
        total = self.database.get_reminders_count()
        pending = self.database.get_reminders_count("Ожидает")
        done = self.database.get_reminders_count("Готово")
        overdue = self.database.get_reminders_count("Просрочено")
        cancelled = self.database.get_reminders_count("Отменено")
        self.summary_label.configure(
            text=(
                f"Всего: {total} | Ожидает: {pending} | Готово: {done} | "
                f"Просрочено: {overdue} | Отменено: {cancelled}"
            )
        )
        self.status_bar.configure(text=f"Всего напоминаний: {total}")

    def test_notification(self) -> None:
        self.notifications.test_notification()

    def set_quick_time(self, entry: ttk.Entry, minutes: int) -> None:
        due_at = datetime.now() + timedelta(minutes=minutes)
        entry.delete(0, "end")
        entry.insert(0, due_at.strftime(DATE_FORMAT))

    def add_reminder(self) -> None:
        dialog = tk.Toplevel(self.root)
        dialog.title("Новое напоминание")
        dialog.transient(self.root)
        dialog.grab_set()
        dialog.resizable(False, False)

        frame = ttk.Frame(dialog, padding=12)
        frame.pack(fill="both", expand=True)
        ttk.Label(frame, text="Заголовок:").grid(row=0, column=0, sticky="w")
        title_entry = ttk.Entry(frame, width=48)
        title_entry.grid(row=0, column=1, sticky="ew", pady=4)
        ttk.Label(frame, text="Описание:").grid(row=1, column=0, sticky="nw")
        description_entry = tk.Text(frame, width=38, height=5, wrap="word")
        description_entry.grid(row=1, column=1, sticky="ew", pady=4)
        ttk.Label(
            frame, text="Дата и время (ДД.ММ.ГГГГ ЧЧ:ММ):"
        ).grid(row=2, column=0, sticky="w")
        due_entry = ttk.Entry(frame, width=22)
        due_entry.insert(
            0, (datetime.now() + timedelta(minutes=10)).strftime(DATE_FORMAT)
        )
        due_entry.grid(row=2, column=1, sticky="w", pady=4)

        ttk.Label(frame, text="Повтор:").grid(row=3, column=0, sticky="w")
        repeat_entry = ttk.Combobox(
            frame,
            values=RECURRENCES,
            state="readonly",
            width=20,
        )
        repeat_entry.set(NO_REPEAT)
        repeat_entry.grid(row=3, column=1, sticky="w", pady=4)

        quick_times = ttk.Frame(frame)
        quick_times.grid(row=4, column=1, sticky="w")
        for minutes in (1, 5, 15):
            ttk.Button(
                quick_times,
                text=f"+{minutes} мин",
                command=lambda value=minutes: self.set_quick_time(due_entry, value),
            ).pack(side="left", padx=(0, 6))

        def save() -> None:
            title = title_entry.get().strip()
            if not title:
                messagebox.showerror("Ошибка", "Введите заголовок.", parent=dialog)
                return
            try:
                due_at = datetime.strptime(due_entry.get().strip(), DATE_FORMAT)
            except ValueError:
                messagebox.showerror(
                    "Ошибка",
                    "Введите дату и время в формате ДД.ММ.ГГГГ ЧЧ:ММ.",
                    parent=dialog,
                )
                return
            self.database.add_reminder(
                title,
                description_entry.get("1.0", "end").strip(),
                due_at,
                repeat_entry.get(),
            )
            dialog.destroy()
            self.refresh_reminders()

        buttons = ttk.Frame(frame)
        buttons.grid(row=5, column=1, sticky="e", pady=(8, 0))
        ttk.Button(buttons, text="Сохранить", command=save).pack(side="left", padx=4)
        ttk.Button(buttons, text="Отмена", command=dialog.destroy).pack(side="left")
        title_entry.focus_set()

    def refresh_reminders(self) -> None:
        status = self.filter_status.get()
        reminders = self.database.get_all_reminders(
            None if status == "Все" else status
        )
        self.reminder_list.delete(*self.reminder_list.get_children())
        for reminder in self.database.sort_by_due_time(reminders):
            due_at = datetime.fromisoformat(reminder["due_at"]).strftime(DATE_FORMAT)
            created_at = datetime.fromisoformat(reminder["created_at"]).strftime(
                DATE_FORMAT
            )
            description = reminder["description"].replace("\n", " ").strip()
            if len(description) > DISPLAY_DESCRIPTION_LENGTH:
                description = description[: DISPLAY_DESCRIPTION_LENGTH - 1] + "…"
            self.reminder_list.insert(
                "",
                "end",
                iid=str(reminder["id"]),
                values=(
                    reminder["id"],
                    reminder["title"],
                    description,
                    due_at,
                    reminder["repeat_rule"],
                    reminder["status"],
                    created_at,
                ),
                tags=(
                    (reminder["status"],)
                    if reminder["status"] != "Ожидает"
                    else ()
                ),
            )
        self.update_status_bar()

    def _selected_reminder_id(self) -> int | None:
        selection = self.reminder_list.selection()
        return int(selection[0]) if selection else None

    def mark_as_done(self) -> None:
        reminder_id = self._selected_reminder_id()
        if reminder_id is None:
            messagebox.showinfo("Напоминания", "Сначала выберите напоминание.")
            return
        reminder = self.database.get_reminder_by_id(reminder_id)
        if reminder is None:
            return
        if reminder["status"] in ("Ожидает", "Просрочено"):
            self.database.complete_and_schedule_next(reminder_id)
        else:
            self.database.update_status(reminder_id, "Готово")
        self.refresh_reminders()

    def mark_as_cancelled(self) -> None:
        self._update_selected_status("Отменено")

    def _update_selected_status(self, status: str) -> None:
        reminder_id = self._selected_reminder_id()
        if reminder_id is None:
            messagebox.showinfo("Напоминания", "Сначала выберите напоминание.")
            return
        self.database.update_status(reminder_id, status)
        self.refresh_reminders()

    def delete_reminder(self) -> None:
        reminder_id = self._selected_reminder_id()
        if reminder_id is None:
            messagebox.showinfo("Напоминания", "Сначала выберите напоминание.")
            return
        if messagebox.askyesno("Удалить", "Удалить выбранное напоминание?"):
            self.database.delete_reminder(reminder_id)
            self.refresh_reminders()

    def on_double_click(self, event: tk.Event) -> None:
        item_id = self.reminder_list.identify_row(event.y)
        if not item_id:
            return
        self.reminder_list.selection_set(item_id)
        reminder_id = int(item_id)
        reminder = self.database.get_reminder_by_id(reminder_id)
        if reminder is None:
            return
        due_at = datetime.fromisoformat(reminder["due_at"]).strftime(DATE_FORMAT)
        created_at = datetime.fromisoformat(reminder["created_at"]).strftime(
            DATE_FORMAT
        )
        messagebox.showinfo(
            reminder["title"],
            f"{reminder['description'] or 'Без описания'}\n\n"
            f"Дата/время: {due_at}\nСоздано: {created_at}\n"
            f"Повтор: {reminder['repeat_rule']}\n"
            f"Статус: {reminder['status']}",
            parent=self.root,
        )

    def on_closing(self) -> None:
        if messagebox.askyesno("Выход", "Вы уверены, что хотите выйти?"):
            self.notifications.stop()
            self.root.destroy()

    def run(self) -> None:
        self.root.mainloop()
