"""Тести рушія: рух курсора, висадка, бій, виграш і програш. Без консолі."""

from pathlib import Path

import pytest

from pvz import Game, GameState
from pvz.entities import Peashooter, Sun, WallNut
from pvz.exceptions import (
    CannotPlantHereError,
    CellOccupiedError,
    GameOverError,
    InvalidMoveError,
    NotEnoughSunError,
    PlantingError,
    RechargingError,
)
from pvz.storage import load_game, save_game

from conftest import run


# ---- рух курсора -----------------------------------------------------
def test_cursor_starts_in_middle_row(game: Game) -> None:
    assert game.cursor == (0, 1)


@pytest.mark.parametrize("dx, dy, expected", [
    (1, 0, (1, 1)),
    (0, -1, (0, 0)),
    (0, 1, (0, 2)),
])
def test_cursor_moves(game: Game, dx: int, dy: int, expected: tuple[int, int]) -> None:
    assert game.move_cursor(dx, dy) == expected
    assert game.cursor == expected


@pytest.mark.parametrize("setup, bad", [
    ([], (-1, 0)),                 # лівий край
    ([(0, -1)], (0, -1)),          # верхній край
    ([(0, 1)], (0, 1)),            # нижній край
])
def test_cursor_cannot_leave_board(game: Game, setup: list[tuple[int, int]], bad: tuple[int, int]) -> None:
    for step in setup:
        game.move_cursor(*step)
    before = game.cursor
    with pytest.raises(InvalidMoveError):
        game.move_cursor(*bad)
    assert game.cursor == before


def test_cursor_stops_at_right_edge(game: Game) -> None:
    for _ in range(8):
        game.move_cursor(1, 0)
    with pytest.raises(InvalidMoveError):
        game.move_cursor(1, 0)
    assert game.cursor == (8, 1)


def test_moves_are_logged(game: Game) -> None:
    game.move_cursor(1, 0)
    assert "move_cursor(1, 0)" in game.log[-1]


# ---- висадка ---------------------------------------------------------
def test_plant_costs_sun(game: Game) -> None:
    plant = game.plant("1")
    assert isinstance(plant, Peashooter)
    assert game.sun == 500 - Peashooter.cost
    assert game.plant_at(0, 1) is plant


def test_cannot_plant_twice(game: Game) -> None:
    game.plant("3")
    with pytest.raises(CellOccupiedError):
        game.plant("1")


def test_cannot_plant_on_stone(game: Game) -> None:
    for _ in range(4):
        game.move_cursor(1, 0)
    assert game.cursor == (4, 1)
    with pytest.raises(CannotPlantHereError):
        game.plant("1")


def test_not_enough_sun(game: Game) -> None:
    game.sun = 10
    with pytest.raises(NotEnoughSunError) as info:
        game.plant("1")
    assert info.value.need == 100


def test_recharge(game: Game) -> None:
    game.plant("1")
    game.move_cursor(1, 0)
    with pytest.raises(RechargingError):
        game.plant("1")
    run(game, Peashooter.recharge + 0.1)
    game.plant("1")


def test_unknown_plant(game: Game) -> None:
    with pytest.raises(PlantingError):
        game.plant("9")


def test_dig_removes_plant(game: Game) -> None:
    game.plant("3")
    game.dig()
    assert game.plant_at(0, 1) is None
    with pytest.raises(PlantingError):
        game.dig()


# ---- сонце -----------------------------------------------------------
def test_cursor_collects_sun(game: Game) -> None:
    game.add_sun_token(3, 1)
    sun_before = game.sun
    for _ in range(3):
        game.move_cursor(1, 0)
    assert game.sun == sun_before + Sun.value


def test_sunflower_produces_sun(game: Game) -> None:
    game.plant("2")
    game.move_cursor(0, 1)       # відводимо курсор, щоб не збирало автоматично
    run(game, 6.5)
    assert len(game.suns) == 1


def test_sun_disappears(game: Game) -> None:
    game.add_sun_token(5, 0)
    run(game, Sun.lifetime + 0.5)
    assert game.suns == []


# ---- бій -------------------------------------------------------------
def test_peashooter_kills_zombie(game: Game) -> None:
    game.plant("1")
    zombie = game.spawn_zombie("Z", 1)
    run(game, 30)
    assert not zombie.is_alive
    assert game.killed == 1
    assert game.score >= zombie.reward


def test_peashooter_ignores_other_rows(game: Game) -> None:
    game.plant("1")
    game.spawn_zombie("Z", 0)
    run(game, 3)
    assert game.peas == []


def test_zombie_eats_plant(game: Game) -> None:
    game.move_cursor(1, 0)
    nut = game.plant("3")
    zombie = game.spawn_zombie("Z", 1, x=1.5)
    run(game, 2)
    assert zombie.x == pytest.approx(1.5)          # стоїть і їсть
    assert nut.hp < WallNut.max_hp


# ---- кінець гри ------------------------------------------------------
def test_zombie_reaches_house_loses(game: Game) -> None:
    game.spawn_zombie("F", 2, x=0.2)
    run(game, 2)
    assert game.lost and game.state is GameState.LOST
    with pytest.raises(GameOverError):
        game.move_cursor(1, 0)


def test_all_waves_cleared_wins(game: Game) -> None:
    game._spawns.clear()           # тест: хвиль більше немає
    game.tick(0.1)
    assert game.won and game.is_over


def test_waves_spawn_on_time(game: Game) -> None:
    game.time = 999.95
    game.tick(0.1)
    assert len(game.zombies) == 1
    assert game.zombies[0].y == 0


def test_pause_freezes_time(game: Game) -> None:
    game.toggle_pause()
    run(game, 1)
    assert game.time == 0


def test_negative_dt(game: Game) -> None:
    with pytest.raises(ValueError):
        game.tick(-1)


# ---- збереження ------------------------------------------------------
def test_save_and_load(game: Game, tmp_path: Path) -> None:
    game.plant("2")
    game.spawn_zombie("C", 0)
    path = tmp_path / "save.dat"
    save_game(game, path)
    loaded = load_game(path)
    assert loaded.sun == game.sun
    assert loaded.plant_at(0, 1) is not None
    assert len(loaded.zombies) == 1


# ---- клік мишею ------------------------------------------------------
def test_move_cursor_to_collects_sun(game: Game) -> None:
    game.add_sun_token(6, 2, falling=True)
    before = game.sun
    assert game.move_cursor_to(6, 2) == (6, 2)
    assert game.sun == before + Sun.value


def test_move_cursor_to_outside(game: Game) -> None:
    with pytest.raises(InvalidMoveError):
        game.move_cursor_to(20, 0)
    assert game.cursor == (0, 1)
