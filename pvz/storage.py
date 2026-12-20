"""Збереження: рекорди у текстовий файл, стан гри — у двійковий (pickle)."""

from __future__ import annotations

import os
import pickle
from contextlib import contextmanager
from pathlib import Path
from typing import BinaryIO, Iterator, NamedTuple

from .engine import Game
from .exceptions import SaveError


class Record(NamedTuple):
    level: str
    player: str
    won: bool
    seconds: float
    kills: int
    score: int

    def to_line(self) -> str:
        return ";".join([self.level, self.player, str(int(self.won)),
                         f"{self.seconds:.1f}", str(self.kills), str(self.score)])

    @classmethod
    def from_line(cls, line: str) -> Record:
        level, player, won, seconds, kills, score = line.strip().split(";")
        return cls(level, player, won == "1", float(seconds), int(kills), int(score))


@contextmanager
def atomic_write(path: Path) -> Iterator[BinaryIO]:
    """Пише у тимчасовий файл, а потім підміняє ним справжній — старе збереження не зіпсується."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    file = open(tmp, "wb")
    try:
        yield file
        file.close()
        os.replace(tmp, path)
    finally:
        file.close()
        if tmp.exists():
            tmp.unlink()


# ---- рекорди ---------------------------------------------------------
def record_from_game(game: Game, player: str) -> Record:
    return Record(game.level.name, player.replace(";", ","), game.won,
                  round(game.time, 1), game.killed, game.score)


def save_record(path: Path, record: Record) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a", encoding="utf-8") as file:
        file.write(record.to_line() + "\n")


def load_records(path: Path) -> list[Record]:
    if not path.exists():
        return []
    records: list[Record] = []
    with open(path, encoding="utf-8") as file:
        for line in file:
            if not line.strip():
                continue
            try:
                records.append(Record.from_line(line))
            except ValueError:
                continue  # битий рядок просто пропускаємо
    return records


def top_records(records: list[Record], level: str | None = None, n: int = 5) -> list[Record]:
    chosen = [r for r in records if level is None or r.level == level]
    return sorted(chosen, key=lambda r: (-r.score, r.seconds))[:n]


# ---- збереження партії ------------------------------------------------
def save_game(game: Game, path: Path) -> None:
    try:
        with atomic_write(path) as file:
            pickle.dump(game, file)
    except (OSError, pickle.PicklingError) as error:
        raise SaveError(f"Не вдалося зберегти гру: {error}") from error


def load_game(path: Path) -> Game:
    try:
        with open(path, "rb") as file:
            game = pickle.load(file)
    except FileNotFoundError as error:
        raise SaveError("Збереження ще немає (натисни K, щоб зберегти)") from error
    except (OSError, pickle.UnpicklingError, EOFError, AttributeError) as error:
        raise SaveError(f"Файл збереження пошкоджено: {error}") from error
    if not isinstance(game, Game):
        raise SaveError("У файлі збереження не гра")
    return game
