"""Власні винятки гри.

Ієрархія:
    GameError
    ├── LevelError          — битий / відсутній файл рівня
    ├── InvalidMoveError    — курсор намагається вийти за межі поля
    ├── PlantingError       — не вдалося посадити рослину
    │   ├── NotEnoughSunError
    │   ├── CellOccupiedError
    │   ├── CannotPlantHereError
    │   └── RechargingError
    ├── GameOverError       — дія після завершення гри
    └── SaveError           — помилка збереження / завантаження
"""

from __future__ import annotations


class GameError(Exception):
    """Базовий клас для всіх помилок гри."""


class LevelError(GameError):
    """Файл рівня відсутній або має неправильний формат."""

    def __init__(self, message: str, *, source: str | None = None, line: int | None = None) -> None:
        self.source = source
        self.line = line
        where = ""
        if source is not None:
            where = f"{source}"
            if line is not None:
                where += f", рядок {line}"
            where = f" [{where}]"
        super().__init__(f"{message}{where}")


class InvalidMoveError(GameError):
    """Недопустимий хід курсора (за межі поля)."""


class PlantingError(GameError):
    """Загальна помилка висадки рослини."""


class NotEnoughSunError(PlantingError):
    def __init__(self, need: int, have: int) -> None:
        self.need = need
        self.have = have
        super().__init__(f"Не вистачає сонця: треба {need}, є {have}")


class CellOccupiedError(PlantingError):
    def __init__(self) -> None:
        super().__init__("Клітинка вже зайнята рослиною")


class CannotPlantHereError(PlantingError):
    def __init__(self, tile_name: str) -> None:
        super().__init__(f"Тут не можна садити: {tile_name}")


class RechargingError(PlantingError):
    def __init__(self, title: str, seconds: float) -> None:
        super().__init__(f"{title} ще перезаряджається: {seconds:.1f} с")


class GameOverError(GameError):
    """Спроба зробити дію, коли гру вже завершено."""


class SaveError(GameError):
    """Не вдалося зберегти або завантажити гру."""
