"""Сутності на полі: рослини, зомбі, горошини, сонечка.

Усі сутності мають спільний базовий клас Entity. Поведінку додають міксини:
    Movable     — рухається по ряду
    Shooter     — стріляє горошинами
    Producer    — виробляє сонце
    Dangerous   — кусає рослини
    Collectable — збирається курсором

Рушій викликає лише entity.update(game, dt) та entity.on_cursor(game)
і ніде не перевіряє «а який це тип» — кожен клас сам перевизначає поведінку.
"""

from __future__ import annotations

import math
from typing import TYPE_CHECKING, ClassVar

if TYPE_CHECKING:  # уникаємо циклічного імпорту, потрібно лише для анотацій
    from .engine import Game


class Entity:
    """Базовий клас усього, що живе на полі."""

    symbol: ClassVar[str] = "?"
    title: ClassVar[str] = "сутність"
    max_hp: ClassVar[float] = 100

    def __init__(self, x: float, y: int) -> None:
        self.x: float = float(x)   # позиція в ряду (дробова — для плавного руху)
        self.y: int = y            # номер ряду
        self._hp: float = float(self.max_hp)

    # ---- властивості -------------------------------------------------
    @property
    def hp(self) -> float:
        return self._hp

    @hp.setter
    def hp(self, value: float) -> None:
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise TypeError(f"hp має бути числом, а не {type(value).__name__}")
        self._hp = min(max(0.0, float(value)), float(self.max_hp))

    @property
    def is_alive(self) -> bool:
        return self._hp > 0

    @property
    def col(self) -> int:
        """Номер стовпчика, у якому зараз сутність."""
        return math.floor(self.x)

    @property
    def pos(self) -> tuple[int, int]:
        return self.col, self.y

    # ---- поведінка ---------------------------------------------------
    def take_damage(self, amount: float) -> None:
        if amount < 0:
            raise ValueError("Шкода не може бути відʼємною")
        self.hp = self._hp - amount

    def kill(self) -> None:
        self._hp = 0.0

    def update(self, game: Game, dt: float) -> None:
        """Один крок часу. Базова сутність нічого не робить."""

    def on_cursor(self, game: Game) -> None:
        """Реакція на курсор гравця. За замовчуванням — жодної."""

    # ---- системні методи --------------------------------------------
    def __str__(self) -> str:
        return self.symbol

    def __repr__(self) -> str:
        return f"{type(self).__name__}(x={self.x:.2f}, y={self.y}, hp={self._hp:.0f})"


# ======================================================================
#  Міксини поведінки
# ======================================================================
class Movable(Entity):
    speed: ClassVar[float] = 0.0      # клітинок за секунду
    direction: ClassVar[int] = -1     # -1 — ліворуч, +1 — праворуч

    def move(self, dt: float) -> None:
        self.x += self.direction * self.speed * dt


class Dangerous(Entity):
    bite_dps: ClassVar[float] = 50.0  # шкода за секунду

    def bite(self, target: Entity, dt: float) -> None:
        target.take_damage(self.bite_dps * dt)


class Shooter(Entity):
    fire_interval: ClassVar[float] = 1.5

    def __init__(self, x: float, y: int) -> None:
        super().__init__(x, y)
        self._reload = 0.5

    def update(self, game: Game, dt: float) -> None:
        super().update(game, dt)
        self._reload = max(0.0, self._reload - dt)
        if self._reload == 0 and game.zombie_ahead(self.col, self.y):
            game.add_pea(Pea(self.col + 0.6, self.y))
            self._reload = self.fire_interval


class Producer(Entity):
    produce_interval: ClassVar[float] = 10.0
    first_delay: ClassVar[float] = 6.0

    def __init__(self, x: float, y: int) -> None:
        super().__init__(x, y)
        self._timer = self.first_delay

    def update(self, game: Game, dt: float) -> None:
        super().update(game, dt)
        self._timer -= dt
        if self._timer <= 0:
            game.add_sun_token(self.col, self.y)
            self._timer = self.produce_interval


class Collectable(Entity):
    value: ClassVar[int] = 25

    def on_cursor(self, game: Game) -> None:
        if self.is_alive:
            game.add_sun(self.value)
            self.kill()


# ======================================================================
#  Рослини
# ======================================================================
class Plant(Entity):
    """Базова рослина. Підкласи з key реєструються автоматично."""

    cost: ClassVar[int] = 0
    recharge: ClassVar[float] = 0.0
    key: ClassVar[str] = ""
    registry: ClassVar[dict[str, type[Plant]]] = {}

    def __init_subclass__(cls, **kwargs: object) -> None:
        super().__init_subclass__(**kwargs)
        if cls.key:
            Plant.registry[cls.key] = cls


class Peashooter(Shooter, Plant):
    symbol = "P"
    title = "Горохострел"
    key = "1"
    cost = 100
    recharge = 5.0
    max_hp = 300


class Sunflower(Producer, Plant):
    symbol = "S"
    title = "Соняшник"
    key = "2"
    cost = 50
    recharge = 5.0
    max_hp = 300


class WallNut(Plant):
    symbol = "W"
    title = "Горіх"
    key = "3"
    cost = 50
    recharge = 20.0
    max_hp = 4000


class Repeater(Shooter, Plant):
    symbol = "R"
    title = "Двострел"
    key = "4"
    cost = 200
    recharge = 7.5
    max_hp = 300
    fire_interval = 0.75


# ======================================================================
#  Зомбі
# ======================================================================
class Zombie(Dangerous, Movable, Entity):
    symbol = "Z"
    title = "Зомбі"
    max_hp = 200
    speed = 0.25
    reward: ClassVar[int] = 10
    registry: ClassVar[dict[str, type[Zombie]]] = {}
    total_created: ClassVar[int] = 0   # лічильник — атрибут класу

    def __init_subclass__(cls, **kwargs: object) -> None:
        super().__init_subclass__(**kwargs)
        Zombie.registry[cls.symbol] = cls

    def __init__(self, x: float, y: int) -> None:
        super().__init__(x, y)
        Zombie.total_created += 1

    @classmethod
    def create(cls, kind: str, x: float, y: int) -> Zombie:
        return cls.registry[kind](x, y)

    @staticmethod
    def kinds() -> list[str]:
        return sorted(Zombie.registry)

    def update(self, game: Game, dt: float) -> None:
        super().update(game, dt)
        plant = game.plant_at(self.col, self.y)
        if plant is not None:
            self.bite(plant, dt)
        else:
            self.move(dt)

    def __lt__(self, other: Zombie) -> bool:
        """Порівняння за позицією: «менший» — той, хто лівіше (ближче до будинку)."""
        return self.x < other.x


Zombie.registry[Zombie.symbol] = Zombie


class ConeZombie(Zombie):
    symbol = "C"
    title = "Зомбі з конусом"
    max_hp = 560
    reward = 20


class BucketZombie(Zombie):
    symbol = "B"
    title = "Зомбі з відром"
    max_hp = 1300
    reward = 40


class FastZombie(Zombie):
    symbol = "F"
    title = "Швидкий зомбі"
    max_hp = 150
    speed = 0.55
    reward = 15


# ======================================================================
#  Снаряди та бонуси
# ======================================================================
class Pea(Movable, Entity):
    symbol = "o"
    title = "Горошина"
    max_hp = 1
    speed = 5.0
    direction = 1
    damage: ClassVar[float] = 20

    def update(self, game: Game, dt: float) -> None:
        super().update(game, dt)
        old_x = self.x
        self.move(dt)
        target = game.first_zombie_between(self.y, old_x, self.x)
        if target is not None:
            target.take_damage(self.damage)
            self.kill()
        elif self.x >= game.cols:
            self.kill()


class Sun(Collectable, Entity):
    symbol = "*"
    title = "Сонце"
    max_hp = 1
    value = 25
    lifetime: ClassVar[float] = 12.0

    def __init__(self, x: float, y: int, *, falling: bool = False) -> None:
        super().__init__(x, y)
        self.time_left = self.lifetime
        self.falling = falling  # впало з неба (для анімації у графічному режимі)

    @property
    def age(self) -> float:
        return self.lifetime - self.time_left

    def update(self, game: Game, dt: float) -> None:
        super().update(game, dt)
        self.time_left -= dt
        if self.time_left <= 0:
            self.kill()
