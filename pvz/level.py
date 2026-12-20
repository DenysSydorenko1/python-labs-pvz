"""Завантаження рівнів з текстових файлів.

Формат файлу рівня (рядки з // — коментарі):

    name = Галявина
    sun = 150            // стартове сонце
    sky_sun = 8          // раз на скільки секунд падає сонце з неба
    plants = 1 2 3       // які рослини доступні

    [grid]
    .........
    ....#....
    .........

    [waves]
    // час_у_секундах: зомбі ...
    //   Z      — один зомбі у випадковому ряду
    //   C*2    — двоє зомбі з конусом
    //   B@3    — зомбі з відром у ряду 3 (ряди рахуються з 1)
    20: Z
    45: Z*2 C@1
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable, Iterator, NamedTuple

from .board import Board
from .entities import Plant, Zombie
from .exceptions import LevelError

GROUP_SPACING = 1.5  # секунд між зомбі однієї хвилі


class WaveEntry(NamedTuple):
    time: float
    kind: str
    row: int | None  # None — випадковий ряд (рахуємо з 0)


@dataclass
class Level:
    name: str
    grid: list[str]
    waves: list[WaveEntry]
    start_sun: int = 150
    sky_sun_interval: float = 8.0
    plants: tuple[str, ...] = ("1", "2", "3")
    source: str = "<рядок>"
    board: Board = field(init=False, repr=False)

    def __post_init__(self) -> None:
        self.board = Board.from_strings(self.grid)
        self.waves = sorted(self.waves)

    @property
    def rows(self) -> int:
        return self.board.height

    @property
    def cols(self) -> int:
        return self.board.width

    @property
    def duration(self) -> float:
        return self.waves[-1].time if self.waves else 0.0

    def __str__(self) -> str:
        return f"{self.name} ({self.cols}x{self.rows}, зомбі: {len(self.waves)})"


# ----------------------------------------------------------------------
#  Розбір хвиль
# ----------------------------------------------------------------------
def expand_token(token: str, rows: int) -> Iterator[tuple[str, int | None]]:
    """'C*2@3' → ('C', 2), ('C', 2). Генератор."""
    body, _, row_part = token.partition("@")
    kind, _, count_part = body.partition("*")
    kind = kind.strip().upper()
    if kind not in Zombie.registry:
        raise ValueError(f"невідомий зомбі {kind!r} (є: {' '.join(Zombie.kinds())})")
    count = int(count_part) if count_part else 1
    if not 1 <= count <= 50:
        raise ValueError(f"кількість зомбі має бути 1..50, а не {count}")
    row: int | None = None
    if row_part:
        row = int(row_part) - 1
        if not 0 <= row < rows:
            raise ValueError(f"ряд {row + 1} поза полем (1..{rows})")
    for _ in range(count):
        yield kind, row


def parse_waves(lines: Iterable[tuple[int, str]], rows: int, source: str) -> Iterator[WaveEntry]:
    """Генератор записів хвиль з рядків виду '20: Z C*2'."""
    for number, line in lines:
        time_part, sep, rest = line.partition(":")
        if not sep:
            raise LevelError("Очікується 'час: зомбі'", source=source, line=number)
        try:
            start = float(time_part)
            if start < 0:
                raise ValueError("час не може бути відʼємним")
            group = [pair for token in rest.split() for pair in expand_token(token, rows)]
        except ValueError as error:
            raise LevelError(f"Погана хвиля: {error}", source=source, line=number) from error
        if not group:
            raise LevelError("Хвиля без зомбі", source=source, line=number)
        for i, (kind, row) in enumerate(group):
            yield WaveEntry(start + i * GROUP_SPACING, kind, row)


# ----------------------------------------------------------------------
#  Розбір усього рівня
# ----------------------------------------------------------------------
def parse_level(text: str, source: str = "<рядок>") -> Level:
    meta: dict[str, str] = {}
    grid: list[str] = []
    wave_lines: list[tuple[int, str]] = []
    section = "meta"

    for number, raw in enumerate(text.splitlines(), start=1):
        line = raw.split("//", 1)[0].strip()
        if not line:
            continue
        if line.startswith("[") and line.endswith("]"):
            section = line[1:-1].strip().lower()
            if section not in ("grid", "waves"):
                raise LevelError(f"Невідома секція [{section}]", source=source, line=number)
            continue
        if section == "meta":
            key, sep, value = line.partition("=")
            if not sep:
                raise LevelError("Очікується 'ключ = значення'", source=source, line=number)
            meta[key.strip().lower()] = value.strip()
        elif section == "grid":
            grid.append(line)
        else:
            wave_lines.append((number, line))

    if not grid:
        raise LevelError("Немає секції [grid]", source=source)
    if not wave_lines:
        raise LevelError("Немає жодної хвилі в [waves]", source=source)

    try:
        start_sun = int(meta.get("sun", "150"))
        sky = float(meta.get("sky_sun", "8"))
    except ValueError as error:
        raise LevelError(f"Число в заголовку рівня записано неправильно: {error}", source=source) from error

    plants = tuple(meta.get("plants", "1 2 3").replace(",", " ").split())
    unknown = [p for p in plants if p not in Plant.registry]
    if unknown:
        raise LevelError(f"Невідомі рослини: {', '.join(unknown)}", source=source)

    widths = {len(row) for row in grid}
    if len(widths) != 1:
        raise LevelError("Ряди [grid] мають різну довжину", source=source)

    waves = list(parse_waves(wave_lines, rows=len(grid), source=source))
    try:
        return Level(
            name=meta.get("name", Path(source).stem),
            grid=grid,
            waves=waves,
            start_sun=start_sun,
            sky_sun_interval=sky,
            plants=plants,
            source=source,
        )
    except LevelError as error:
        raise LevelError(str(error), source=source) from error


def load_level(path: str | Path) -> Level:
    path = Path(path)
    try:
        with open(path, encoding="utf-8") as file:
            text = file.read()
    except FileNotFoundError as error:
        raise LevelError("Файл рівня не знайдено", source=str(path)) from error
    except (OSError, UnicodeDecodeError) as error:
        raise LevelError(f"Не вдалося прочитати файл: {error}", source=str(path)) from error
    return parse_level(text, source=path.name)


def load_index(path: str | Path) -> list[Path]:
    """Файл-індекс: по одному імені файлу рівня в рядку."""
    path = Path(path)
    try:
        with open(path, encoding="utf-8") as file:
            names = [line.strip() for line in file if line.strip() and not line.startswith("//")]
    except FileNotFoundError as error:
        raise LevelError("Файл-індекс рівнів не знайдено", source=str(path)) from error
    if not names:
        raise LevelError("Файл-індекс порожній", source=str(path))
    return [path.parent / name for name in names]
