"""Тести завантаження рівнів і поля."""

from pathlib import Path

import pytest

from pvz import LevelError, load_level, parse_level
from pvz.board import Board
from pvz.level import expand_token, load_index
from pvz.tiles import Grass, Stone

from conftest import ROOT, SIMPLE_LEVEL

LEVELS = load_index(ROOT / "levels" / "index.txt")


@pytest.mark.parametrize("path", LEVELS, ids=lambda p: p.name)
def test_real_levels_load(path: Path) -> None:
    level = load_level(path)
    assert (level.rows, level.cols) == (5, 9)
    assert level.waves == sorted(level.waves)


def test_parse_simple(level) -> None:
    assert level.name == "Тест"
    assert level.start_sun == 500
    assert level.plants == ("1", "2", "3", "4")
    assert level.waves[0].row == 0


def test_expand_token() -> None:
    assert list(expand_token("C*2@3", rows=5)) == [("C", 2), ("C", 2)]
    assert list(expand_token("z", rows=5)) == [("Z", None)]


def test_group_is_spread_in_time() -> None:
    level = parse_level(SIMPLE_LEVEL.replace("1000: Z@1", "10: Z*3"))
    assert [w.time for w in level.waves] == [10, 11.5, 13]


@pytest.mark.parametrize("broken", [
    SIMPLE_LEVEL.replace("[grid]", "[grd]"),                 # невідома секція
    SIMPLE_LEVEL.replace("....#....", "....?...."),          # невідомий символ
    SIMPLE_LEVEL.replace("....#....", "....#..."),           # різна довжина рядів
    SIMPLE_LEVEL.replace("1000: Z@1", "1000: Q"),            # невідомий зомбі
    SIMPLE_LEVEL.replace("1000: Z@1", "1000: Z@9"),          # ряд поза полем
    SIMPLE_LEVEL.replace("1000: Z@1", "сто: Z"),             # час не число
    SIMPLE_LEVEL.replace("1000: Z@1", "1000 Z"),             # нема двокрапки
    SIMPLE_LEVEL.replace("sun = 500", "sun = багато"),       # сонце не число
    SIMPLE_LEVEL.replace("plants = 1 2 3 4", "plants = 7"),  # невідома рослина
    SIMPLE_LEVEL.split("[waves]")[0],                        # немає хвиль
    "name = x\n[waves]\n1: Z",                               # немає поля
])
def test_broken_levels(broken: str) -> None:
    with pytest.raises(LevelError):
        parse_level(broken, source="broken")


def test_missing_file(tmp_path: Path) -> None:
    with pytest.raises(LevelError) as info:
        load_level(tmp_path / "nope.txt")
    assert isinstance(info.value.__cause__, FileNotFoundError)


# ---- поле ------------------------------------------------------------
@pytest.fixture
def board() -> Board:
    return Board.from_strings([".#.", "...", "..#"])


def test_board_sequence_protocol(board: Board) -> None:
    assert len(board) == 3
    assert isinstance(board[0][0], Grass)
    assert isinstance(board[0][1], Stone)
    assert len(board[1:]) == 2
    assert [len(row) for row in board] == [3, 3, 3]


@pytest.mark.parametrize("pos, inside", [
    ((0, 0), True), ((2, 2), True), ((3, 0), False), ((-1, 0), False), ((0, 3), False), ("x", False),
])
def test_board_contains(board: Board, pos: object, inside: bool) -> None:
    assert (pos in board) is inside


def test_board_cells_and_str(board: Board) -> None:
    assert board.plantable_cells() == [(0, 0), (2, 0), (0, 1), (1, 1), (2, 1), (0, 2), (1, 2)]
    assert str(board) == ".#.\n...\n..#"
