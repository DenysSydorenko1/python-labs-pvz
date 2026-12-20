"""Консольний вивід. Рушій нічого не знає про цей модуль — його можна замінити на графіку."""

from __future__ import annotations

import os
import sys
from collections import defaultdict

from .board import Pos
from .engine import Game
from .entities import Plant
from .storage import Record

RESET = "\x1b[0m"
COLORS: dict[str, str] = {
    "P": "\x1b[92m", "R": "\x1b[92;1m", "S": "\x1b[93m", "W": "\x1b[33m",
    "Z": "\x1b[91m", "C": "\x1b[91;1m", "B": "\x1b[95m", "F": "\x1b[31m",
    "*": "\x1b[93;1m", "o": "\x1b[32m", ".": "\x1b[90m", "#": "\x1b[37m", "+": "\x1b[37m",
}
CURSOR_COLOR = "\x1b[96;1m"

LEGEND = ("P горохострел  R двострел  S соняшник  W горіх   "
          "Z C B F зомбі   * сонце   o горошина   # + не можна садити")
HELP = ("WASD/стрілки — курсор   1-4 — садити   X — лопата   "
        "P — пауза   K — зберегти   L — завантажити   Q — вихід")


def enable_ansi() -> None:
    """Вмикає кольори та керування курсором у консолі Windows."""
    if sys.platform == "win32":
        os.system("")
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")


def paint(text: str, symbol: str, colors: bool = True) -> str:
    color = COLORS.get(symbol)
    return f"{color}{text}{RESET}" if colors and color else text


class ConsoleRenderer:
    def __init__(self, *, colors: bool = True) -> None:
        self.colors = colors
        self._first = True

    # ---- поле --------------------------------------------------------
    def _symbols_by_cell(self, game: Game) -> dict[Pos, list[str]]:
        cells: dict[Pos, list[str]] = defaultdict(list)
        for pos, plant in game.plants.items():
            cells[pos].append(plant.symbol)
        for group in (sorted(game.zombies), game.suns, game.peas):
            for entity in group:
                if entity.pos in game.board:
                    cells[entity.pos].append(entity.symbol)
        return cells

    def _cell(self, game: Game, pos: Pos, symbols: list[str]) -> str:
        tile = game.board.tile(pos)
        first, second = (symbols + [" "])[:2] if symbols else (tile.symbol, " ")
        body = paint(first, first, self.colors) + paint(second, second, self.colors)
        if pos == game.cursor:
            if not self.colors:
                return f"[{body}]"
            return f"{CURSOR_COLOR}[{RESET}{body}{CURSOR_COLOR}]{RESET}"
        return f" {body} "

    def render_field(self, game: Game) -> list[str]:
        cells = self._symbols_by_cell(game)
        lines = ["     " + "".join(f" {x + 1:<2} " for x in range(game.cols))]
        for y in range(game.rows):
            row = "".join(self._cell(game, (x, y), cells.get((x, y), [])) for x in range(game.cols))
            incoming = "<" if any(z.y == y for z in game.zombies) else " "
            lines.append(f"  {y + 1} |{row}| {incoming}")
        lines.insert(1, "    +" + "-" * (4 * game.cols) + "+")
        lines.append("    +" + "-" * (4 * game.cols) + "+")
        return lines

    # ---- панелі ------------------------------------------------------
    def render_plants(self, game: Game) -> str:
        parts = []
        for key in game.level.plants:
            cls = Plant.registry[key]
            left = game.recharge_left(key)
            if left > 0:
                status = f"{left:4.1f}с"
            elif game.sun < cls.cost:
                status = "мало☼"
            else:
                status = "готово"
            parts.append(f"[{key}] {cls.title} {cls.cost}☼ ({status})")
        return "   ".join(parts)

    def render_cursor_info(self, game: Game) -> str:
        names = []
        for entity in game.entities_at(game.cursor):
            if entity.max_hp > 1:
                names.append(f"{entity.title} {entity.hp:.0f}/{entity.max_hp:.0f}")
        tile = game.board.tile(game.cursor)
        x, y = game.cursor
        what = ", ".join(names) if names else tile.name
        return f"Курсор: ряд {y + 1}, стовпчик {x + 1} — {what}"

    def render(self, game: Game, message: str = "") -> str:
        minutes, seconds = divmod(int(game.time), 60)
        bar_len = 20
        done = int(game.progress * bar_len)
        header = (f" PvZ-lite — {game.level.name}     ☼ Сонце: {game.sun:<5} "
                  f"Час: {minutes:02d}:{seconds:02d}   Вбито: {game.killed}   Очки: {game.score}")
        waves = f" Хвилі: [{'#' * done}{'-' * (bar_len - done)}]  лишилось зомбі: {game.zombies_left}"
        if game.paused:
            waves += "     *** ПАУЗА ***"
        lines = [header, waves, "", *self.render_field(game), "",
                 " " + self.render_plants(game),
                 " " + self.render_cursor_info(game),
                 " " + (message or ""),
                 "", " " + HELP, " " + LEGEND]
        return "\n".join(lines)

    def draw(self, game: Game, message: str = "") -> None:
        """Перемальовує кадр поверх попереднього (без миготіння)."""
        prefix = "\x1b[?25l\x1b[2J\x1b[H" if self._first else "\x1b[H"
        self._first = False
        frame = "\n".join(line + "\x1b[K" for line in self.render(game, message).split("\n"))
        sys.stdout.write(prefix + frame + "\x1b[J")
        sys.stdout.flush()

    def close(self) -> None:
        sys.stdout.write("\x1b[?25h\n")
        sys.stdout.flush()
        self._first = True

    # ---- кінець гри --------------------------------------------------
    def render_end(self, game: Game, records: list[Record]) -> str:
        if game.won:
            title = "ПЕРЕМОГА! Усі хвилі відбито."
        elif game.lost:
            title = "ПОРАЗКА... Зомбі дійшов до будинку."
        else:
            title = "Гру перервано."
        lines = ["", "=" * 50, f" {title}",
                 f" Час: {game.time:.1f} с   Вбито зомбі: {game.killed}   Очки: {game.score}",
                 "=" * 50, "", " Рекорди рівня:"]
        if not records:
            lines.append("   поки порожньо")
        for place, rec in enumerate(records, start=1):
            mark = "перемога" if rec.won else "поразка"
            lines.append(f"   {place}. {rec.player:<12} {rec.score:>5} очок  {rec.seconds:6.1f} с  ({mark})")
        return "\n".join(lines)
