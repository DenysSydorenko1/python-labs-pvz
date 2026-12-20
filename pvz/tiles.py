"""Клітинки поля (фон): трава, камінь, … Спільний базовий клас Tile."""

from __future__ import annotations

from typing import ClassVar

from .exceptions import LevelError


class Tile:
    """Базова клітинка поля.

    Атрибути класу описують властивості типу клітинки,
    а реєстр дозволяє створити клітинку за символом з файлу рівня.
    """

    symbol: ClassVar[str] = "?"
    name: ClassVar[str] = "клітинка"
    plantable: ClassVar[bool] = True
    registry: ClassVar[dict[str, type[Tile]]] = {}

    def __init_subclass__(cls, **kwargs: object) -> None:
        super().__init_subclass__(**kwargs)
        Tile.registry[cls.symbol] = cls

    @classmethod
    def from_symbol(cls, symbol: str) -> Tile:
        try:
            tile_cls = cls.registry[symbol]
        except KeyError as error:
            known = " ".join(sorted(cls.registry))
            raise LevelError(f"Невідомий символ клітинки {symbol!r} (є: {known})") from error
        return tile_cls()

    def __str__(self) -> str:
        return self.symbol

    def __repr__(self) -> str:
        return f"{type(self).__name__}()"

    def __eq__(self, other: object) -> bool:
        return isinstance(other, Tile) and type(self) is type(other)

    def __hash__(self) -> int:
        return hash(type(self).__name__)


class Grass(Tile):
    symbol = "."
    name = "трава"


class Stone(Tile):
    symbol = "#"
    name = "камінь"
    plantable = False


class Grave(Tile):
    symbol = "+"
    name = "могила"
    plantable = False


# Словник «символ → властивості» (без ланцюжків if) — будується словниковим включенням.
TILE_INFO: dict[str, dict[str, object]] = {
    sym: {"name": cls.name, "plantable": cls.plantable} for sym, cls in Tile.registry.items()
}
