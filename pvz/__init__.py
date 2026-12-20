"""PvZ-lite — tower defense на сітці 5×9 у консолі.

Модулі:
    exceptions — власні винятки
    tiles      — клітинки поля (трава, камінь, могила)
    entities   — рослини, зомбі, горошини, сонце
    board      — поле-матриця
    level      — завантаження рівнів з файлів
    engine     — рушій (правила гри, без виводу)
    storage    — рекорди (текст) і збереження (pickle)
    render     — консольний вивід
    keyboard   — читання клавіш
    app        — головний цикл і меню
"""

from .engine import Game, GameState
from .exceptions import GameError, LevelError
from .level import Level, load_level, parse_level

__all__ = ["Game", "GameState", "GameError", "LevelError", "Level", "load_level", "parse_level"]
__version__ = "1.0"
