"""Головний цикл: меню → гра в реальному часі → результат.

Ігровий цикл: зчитати клавіші → виконати дію → просунути час → намалювати → …
допоки зомбі не дійде до лівого краю (поразка) або не скінчаться хвилі (перемога).
"""

from __future__ import annotations

import sys
import time
from pathlib import Path
from typing import Callable

from .decorators import TIMINGS
from .engine import Game
from .entities import Plant
from .exceptions import GameError, LevelError
from .keyboard import KeyReader
from .level import load_index, load_level
from .render import ConsoleRenderer, enable_ansi
from .storage import load_game, load_records, record_from_game, save_game, save_record, top_records

ROOT = Path(__file__).resolve().parent.parent
LEVELS_INDEX = ROOT / "levels" / "index.txt"
DATA_DIR = ROOT / "data"
RECORDS_FILE = DATA_DIR / "records.txt"
SAVE_FILE = DATA_DIR / "save.dat"

FPS = 15
MESSAGE_SECONDS = 2.5
SHOW_DEBUG = False  # перемикається клавішею F (глобальна змінна)

# клавіша → напрямок (dx, dy)
KEY_TO_DIR: dict[str, tuple[int, int]] = {
    "w": (0, -1), "up": (0, -1),
    "s": (0, 1), "down": (0, 1),
    "a": (-1, 0), "left": (-1, 0),
    "d": (1, 0), "right": (1, 0),
}

Handler = Callable[[], str | None]


def toggle_debug() -> str:
    global SHOW_DEBUG
    SHOW_DEBUG = not SHOW_DEBUG
    return "Налагодження: " + ("увімк." if SHOW_DEBUG else "вимк.")


def run_game(game: Game, renderer: ConsoleRenderer) -> tuple[Game, bool]:
    """Грає одну партію. Повертає (гра, чи_вийшов_гравець_достроково)."""
    message = ""
    message_until = 0.0
    quit_requested = False

    # ---- фабрики обробників клавіш (лексичні замикання) -------------
    def make_move(dx: int, dy: int) -> Handler:
        def handler() -> None:
            game.move_cursor(dx, dy)
        return handler

    def make_plant(key: str) -> Handler:
        return lambda: f"Посаджено: {game.plant(key).title}"

    def do_save() -> str:
        save_game(game, SAVE_FILE)
        return "Гру збережено"

    def do_load() -> str:
        nonlocal game
        game = load_game(SAVE_FILE)
        return "Збереження завантажено"

    def do_quit() -> None:
        nonlocal quit_requested
        quit_requested = True

    handlers: dict[str, Handler] = {key: make_move(*d) for key, d in KEY_TO_DIR.items()}
    handlers |= {key: make_plant(key) for key in Plant.registry}
    handlers |= {
        "x": lambda: f"Викопано: {game.dig().title}",
        "p": lambda: "Пауза" if game.toggle_pause() else "Продовжуємо",
        "k": do_save,
        "l": do_load,
        "q": do_quit,
        "f": toggle_debug,
    }

    frame = 1 / FPS
    with KeyReader() as keys:
        last = time.perf_counter()
        while not game.is_over:
            for key in keys.read_all():
                handler = handlers.get(key)
                if handler is None:
                    continue
                try:
                    text = handler()
                except GameError as error:
                    text = str(error)
                if text:
                    message, message_until = text, time.perf_counter() + MESSAGE_SECONDS
            if quit_requested:
                break

            now = time.perf_counter()
            game.tick(min(now - last, 0.25))   # обмежуємо крок, щоб гра не «стрибала»
            last = now

            shown = message if now < message_until else ""
            if SHOW_DEBUG:
                shown += f"   [tick {TIMINGS.get('Game.tick', 0.0):.2f} мс, лог: {game.log[-1] if game.log else '-'}]"
            renderer.draw(game, shown)
            time.sleep(max(0.0, frame - (time.perf_counter() - now)))
        else:
            renderer.draw(game, "")  # останній кадр, коли гра завершилась сама
    renderer.close()
    return game, quit_requested


# ----------------------------------------------------------------------
#  Меню
# ----------------------------------------------------------------------
def choose_level(levels: list[Path]) -> Path | None:
    print("\nРівні:")
    for number, path in enumerate(levels, start=1):
        try:
            title = str(load_level(path))
        except LevelError as error:
            title = f"(битий файл: {error})"
        print(f"  {number}. {title}")
    print("  0. Вихід")
    while True:
        answer = input("Обери рівень: ").strip()
        if not answer.isdigit():
            print("Введи номер.")
            continue
        number = int(answer)
        if number == 0:
            return None
        if 1 <= number <= len(levels):
            return levels[number - 1]
        print(f"Немає рівня {number}.")


def play_level(path: Path, player: str) -> None:
    try:
        level = load_level(path)
    except LevelError as error:
        print(f"Не вдалося завантажити рівень: {error}")
        return

    renderer = ConsoleRenderer()
    game, quit_early = run_game(Game(level), renderer)

    if not quit_early:
        save_record(RECORDS_FILE, record_from_game(game, player))
    best = top_records(load_records(RECORDS_FILE), level=game.level.name)
    print(renderer.render_end(game, best))
    input("\nEnter — до меню...")


def run_console(args: list[str]) -> int:
    enable_ansi()
    print("=" * 50)
    print("  PvZ-lite: рослини проти зомбі в консолі")
    print("=" * 50)
    try:
        player = input("Імʼя гравця: ").strip() or "Гравець"
        if args:                                   # python main.py --console levels/level2.txt
            play_level(Path(args[0]), player)
            return 0
        levels = load_index(LEVELS_INDEX)
        while (path := choose_level(levels)) is not None:
            play_level(path, player)
    except LevelError as error:
        print(f"Помилка рівнів: {error}")
        return 1
    except (KeyboardInterrupt, EOFError):
        print("\nДо зустрічі!")
    finally:
        sys.stdout.write("\x1b[0m\x1b[?25h")
    return 0


def main(argv: list[str] | None = None) -> int:
    """python main.py — графічна версія; python main.py --console — консольна."""
    args = sys.argv[1:] if argv is None else argv
    if "--console" in args:
        return run_console([a for a in args if a != "--console"])
    try:
        from .gui import run_gui
    except ImportError:
        print("pygame не встановлено (pip install pygame) — запускаю консольну версію.")
        return run_console(args)
    try:
        return run_gui(LEVELS_INDEX, RECORDS_FILE, SAVE_FILE)
    except LevelError as error:
        print(f"Помилка рівнів: {error}")
        return 1
