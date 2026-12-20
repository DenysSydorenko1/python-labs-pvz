"""Графічна версія на pygame.

Рушій (engine.py) той самий, що й у консольній версії — тут лише інший «екран»
та керування мишею. Уся графіка малюється кодом (без картинок), тому
нічого, крім pygame, не потрібно.

Керування:
    ЛКМ по картці зверху   — обрати рослину (або клавіші 1–4)
    ЛКМ по клітинці        — посадити обрану рослину / викопати лопатою
    ЛКМ по сонцю           — зібрати сонце
    ПКМ                    — скасувати вибір
    WASD / стрілки         — рухати жовтий курсор, Пробіл — посадити під курсором
    X — лопата, P — пауза, K / L — зберегти / завантажити, Esc — меню
"""

from __future__ import annotations

import functools
import math
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

import pygame

from .engine import Game
from .entities import Entity, Pea, Plant, Sun, Zombie
from .exceptions import GameError, LevelError
from .level import Level, load_index, load_level
from .storage import load_game, load_records, record_from_game, save_game, save_record, top_records

# ----------------------------------------------------------------------
#  Розміри
# ----------------------------------------------------------------------
CELL_W, CELL_H = 88, 96
FIELD_X, FIELD_Y = 86, 120
RIGHT_MARGIN, BOTTOM_MARGIN = 70, 46
FPS = 60

Color = tuple[int, int, int]

GRASS_A: Color = (104, 178, 64)
GRASS_B: Color = (92, 162, 56)
TEXT: Color = (255, 250, 230)
DARK: Color = (30, 30, 30)
WOOD: Color = (126, 84, 44)
WOOD_DARK: Color = (92, 58, 28)
SUN_Y: Color = (255, 214, 40)

KEY_TO_DIR: dict[int, tuple[int, int]] = {
    pygame.K_w: (0, -1), pygame.K_UP: (0, -1),
    pygame.K_s: (0, 1), pygame.K_DOWN: (0, 1),
    pygame.K_a: (-1, 0), pygame.K_LEFT: (-1, 0),
    pygame.K_d: (1, 0), pygame.K_RIGHT: (1, 0),
}
SHOVEL = "shovel"


@functools.lru_cache(maxsize=None)
def font(size: int, bold: bool = False) -> pygame.font.Font:
    """Шрифт з кирилицею (кешується декоратором)."""
    return pygame.font.SysFont("segoeui,arial,dejavusans,freesans", size, bold=bold)


def text(surf: pygame.Surface, msg: str, pos: tuple[float, float], size: int = 20, *,
         color: Color = TEXT, bold: bool = False, center: bool = False, shadow: bool = True) -> pygame.Rect:
    img = font(size, bold).render(msg, True, color)
    rect = img.get_rect()
    if center:
        rect.center = (int(pos[0]), int(pos[1]))
    else:
        rect.topleft = (int(pos[0]), int(pos[1]))
    if shadow:
        surf.blit(font(size, bold).render(msg, True, (0, 0, 0)), rect.move(2, 2))
    surf.blit(img, rect)
    return rect


# ======================================================================
#  Малювання сутностей. Кожна функція: (поверхня, x, y низу, час, сутність|None, масштаб)
# ======================================================================
Painter = Callable[[pygame.Surface, float, float, float, "Entity | None", float], None]


def _stem(s: pygame.Surface, x: float, y: float, top: float, k: float, sway: float) -> None:
    pygame.draw.line(s, (40, 120, 40), (x, y), (x + sway, y - top * k), max(2, int(5 * k)))
    for side in (-1, 1):
        rect = pygame.Rect(0, 0, int(26 * k), int(11 * k))
        rect.center = (int(x + side * 12 * k), int(y - 8 * k))
        pygame.draw.ellipse(s, (60, 150, 50), rect)
        pygame.draw.ellipse(s, (35, 100, 35), rect, max(1, int(2 * k)))


def draw_peashooter(s: pygame.Surface, x: float, y: float, t: float, e: Entity | None, k: float = 1.0,
                    *, double: bool = False) -> None:
    sway = math.sin(t * 2.5 + x) * 2 * k
    _stem(s, x, y, 36, k, sway)
    hx, hy = x + sway, y - 50 * k
    head = (70, 160, 45) if double else (120, 205, 70)
    edge = (35, 100, 30)
    if double:  # листок-«чубчик» у двострела
        pygame.draw.polygon(s, (40, 120, 40), [(hx - 18 * k, hy - 8 * k), (hx - 34 * k, hy - 26 * k),
                                               (hx - 8 * k, hy - 16 * k)])
    pygame.draw.circle(s, head, (hx, hy), 20 * k)
    pygame.draw.circle(s, edge, (hx, hy), 20 * k, max(1, int(2 * k)))
    pygame.draw.rect(s, head, (hx + 10 * k, hy - 8 * k, 20 * k, 16 * k))
    pygame.draw.circle(s, head, (hx + 30 * k, hy), 10 * k)
    pygame.draw.circle(s, edge, (hx + 30 * k, hy), 10 * k, max(1, int(2 * k)))
    pygame.draw.circle(s, (20, 60, 20), (hx + 32 * k, hy), 5 * k)
    pygame.draw.circle(s, DARK, (hx + 3 * k, hy - 6 * k), 4.5 * k)
    pygame.draw.circle(s, (255, 255, 255), (hx + 4.5 * k, hy - 7.5 * k), 1.5 * k)


def draw_repeater(s: pygame.Surface, x: float, y: float, t: float, e: Entity | None, k: float = 1.0) -> None:
    draw_peashooter(s, x, y, t, e, k, double=True)


def draw_sunflower(s: pygame.Surface, x: float, y: float, t: float, e: Entity | None, k: float = 1.0) -> None:
    sway = math.sin(t * 2 + x) * 3 * k
    _stem(s, x, y, 34, k, sway)
    cx, cy = x + sway, y - 50 * k
    for i in range(12):
        a = i * math.tau / 12 + math.sin(t) * 0.1
        px, py = cx + math.cos(a) * 21 * k, cy + math.sin(a) * 21 * k
        pygame.draw.circle(s, (255, 200, 30), (px, py), 9 * k)
        pygame.draw.circle(s, (220, 160, 20), (px, py), 9 * k, max(1, int(1.5 * k)))
    pygame.draw.circle(s, (140, 85, 30), (cx, cy), 15 * k)
    pygame.draw.circle(s, (100, 60, 20), (cx, cy), 15 * k, max(1, int(2 * k)))
    for ex in (-5, 5):
        pygame.draw.circle(s, DARK, (cx + ex * k, cy - 3 * k), 2.5 * k)
    pygame.draw.arc(s, DARK, (cx - 7 * k, cy - 4 * k, 14 * k, 11 * k), math.pi * 1.1, math.pi * 1.9,
                    max(1, int(2 * k)))


def draw_wallnut(s: pygame.Surface, x: float, y: float, t: float, e: Entity | None, k: float = 1.0) -> None:
    body = pygame.Rect(0, 0, int(50 * k), int(62 * k))
    body.midbottom = (int(x), int(y))
    pygame.draw.ellipse(s, (196, 136, 66), body)
    pygame.draw.ellipse(s, (120, 76, 32), body, max(1, int(3 * k)))
    look = math.sin(t * 0.8) * 2 * k
    for ex in (-10, 10):
        c = (x + ex * k, y - 40 * k)
        pygame.draw.circle(s, (255, 255, 255), c, 7 * k)
        pygame.draw.circle(s, DARK, (c[0] + look, c[1]), 3.2 * k)
    ratio = e.hp / e.max_hp if e is not None else 1.0
    pygame.draw.line(s, (110, 70, 30), (x - 8 * k, y - 20 * k), (x + 8 * k, y - 20 * k), max(1, int(2 * k)))
    if ratio < 0.66:
        pygame.draw.lines(s, (90, 55, 20), False, [(x - 18 * k, y - 52 * k), (x - 10 * k, y - 44 * k),
                                                   (x - 16 * k, y - 34 * k)], max(1, int(2 * k)))
    if ratio < 0.33:
        pygame.draw.lines(s, (90, 55, 20), False, [(x + 20 * k, y - 30 * k), (x + 10 * k, y - 22 * k),
                                                   (x + 16 * k, y - 10 * k)], max(1, int(2 * k)))


def draw_zombie(s: pygame.Surface, x: float, y: float, t: float, e: Entity | None, k: float = 1.0,
                *, eating: bool = False) -> None:
    phase = t * 4 + (id(e) % 17)
    swing = 0.0 if eating else math.sin(phase) * 7 * k
    coat, skin = (112, 86, 62), (164, 186, 132)
    symbol = e.symbol if e is not None else "Z"
    if symbol == "F":
        coat = (80, 60, 110)
    for d in (swing, -swing):  # ноги
        pygame.draw.line(s, (60, 60, 92), (x - 4 * k, y - 40 * k), (x - 4 * k + d, y - 2 * k), max(2, int(8 * k)))
    torso = pygame.Rect(int(x - 17 * k), int(y - 82 * k), int(34 * k), int(44 * k))
    pygame.draw.rect(s, coat, torso, border_radius=int(5 * k))
    pygame.draw.rect(s, (70, 52, 36), torso, max(1, int(2 * k)), border_radius=int(5 * k))
    pygame.draw.rect(s, (235, 235, 225), (x - 6 * k, y - 82 * k, 12 * k, 26 * k))
    pygame.draw.polygon(s, (200, 30, 30), [(x - 3 * k, y - 80 * k), (x + 3 * k, y - 80 * k), (x, y - 56 * k)])
    arm_y = math.sin(t * 14) * 4 * k if eating else math.sin(phase * 0.5) * 2 * k
    for dy in (0, 8):  # руки витягнуті вперед (ліворуч)
        hand = (x - 40 * k, y - 72 * k + dy * k + arm_y)
        pygame.draw.line(s, coat, (x - 10 * k, y - 74 * k + dy * k), hand, max(2, int(7 * k)))
        pygame.draw.circle(s, skin, hand, 5 * k)
    head = (x - 2 * k, y - 96 * k)
    pygame.draw.circle(s, skin, head, 16 * k)
    pygame.draw.circle(s, (100, 120, 80), head, 16 * k, max(1, int(2 * k)))
    for ex, r in ((-8, 6), (2, 5)):
        pygame.draw.circle(s, (250, 250, 240), (head[0] + ex * k, head[1] - 3 * k), r * k)
        pygame.draw.circle(s, DARK, (head[0] + ex * k - 1.5 * k, head[1] - 3 * k), 2 * k)
    mouth = 5 * k if eating and math.sin(t * 14) > 0 else 2 * k
    pygame.draw.rect(s, (60, 20, 20), (head[0] - 9 * k, head[1] + 6 * k, 12 * k, mouth + 2 * k))
    if symbol == "C":
        cone = [(head[0] - 15 * k, head[1] - 9 * k), (head[0] + 13 * k, head[1] - 9 * k), (head[0] - 1 * k, head[1] - 46 * k)]
        pygame.draw.polygon(s, (240, 130, 30), cone)
        pygame.draw.polygon(s, (180, 90, 20), cone, max(1, int(2 * k)))
        pygame.draw.line(s, (255, 230, 200), (head[0] - 9 * k, head[1] - 22 * k), (head[0] + 7 * k, head[1] - 22 * k),
                         max(1, int(3 * k)))
    elif symbol == "B":
        pygame.draw.rect(s, (150, 155, 165), (head[0] - 16 * k, head[1] - 34 * k, 30 * k, 26 * k), border_radius=int(3 * k))
        pygame.draw.rect(s, (90, 95, 105), (head[0] - 16 * k, head[1] - 34 * k, 30 * k, 26 * k), max(1, int(2 * k)),
                         border_radius=int(3 * k))
        pygame.draw.rect(s, (110, 115, 125), (head[0] - 19 * k, head[1] - 12 * k, 36 * k, 5 * k))
    elif symbol == "F":
        pygame.draw.rect(s, (220, 40, 40), (head[0] - 16 * k, head[1] - 12 * k, 32 * k, 5 * k))
    if e is not None and e.hp < e.max_hp:
        w = 40 * k
        pygame.draw.rect(s, (60, 0, 0), (x - w / 2, y - 125 * k, w, 5 * k))
        pygame.draw.rect(s, (230, 60, 50), (x - w / 2, y - 125 * k, w * e.hp / e.max_hp, 5 * k))


def draw_pea(s: pygame.Surface, x: float, y: float) -> None:
    pygame.draw.circle(s, (130, 225, 70), (x, y), 8)
    pygame.draw.circle(s, (50, 120, 30), (x, y), 8, 2)
    pygame.draw.circle(s, (220, 255, 200), (x - 3, y - 3), 2.5)


@functools.lru_cache(maxsize=4)
def _glow(radius: int) -> pygame.Surface:
    glow = pygame.Surface((radius * 2, radius * 2), pygame.SRCALPHA)
    for r in range(radius, 0, -2):
        alpha = int(90 * (1 - r / radius))
        pygame.draw.circle(glow, (255, 230, 80, alpha), (radius, radius), r)
    return glow


def draw_sun(s: pygame.Surface, x: float, y: float, t: float, k: float = 1.0) -> None:
    g = _glow(int(34 * k))
    s.blit(g, (x - g.get_width() / 2, y - g.get_height() / 2))
    for i in range(10):
        a = i * math.tau / 10 + t * 0.8
        tip = (x + math.cos(a) * 26 * k, y + math.sin(a) * 26 * k)
        left = (x + math.cos(a - 0.18) * 15 * k, y + math.sin(a - 0.18) * 15 * k)
        right = (x + math.cos(a + 0.18) * 15 * k, y + math.sin(a + 0.18) * 15 * k)
        pygame.draw.polygon(s, (255, 200, 20), [left, tip, right])
    pygame.draw.circle(s, SUN_Y, (x, y), 16 * k)
    pygame.draw.circle(s, (255, 245, 150), (x - 3 * k, y - 3 * k), 9 * k)


def draw_shovel(s: pygame.Surface, x: float, y: float, k: float = 1.0) -> None:
    pygame.draw.line(s, (140, 90, 40), (x + 14 * k, y - 46 * k), (x - 2 * k, y - 16 * k), max(2, int(6 * k)))
    blade = [(x - 2 * k, y - 22 * k), (x - 16 * k, y - 12 * k), (x - 18 * k, y + 2 * k), (x - 4 * k, y - 2 * k), (x + 4 * k, y - 14 * k)]
    pygame.draw.polygon(s, (190, 195, 205), blade)
    pygame.draw.polygon(s, (110, 115, 125), blade, max(1, int(2 * k)))


PLANT_PAINTERS: dict[str, Painter] = {
    "P": draw_peashooter,
    "R": draw_repeater,
    "S": draw_sunflower,
    "W": draw_wallnut,
}


# ======================================================================
#  Екран гри
# ======================================================================
@dataclass
class Button:
    rect: pygame.Rect
    label: str
    action: Callable[[], None]

    def draw(self, s: pygame.Surface, hover: bool) -> None:
        color = (150, 100, 50) if hover else WOOD
        pygame.draw.rect(s, color, self.rect, border_radius=10)
        pygame.draw.rect(s, WOOD_DARK, self.rect, 3, border_radius=10)
        text(s, self.label, self.rect.center, 24, bold=True, center=True)


@dataclass
class GameScreen:
    """Партія у вікні. Не знає правил — лише показує Game і передає йому дії."""

    game: Game
    player: str
    save_path: Path
    records_path: Path
    selected: str | None = None
    message: str = ""
    message_time: float = 0.0
    anim: float = 0.0
    recorded: bool = False
    finished: str | None = None              # "menu" / "retry" — що натиснули після кінця
    buttons: list[Button] = field(default_factory=list)

    # ---- координати ---------------------------------------------------
    def cell_at(self, pos: tuple[int, int]) -> tuple[int, int] | None:
        x = (pos[0] - FIELD_X) // CELL_W
        y = (pos[1] - FIELD_Y) // CELL_H
        return (x, y) if (x, y) in self.game.board else None

    @staticmethod
    def cell_rect(x: int, y: int) -> pygame.Rect:
        return pygame.Rect(FIELD_X + x * CELL_W, FIELD_Y + y * CELL_H, CELL_W, CELL_H)

    def card_rects(self) -> list[tuple[str, pygame.Rect]]:
        keys = [*self.game.level.plants, SHOVEL]
        return [(key, pygame.Rect(96 + i * 74, 10, 66, 92)) for i, key in enumerate(keys)]

    def sun_pos(self, sun: Sun) -> tuple[float, float]:
        rect = self.cell_rect(sun.col, sun.y)
        x, y = float(rect.centerx), float(rect.centery + 8)
        if sun.falling and sun.age < 1.4:
            y = FIELD_Y - 30 + (y - FIELD_Y + 30) * (sun.age / 1.4)
        elif not sun.falling and sun.age < 0.5:
            y -= math.sin(sun.age / 0.5 * math.pi) * 30
            x += sun.age * 40
        elif not sun.falling:
            x += 20
        return x, y

    # ---- дії -----------------------------------------------------------
    def say(self, msg: str) -> None:
        self.message, self.message_time = msg, 3.0

    def act(self, action: Callable[[], object]) -> None:
        try:
            action()
        except GameError as error:
            self.say(str(error))

    def use_at_cursor(self) -> None:
        if self.selected == SHOVEL:
            self.act(self.game.dig)
            self.selected = None
        elif self.selected is not None:
            key = self.selected
            self.act(lambda: self.game.plant(key))
            if self.game.plant_at(*self.game.cursor) is not None:
                self.selected = None

    def click(self, pos: tuple[int, int], button: int) -> None:
        if self.game.is_over:
            for b in self.buttons:
                if b.rect.collidepoint(pos):
                    b.action()
            return
        if button == 3:
            self.selected = None
            return
        for sun in self.game.suns:                     # спершу — сонце
            sx, sy = self.sun_pos(sun)
            if math.dist(pos, (sx, sy)) < 30:
                self.act(lambda: self.game.move_cursor_to(sun.col, sun.y))
                return
        for key, rect in self.card_rects():
            if rect.collidepoint(pos):
                self.selected = None if self.selected == key else key
                return
        cell = self.cell_at(pos)
        if cell is not None:
            self.act(lambda: self.game.move_cursor_to(*cell))
            self.use_at_cursor()

    def key(self, key: int) -> None:
        if self.game.is_over:
            return
        if key in KEY_TO_DIR:
            self.act(lambda: self.game.move_cursor(*KEY_TO_DIR[key]))
        elif key == pygame.K_SPACE or key == pygame.K_RETURN:
            self.use_at_cursor()
        elif key == pygame.K_x:
            self.act(self.game.dig)
        elif key == pygame.K_p:
            self.say("Пауза" if self.game.toggle_pause() else "Гру продовжено")
        elif key == pygame.K_k:
            self.act(lambda: save_game(self.game, self.save_path))
            self.say("Гру збережено")
        elif key == pygame.K_l:
            try:
                self.game = load_game(self.save_path)
                self.say("Збереження завантажено")
            except GameError as error:
                self.say(str(error))
        else:
            name = pygame.key.name(key)
            if name in self.game.level.plants:
                self.selected = name
                self.use_at_cursor()

    def update(self, dt: float) -> None:
        self.anim += dt
        self.message_time = max(0.0, self.message_time - dt)
        self.game.tick(dt)
        if self.game.is_over and not self.recorded:
            self.recorded = True
            save_record(self.records_path, record_from_game(self.game, self.player))

    # ---- малювання ---------------------------------------------------
    def draw(self, s: pygame.Surface) -> None:
        g, t = self.game, self.anim
        s.fill(WOOD_DARK)
        self._draw_house(s)
        self._draw_lawn(s)
        self._draw_hover(s)

        for y in range(g.rows):  # малюємо ряд за рядом, щоб нижні перекривали верхні
            for (px, py), plant in g.plants.items():
                if py == y:
                    r = self.cell_rect(px, py)
                    PLANT_PAINTERS.get(plant.symbol, draw_peashooter)(s, r.centerx - 4, r.bottom - 12, t, plant, 1.0)
            for z in sorted((z for z in g.zombies if z.y == y), key=lambda z: -z.x):
                eating = g.plant_at(z.col, z.y) is not None
                draw_zombie(s, FIELD_X + (z.x + 0.5) * CELL_W, FIELD_Y + (y + 1) * CELL_H - 6, t, z, 0.8,
                            eating=eating)
            for pea in g.peas:
                if pea.y == y:
                    draw_pea(s, FIELD_X + pea.x * CELL_W, FIELD_Y + y * CELL_H + 40)

        cur = self.cell_rect(*g.cursor)
        pygame.draw.rect(s, (255, 235, 80), cur.inflate(-6, -6), 3, border_radius=8)

        for sun in g.suns:
            if sun.time_left > 2 or int(t * 8) % 2 == 0:
                draw_sun(s, *self.sun_pos(sun), t)

        self._draw_top_bar(s)
        self._draw_bottom(s)
        if g.paused:
            self._overlay(s, "ПАУЗА", "натисни P, щоб продовжити")
        if g.is_over:
            self._draw_end(s)

    def _draw_house(self, s: pygame.Surface) -> None:
        h = self.game.rows * CELL_H
        pygame.draw.rect(s, (170, 160, 150), (0, FIELD_Y, FIELD_X, h))
        for i in range(0, h, 24):
            pygame.draw.line(s, (140, 130, 120), (0, FIELD_Y + i), (FIELD_X, FIELD_Y + i), 2)
        for y in range(self.game.rows):
            post = FIELD_Y + y * CELL_H
            pygame.draw.rect(s, (235, 235, 225), (FIELD_X - 18, post + 10, 10, CELL_H - 20), border_radius=3)
        text(s, "дім", (FIELD_X / 2 - 8, FIELD_Y + h / 2), 18, center=True)

    def _draw_lawn(self, s: pygame.Surface) -> None:
        for (x, y), tile in self.game.board.cells():
            r = self.cell_rect(x, y)
            pygame.draw.rect(s, GRASS_A if (x + y) % 2 == 0 else GRASS_B, r)
            if tile.symbol == "#":
                pts = [(r.x + 18, r.bottom - 18), (r.x + 26, r.y + 40), (r.centerx, r.y + 30),
                       (r.right - 20, r.y + 44), (r.right - 14, r.bottom - 18)]
                pygame.draw.polygon(s, (130, 130, 135), pts)
                pygame.draw.polygon(s, (85, 85, 90), pts, 3)
            elif tile.symbol == "+":
                stone = pygame.Rect(r.centerx - 20, r.y + 26, 40, 54)
                pygame.draw.rect(s, (150, 150, 160), stone, border_top_left_radius=20, border_top_right_radius=20)
                pygame.draw.rect(s, (90, 90, 100), stone, 3, border_top_left_radius=20, border_top_right_radius=20)
                pygame.draw.line(s, (90, 90, 100), (r.centerx, r.y + 38), (r.centerx, r.y + 64), 4)
                pygame.draw.line(s, (90, 90, 100), (r.centerx - 9, r.y + 47), (r.centerx + 9, r.y + 47), 4)
                pygame.draw.ellipse(s, (110, 80, 50), (r.centerx - 28, r.bottom - 22, 56, 12))
        pygame.draw.rect(s, (60, 110, 40), (FIELD_X, FIELD_Y, self.game.cols * CELL_W, self.game.rows * CELL_H), 3)

    def _draw_hover(self, s: pygame.Surface) -> None:
        cell = self.cell_at(pygame.mouse.get_pos())
        if cell is None or self.game.is_over:
            return
        r = self.cell_rect(*cell)
        shade = pygame.Surface(r.size, pygame.SRCALPHA)
        shade.fill((255, 255, 255, 45))
        s.blit(shade, r)
        key = self.selected
        if key in PLANT_PAINTERS or (key in Plant.registry):
            ghost = pygame.Surface((CELL_W, CELL_H), pygame.SRCALPHA)
            symbol = Plant.registry[key].symbol if key in Plant.registry else ""
            PLANT_PAINTERS.get(symbol, draw_peashooter)(ghost, CELL_W / 2 - 4, CELL_H - 12, self.anim, None, 1.0)
            ghost.set_alpha(120)
            s.blit(ghost, r)

    def _draw_top_bar(self, s: pygame.Surface) -> None:
        g = self.game
        pygame.draw.rect(s, WOOD, (0, 0, s.get_width(), FIELD_Y - 8))
        pygame.draw.rect(s, WOOD_DARK, (0, FIELD_Y - 12, s.get_width(), 6))
        bank = pygame.Rect(10, 10, 76, 92)
        pygame.draw.rect(s, (90, 60, 30), bank, border_radius=8)
        draw_sun(s, bank.centerx, bank.y + 32, self.anim, 0.8)
        pygame.draw.rect(s, (245, 235, 200), (bank.x + 8, bank.y + 62, 60, 24), border_radius=6)
        text(s, str(g.sun), (bank.centerx, bank.y + 74), 20, color=DARK, bold=True, center=True, shadow=False)

        for key, rect in self.card_rects():
            selected = key == self.selected
            pygame.draw.rect(s, (238, 228, 178), rect, border_radius=7)
            pygame.draw.rect(s, (255, 230, 60) if selected else (120, 90, 40), rect, 4 if selected else 2,
                             border_radius=7)
            if key == SHOVEL:
                draw_shovel(s, rect.centerx + 4, rect.y + 62, 1.0)
                text(s, "X", (rect.x + 6, rect.y + 3), 14, color=DARK, shadow=False)
                continue
            cls = Plant.registry[key]
            PLANT_PAINTERS[cls.symbol](s, rect.centerx - 4, rect.y + 66, self.anim, None, 0.62)
            text(s, str(cls.cost), (rect.centerx, rect.bottom - 13), 16, color=DARK, bold=True, center=True,
                 shadow=False)
            text(s, key, (rect.x + 6, rect.y + 3), 14, color=DARK, shadow=False)
            left = g.recharge_left(key)
            if left > 0 or g.sun < cls.cost:
                part = left / cls.recharge if left > 0 else 1.0
                veil = pygame.Surface((rect.w, int(rect.h * part)), pygame.SRCALPHA)
                veil.fill((0, 0, 0, 130))
                s.blit(veil, rect.topleft)

        # хвилі
        x0 = s.get_width() - 250
        text(s, g.level.name, (x0, 12), 20, bold=True)
        bar = pygame.Rect(x0, 46, 220, 18)
        pygame.draw.rect(s, (60, 40, 20), bar, border_radius=9)
        pygame.draw.rect(s, (200, 60, 40), (bar.x, bar.y, int(bar.w * g.progress), bar.h), border_radius=9)
        pygame.draw.rect(s, (30, 20, 10), bar, 2, border_radius=9)
        text(s, f"Зомбі: {g.zombies_left}   Вбито: {g.killed}", (x0, 70), 16)
        minutes, seconds = divmod(int(g.time), 60)
        text(s, f"Час {minutes:02d}:{seconds:02d}   Очки {g.score}", (x0, 90), 16)

    def _draw_bottom(self, s: pygame.Surface) -> None:
        y = FIELD_Y + self.game.rows * CELL_H + 10
        if self.message_time > 0:
            text(s, self.message, (FIELD_X, y), 20, color=(255, 230, 120), bold=True)
        else:
            text(s, "ЛКМ — садити / збирати сонце    ПКМ — скасувати    P — пауза    K/L — зберегти/завантажити"
                    "    Esc — меню", (FIELD_X, y + 2), 15, color=(230, 220, 190))

    def _overlay(self, s: pygame.Surface, title: str, subtitle: str) -> None:
        veil = pygame.Surface(s.get_size(), pygame.SRCALPHA)
        veil.fill((0, 0, 0, 140))
        s.blit(veil, (0, 0))
        text(s, title, (s.get_width() / 2, s.get_height() / 2 - 60), 52, bold=True, center=True)
        text(s, subtitle, (s.get_width() / 2, s.get_height() / 2 + 4), 24, center=True)

    def _draw_end(self, s: pygame.Surface) -> None:
        g = self.game
        title = "ПЕРЕМОГА!" if g.won else "ЗОМБІ З'ЇЛИ ТВІЙ МОЗОК!"
        self._overlay(s, title, f"Вбито зомбі: {g.killed}    Очки: {g.score}    Час: {g.time:.0f} с")
        cx, cy = s.get_width() // 2, s.get_height() // 2
        best = top_records(load_records(self.records_path), g.level.name, 3)
        for i, rec in enumerate(best):
            text(s, f"{i + 1}. {rec.player} — {rec.score}", (cx, cy + 40 + i * 24), 18, center=True)
        self.buttons = [
            Button(pygame.Rect(cx - 210, cy + 120, 190, 54), "Ще раз", lambda: setattr(self, "finished", "retry")),
            Button(pygame.Rect(cx + 20, cy + 120, 190, 54), "Меню", lambda: setattr(self, "finished", "menu")),
        ]
        mouse = pygame.mouse.get_pos()
        for b in self.buttons:
            b.draw(s, b.rect.collidepoint(mouse))


# ======================================================================
#  Меню
# ======================================================================
@dataclass
class MenuScreen:
    levels: list[Path]
    records_path: Path
    player: str = "Гравець"
    chosen: Path | None = None
    quit: bool = False
    error: str = ""
    anim: float = 0.0

    def buttons(self, s: pygame.Surface) -> list[Button]:
        cx = s.get_width() // 2
        result = []
        for i, path in enumerate(self.levels):
            try:
                title = load_level(path).name
            except LevelError:
                title = f"{path.name} (битий)"
            result.append(Button(pygame.Rect(cx - 170, 300 + i * 70, 340, 56), f"{i + 1}. {title}",
                                 functools.partial(setattr, self, "chosen", path)))
        result.append(Button(pygame.Rect(cx - 170, 300 + len(self.levels) * 70 + 10, 340, 50), "Вихід",
                             functools.partial(setattr, self, "quit", True)))
        return result

    def draw(self, s: pygame.Surface) -> None:
        w, h = s.get_size()
        for y in range(0, h, CELL_H // 2):
            for x in range(0, w, CELL_W // 2):
                pygame.draw.rect(s, GRASS_A if (x // (CELL_W // 2) + y // (CELL_H // 2)) % 2 else GRASS_B,
                                 (x, y, CELL_W // 2, CELL_H // 2))
        text(s, "PvZ-lite", (w / 2, 90), 82, bold=True, center=True)
        text(s, "рослини проти зомбі", (w / 2, 150), 26, center=True)
        draw_peashooter(s, 140, 300, self.anim, None, 1.8)
        draw_sunflower(s, 230, 420, self.anim, None, 1.3)
        draw_zombie(s, w - 150, 420, self.anim, None, 1.6)

        box = pygame.Rect(w / 2 - 170, 200, 340, 44)
        pygame.draw.rect(s, (245, 240, 220), box, border_radius=8)
        pygame.draw.rect(s, WOOD_DARK, box, 3, border_radius=8)
        caret = "|" if int(self.anim * 2) % 2 == 0 else ""
        text(s, f"Імʼя: {self.player}{caret}", (box.x + 12, box.y + 8), 22, color=DARK, shadow=False)
        text(s, "(друкуй, щоб змінити імʼя)", (w / 2, 258), 15, center=True)

        mouse = pygame.mouse.get_pos()
        records = load_records(self.records_path)
        for b in self.buttons(s):
            b.draw(s, b.rect.collidepoint(mouse))
        for i, path in enumerate(self.levels):
            try:
                best = top_records(records, load_level(path).name, 1)
            except LevelError:
                best = []
            if best:
                text(s, f"рекорд: {best[0].player} {best[0].score}", (w / 2 + 185, 318 + i * 70), 16)
        if self.error:
            text(s, self.error, (w / 2, h - 30), 18, color=(255, 200, 200), center=True)

    def event(self, e: pygame.event.Event, s: pygame.Surface) -> None:
        if e.type == pygame.MOUSEBUTTONDOWN and e.button == 1:
            for b in self.buttons(s):
                if b.rect.collidepoint(e.pos):
                    b.action()
        elif e.type == pygame.TEXTINPUT and len(self.player) < 16 and e.text not in ";":
            if self.player == "Гравець":
                self.player = ""
            self.player += e.text
        elif e.type == pygame.KEYDOWN:
            if e.key == pygame.K_BACKSPACE:
                self.player = self.player[:-1]
            elif e.key == pygame.K_ESCAPE:
                self.quit = True


# ======================================================================
#  Запуск
# ======================================================================
def run_gui(levels_index: Path, records_path: Path, save_path: Path) -> int:
    levels = load_index(levels_index)
    pygame.init()
    pygame.display.set_caption("PvZ-lite")
    probe = load_level(levels[0])
    size = (FIELD_X + probe.cols * CELL_W + RIGHT_MARGIN, FIELD_Y + probe.rows * CELL_H + BOTTOM_MARGIN)
    screen = pygame.display.set_mode(size)
    clock = pygame.time.Clock()
    pygame.key.start_text_input()

    menu = MenuScreen(levels, records_path)
    playing: GameScreen | None = None
    try:
        while True:
            dt = min(clock.tick(FPS) / 1000, 0.1)
            for e in pygame.event.get():
                if e.type == pygame.QUIT:
                    return 0
                if playing is None:
                    menu.event(e, screen)
                elif e.type == pygame.MOUSEBUTTONDOWN:
                    playing.click(e.pos, e.button)
                elif e.type == pygame.KEYDOWN:
                    if e.key == pygame.K_ESCAPE:
                        playing = None
                    else:
                        playing.key(e.key)

            if playing is None:
                if menu.quit:
                    return 0
                if menu.chosen is not None:
                    try:
                        level = load_level(menu.chosen)
                        playing = GameScreen(Game(level), menu.player or "Гравець", save_path, records_path)
                        pygame.key.stop_text_input()
                        menu.error = ""
                    except LevelError as error:
                        menu.error = str(error)
                    menu.chosen = None
                else:
                    pygame.key.start_text_input()
                menu.anim += dt
                menu.draw(screen)
            else:
                playing.update(dt)
                playing.draw(screen)
                if playing.finished == "retry":
                    again = load_level(_source_path(levels, playing.game.level))
                    playing = GameScreen(Game(again), playing.player, save_path, records_path)
                elif playing.finished == "menu":
                    playing = None
            pygame.display.flip()
    finally:
        pygame.quit()


def _source_path(levels: list[Path], level: Level) -> Path:
    """Шлях до файлу рівня за його іменем файлу (для кнопки «Ще раз»)."""
    return next((p for p in levels if p.name == level.source), levels[0])
