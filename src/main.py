import tkinter as tk

from .gui import ReminderApp


def main() -> None:
    app = ReminderApp(tk.Tk())
    app.run()


if __name__ == "__main__":
    main()
