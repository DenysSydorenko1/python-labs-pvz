"""Неблокуюче читання клавіш у консолі (Windows — msvcrt, Linux/macOS — termios).

KeyReader — контекстний менеджер: на виході повертає термінал у звичайний режим.
Клавіші нормалізуються: 'up', 'down', 'left', 'right' або маленька латинська літера
(українська/російська розкладка теж працює: ц→w, ф→a, і/ы→s, в→d …).
"""

from __future__ import annotations

import sys
from types import TracebackType

# Кирилиця на тих самих клавішах, що й латинські літери (укр. і рос. розкладки)
_UA = "йцукенгшщзхїфівапролджєячсмитьбю"
_EN = "qwertyuiop[]asdfghjkl;'zxcvbnm,."
LAYOUT: dict[str, str] = dict(zip(_UA, _EN)) | {"ы": "s", "э": "'", "ъ": "]", "ё": "`"}

ARROWS_WIN = {"H": "up", "P": "down", "K": "left", "M": "right"}
ARROWS_ANSI = {"A": "up", "B": "down", "D": "left", "C": "right"}


def normalize(ch: str) -> str:
    ch = ch.lower()
    return LAYOUT.get(ch, ch)


if sys.platform == "win32":
    import msvcrt

    class KeyReader:
        def __enter__(self) -> KeyReader:
            return self

        def __exit__(self, exc_type: type[BaseException] | None,
                     exc: BaseException | None, tb: TracebackType | None) -> None:
            while msvcrt.kbhit():  # викидаємо недочитані натискання
                msvcrt.getwch()

        def read_all(self) -> list[str]:
            keys: list[str] = []
            while msvcrt.kbhit():
                ch = msvcrt.getwch()
                if ch in ("\x00", "\xe0"):          # стрілки приходять двома символами
                    code = msvcrt.getwch()
                    if code in ARROWS_WIN:
                        keys.append(ARROWS_WIN[code])
                    continue
                if ch == "\x03":
                    raise KeyboardInterrupt
                keys.append(normalize(ch))
            return keys

else:
    import os
    import select
    import termios
    import tty

    class KeyReader:
        def __enter__(self) -> KeyReader:
            self._fd = sys.stdin.fileno()
            self._old = termios.tcgetattr(self._fd)
            tty.setcbreak(self._fd)
            return self

        def __exit__(self, exc_type: type[BaseException] | None,
                     exc: BaseException | None, tb: TracebackType | None) -> None:
            termios.tcsetattr(self._fd, termios.TCSADRAIN, self._old)

        def _ready(self) -> bool:
            return bool(select.select([self._fd], [], [], 0)[0])

        def read_all(self) -> list[str]:
            data = ""
            while self._ready():
                data += os.read(self._fd, 1024).decode("utf-8", errors="ignore")
            keys: list[str] = []
            i = 0
            while i < len(data):
                if data.startswith("\x1b[", i) and i + 2 < len(data):
                    code = data[i + 2]
                    if code in ARROWS_ANSI:
                        keys.append(ARROWS_ANSI[code])
                    i += 3
                    continue
                keys.append(normalize(data[i]))
                i += 1
            return keys
