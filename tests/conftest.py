import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from pvz import Game, Level, parse_level  # noqa: E402

SIMPLE_LEVEL = """
name = Тест
sun = 500
sky_sun = 0
plants = 1 2 3 4

[grid]
.........
....#....
.........

[waves]
1000: Z@1
"""


@pytest.fixture
def level() -> Level:
    return parse_level(SIMPLE_LEVEL, source="test")


@pytest.fixture
def game(level: Level) -> Game:
    """Гра на полі 9×3 без неба й без зомбі в найближчі 1000 с."""
    return Game(level, seed=42)


def run(game: Game, seconds: float, dt: float = 0.1) -> None:
    for _ in range(round(seconds / dt)):
        game.tick(dt)
        if game.is_over:
            break
