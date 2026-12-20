"""Рушій гри. Нічого не друкує і не читає клавіатуру — лише стан і правила."""

from __future__ import annotations

import random
from collections import deque
from enum import Enum
from typing import Iterator

from .board import Board, Pos
from .decorators import logged, require_running, timed
from .entities import Entity, Pea, Plant, Sun, Zombie
from .exceptions import (
    CannotPlantHereError,
    CellOccupiedError,
    InvalidMoveError,
    NotEnoughSunError,
    PlantingError,
    RechargingError,
)
from .level import Level, WaveEntry


class GameState(Enum):
    RUNNING = "running"
    WON = "won"
    LOST = "lost"


class Game:
    """Стан однієї партії PvZ-lite."""

    def __init__(self, level: Level, *, seed: int | None = None) -> None:
        self.level = level
        self.board: Board = level.board
        self.cursor: Pos = (0, level.rows // 2)
        self.sun: int = level.start_sun
        self.time: float = 0.0
        self.paused: bool = False
        self.killed: int = 0
        self.score: int = 0

        self.plants: dict[Pos, Plant] = {}
        self.zombies: list[Zombie] = []
        self.peas: list[Pea] = []
        self.suns: list[Sun] = []

        self._rng = random.Random(seed)
        self._spawns: deque[WaveEntry] = deque(level.waves)
        self._sky_timer: float = level.sky_sun_interval
        self._ready_at: dict[str, float] = {}       # рослина → коли знову можна садити
        self._state = GameState.RUNNING
        self.log: deque[str] = deque(maxlen=100)

    # ==================================================================
    #  Властивості стану
    # ==================================================================
    @property
    def rows(self) -> int:
        return self.board.height

    @property
    def cols(self) -> int:
        return self.board.width

    @property
    def state(self) -> GameState:
        return self._state

    @property
    def is_over(self) -> bool:
        return self._state is not GameState.RUNNING

    @property
    def won(self) -> bool:
        return self._state is GameState.WON

    @property
    def lost(self) -> bool:
        return self._state is GameState.LOST

    @property
    def zombies_left(self) -> int:
        """Скільки зомбі ще не зʼявилося + скільки на полі."""
        return len(self._spawns) + len(self.zombies)

    @property
    def progress(self) -> float:
        total = len(self.level.waves)
        return 1.0 if total == 0 else (total - len(self._spawns)) / total

    def add_log(self, text: str) -> None:
        self.log.append(f"{self.time:6.1f}s {text}")

    # ==================================================================
    #  Дії гравця
    # ==================================================================
    @logged
    @require_running
    def move_cursor(self, dx: int, dy: int) -> Pos:
        x, y = self.cursor
        new = (x + dx, y + dy)
        if new not in self.board:
            raise InvalidMoveError("Далі — край поля")
        self.cursor = new
        self._react_cursor()
        return new

    @logged
    @require_running
    def move_cursor_to(self, x: int, y: int) -> Pos:
        """Поставити курсор одразу в клітинку (клік мишею)."""
        if (x, y) not in self.board:
            raise InvalidMoveError("Поза полем")
        self.cursor = (x, y)
        self._react_cursor()
        return self.cursor

    @logged
    @require_running
    def plant(self, key: str) -> Plant:
        cls = Plant.registry.get(key)
        if cls is None or key not in self.level.plants:
            raise PlantingError(f"Рослина {key!r} недоступна на цьому рівні")
        x, y = self.cursor
        tile = self.board.tile(self.cursor)
        if not tile.plantable:
            raise CannotPlantHereError(tile.name)
        if self.cursor in self.plants:
            raise CellOccupiedError()
        left = self.recharge_left(key)
        if left > 0:
            raise RechargingError(cls.title, left)
        if self.sun < cls.cost:
            raise NotEnoughSunError(cls.cost, self.sun)

        plant = cls(x, y)
        self.sun -= cls.cost
        self.plants[self.cursor] = plant
        self._ready_at[key] = self.time + cls.recharge
        return plant

    @logged
    @require_running
    def dig(self) -> Plant:
        """Лопата: прибрати рослину під курсором."""
        try:
            return self.plants.pop(self.cursor)
        except KeyError as error:
            raise PlantingError("Тут нема рослини") from error

    def toggle_pause(self) -> bool:
        self.paused = not self.paused
        return self.paused

    def recharge_left(self, key: str) -> float:
        return max(0.0, self._ready_at.get(key, 0.0) - self.time)

    # ==================================================================
    #  Запити від сутностей
    # ==================================================================
    def plant_at(self, x: int, y: int) -> Plant | None:
        return self.plants.get((x, y))

    def entities_at(self, pos: Pos) -> Iterator[Entity]:
        """Генератор усіх сутностей у клітинці."""
        plant = self.plants.get(pos)
        if plant is not None:
            yield plant
        yield from (e for e in self.zombies if e.pos == pos)
        yield from (e for e in self.suns if e.pos == pos)
        yield from (e for e in self.peas if e.pos == pos)

    def zombie_ahead(self, x: int, y: int) -> bool:
        return any(z.y == y and x <= z.x < self.cols for z in self.zombies)

    def first_zombie_between(self, y: int, x_from: float, x_to: float) -> Zombie | None:
        """Найлівіший зомбі в ряду y, якого перетинає відрізок [x_from, x_to]."""
        hit = [z for z in self.zombies if z.y == y and z.is_alive and z.x <= x_to and z.x + 1 >= x_from]
        return min(hit, default=None)

    def add_pea(self, pea: Pea) -> None:
        self.peas.append(pea)

    def add_sun(self, amount: int) -> None:
        self.sun += amount

    def add_sun_token(self, x: int, y: int, *, falling: bool = False) -> Sun:
        token = Sun(x, y, falling=falling)
        self.suns.append(token)
        if self.cursor == (x, y):
            token.on_cursor(self)
        return token

    def spawn_zombie(self, kind: str, y: int, x: float | None = None) -> Zombie:
        zombie = Zombie.create(kind, self.cols - 0.01 if x is None else x, y)
        self.zombies.append(zombie)
        return zombie

    # ==================================================================
    #  Час
    # ==================================================================
    @timed
    def tick(self, dt: float) -> None:
        """Просунути гру на dt секунд."""
        if dt < 0:
            raise ValueError("dt не може бути відʼємним")
        if self.paused or self.is_over:
            return
        self.time += dt
        self._spawn_due()
        self._sky_sun(dt)

        everyone: list[Entity] = [*self.plants.values(), *self.zombies, *self.peas, *self.suns]
        for entity in everyone:
            if entity.is_alive:
                entity.update(self, dt)

        self._react_cursor()
        self._cleanup()
        self._check_end()

    # ---- внутрішні кроки --------------------------------------------
    def _spawn_due(self) -> None:
        while self._spawns and self._spawns[0].time <= self.time:
            entry = self._spawns.popleft()
            row = entry.row if entry.row is not None else self._rng.randrange(self.rows)
            self.spawn_zombie(entry.kind, row)

    def _sky_sun(self, dt: float) -> None:
        if self.level.sky_sun_interval <= 0:
            return
        self._sky_timer -= dt
        if self._sky_timer <= 0:
            self._sky_timer = self.level.sky_sun_interval
            self.add_sun_token(self._rng.randrange(self.cols), self._rng.randrange(self.rows), falling=True)

    def _react_cursor(self) -> None:
        for entity in list(self.entities_at(self.cursor)):
            entity.on_cursor(self)

    def _cleanup(self) -> None:
        dead = [z for z in self.zombies if not z.is_alive]
        self.killed += len(dead)
        self.score += sum(z.reward for z in dead)
        self.zombies = [z for z in self.zombies if z.is_alive]
        self.plants = {pos: p for pos, p in self.plants.items() if p.is_alive}
        self.peas = [p for p in self.peas if p.is_alive]
        self.suns = [s for s in self.suns if s.is_alive]

    def _check_end(self) -> None:
        if any(z.x < 0 for z in self.zombies):
            self._state = GameState.LOST
        elif not self._spawns and not self.zombies:
            self._state = GameState.WON
            self.score += 100 + self.sun // 5

    def __repr__(self) -> str:
        return (f"Game(level={self.level.name!r}, t={self.time:.1f}, sun={self.sun}, "
                f"plants={len(self.plants)}, zombies={len(self.zombies)}, state={self._state.value})")
