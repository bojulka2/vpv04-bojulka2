import sys
from pathlib import Path

NOTES_FILE = Path(__file__).parent.parent / "notes.txt"


def add_note(text: str) -> None:
    with NOTES_FILE.open("a", encoding="utf-8") as f:
        f.write(text + "\n")
    print(f"Добавлено: {text}")


def list_notes() -> None:
    if not NOTES_FILE.exists():
        print("Заметок пока нет.")
        return
    lines = NOTES_FILE.read_text(encoding="utf-8").splitlines()
    if not lines:
        print("Заметок пока нет.")
        return
    for i, line in enumerate(lines, 1):
        print(f"{i}. {line}")


def main() -> None:
    if len(sys.argv) < 2:
        print("Использование:")
        print("  python notes.py add \"текст заметки\"")
        print("  python notes.py list")
        return

    command = sys.argv[1]
    if command == "add" and len(sys.argv) >= 3:
        add_note(" ".join(sys.argv[2:]))
    elif command == "list":
        list_notes()
    else:
        print("Неизвестная команда. Используй: add или list")


if __name__ == "__main__":
    main()
