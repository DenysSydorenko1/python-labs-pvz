"""Декоратори для методів гри: логування дій, перевірка стану, вимір часу."""

from __future__ import annotations

import functools
import time
from typing import Callable, Concatenate, ParamSpec, Protocol, TypeVar

from .exceptions import GameOverError

P = ParamSpec("P")
R = TypeVar("R")


class _HasLog(Protocol):
    @property
    def is_over(self) -> bool: ...

    def add_log(self, text: str) -> None: ...


S = TypeVar("S", bound=_HasLog)


def logged(func: Callable[Concatenate[S, P], R]) -> Callable[Concatenate[S, P], R]:
    """Записує кожен виклик методу (хід гравця) у журнал гри."""

    @functools.wraps(func)
    def wrapper(self: S, /, *args: P.args, **kwargs: P.kwargs) -> R:
        result = func(self, *args, **kwargs)
        shown = ", ".join([repr(a) for a in args] + [f"{k}={v!r}" for k, v in kwargs.items()])
        self.add_log(f"{func.__name__}({shown})")
        return result

    return wrapper


def require_running(func: Callable[Concatenate[S, P], R]) -> Callable[Concatenate[S, P], R]:
    """Не дає виконати дію, якщо гру вже завершено."""

    @functools.wraps(func)
    def wrapper(self: S, /, *args: P.args, **kwargs: P.kwargs) -> R:
        if self.is_over:
            raise GameOverError("Гру вже завершено")
        return func(self, *args, **kwargs)

    return wrapper


# Остання тривалість виклику кожної обгорнутої функції, мс: {"Game.tick": 0.12, ...}
TIMINGS: dict[str, float] = {}


def timed(func: Callable[P, R]) -> Callable[P, R]:
    """Вимірює, скільки мілісекунд виконувалася функція (зберігає в TIMINGS)."""

    @functools.wraps(func)
    def wrapper(*args: P.args, **kwargs: P.kwargs) -> R:
        start = time.perf_counter()
        try:
            return func(*args, **kwargs)
        finally:
            TIMINGS[func.__qualname__] = (time.perf_counter() - start) * 1000

    return wrapper
