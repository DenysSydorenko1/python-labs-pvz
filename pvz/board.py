"""Поле гри — матриця клітинок з протоколом послідовності."""

from __future__ import annotations

from typing import Iterator, overload

from .exceptions import LevelError
from .tiles import Tile

Pos = tuple[int, int]  # (x, y) = (стовпчик, ряд)


class Board:
    """Поле: список списків Tile. Доступ — board[y][x] або board.tile((x, y))."""

    def __init__(self, tiles: list[list[Tile]]) -> None:
        if not tiles or not tiles[0]:
            raise LevelError("Поле порожнє")
        width = len(tiles[0])
        if any(len(row) != width for row in tiles):
            raise LevelError("Усі ряди поля мають бути однакової довжини")
        self._tiles = tiles

    @classmethod
    def from_strings(cls, lines: list[str]) -> Board:
        """Будує поле зі списку рядків, наприклад ['.....', '..#..']."""
        return cls([[Tile.from_symbol(ch) for ch in line] for line in lines])

    # ---- розміри -----------------------------------------------------
    @property
    def width(self) -> int:
        return len(self._tiles[0])

    @property
    def height(self) -> int:
        return len(self._tiles)

    # ---- протокол послідовності --------------------------------------
    def __len__(self) -> int:
        return self.height

    @overload
    def __getitem__(self, index: int) -> list[Tile]: ...
    @overload
    def __getitem__(self, index: slice) -> list[list[Tile]]: ...

    def __getitem__(self, index: int | slice) -> list[Tile] | list[list[Tile]]:
        return self._tiles[index]

    def __iter__(self) -> Iterator[list[Tile]]:
        return iter(self._tiles)

    def __contains__(self, pos: object) -> bool:
        """`(x, y) in board` — чи лежить точка в межах поля."""
        if not (isinstance(pos, tuple) and len(pos) == 2):
            return False
        x, y = pos
        return isinstance(x, int) and isinstance(y, int) and 0 <= x < self.width and 0 <= y < self.height

    # ---- інше --------------------------------------------------------
    def tile(self, pos: Pos) -> Tile:
        x, y = pos
        return self._tiles[y][x]

    def cells(self) -> Iterator[tuple[Pos, Tile]]:
        """Генератор обходу всіх клітинок: ((x, y), tile)."""
        for y, row in enumerate(self._tiles):
            for x, tile in enumerate(row):
                yield (x, y), tile

    def plantable_cells(self) -> list[Pos]:
        return [pos for pos, tile in self.cells() if tile.plantable]

    def __str__(self) -> str:
        return "\n".join("".join(map(str, row)) for row in self._tiles)

    def __repr__(self) -> str:
        return f"Board({self.width}x{self.height})"
