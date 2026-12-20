"""Тести сутностей: властивості, спадкування, реєстри, рекорди."""

from pathlib import Path

import pytest

from pvz.entities import (
    BucketZombie, Entity, Movable, Peashooter, Plant, Shooter, Sunflower, WallNut, Zombie,
)
from pvz.storage import Record, load_records, save_record, top_records


def test_hp_setter_clamps() -> None:
    nut = WallNut(0, 0)
    nut.hp = -50
    assert nut.hp == 0 and not nut.is_alive
    nut.hp = 10**9
    assert nut.hp == WallNut.max_hp


@pytest.mark.parametrize("bad", ["100", None, True])
def test_hp_setter_rejects_non_numbers(bad: object) -> None:
    with pytest.raises(TypeError):
        WallNut(0, 0).hp = bad  # type: ignore[assignment]


def test_negative_damage() -> None:
    with pytest.raises(ValueError):
        Zombie(1, 0).take_damage(-5)


def test_mro_of_mixins() -> None:
    assert Peashooter.__mro__[:4] == (Peashooter, Shooter, Plant, Entity)
    assert issubclass(Zombie, Movable)


def test_plant_registry() -> None:
    assert Plant.registry["1"] is Peashooter
    assert Plant.registry["2"] is Sunflower


def test_zombie_registry_and_counter() -> None:
    before = Zombie.total_created
    zombie = Zombie.create("B", 5, 0)
    assert isinstance(zombie, BucketZombie)
    assert Zombie.total_created == before + 1
    assert "Z" in Zombie.kinds()


def test_zombies_sorted_by_position() -> None:
    near, far = Zombie(1.0, 0), Zombie(6.0, 0)
    assert near < far
    assert min([far, near]) is near


def test_repr_and_str() -> None:
    zombie = Zombie(2.5, 1)
    assert str(zombie) == "Z"
    assert repr(zombie) == "Zombie(x=2.50, y=1, hp=200)"


def test_records_roundtrip(tmp_path: Path) -> None:
    path = tmp_path / "records.txt"
    save_record(path, Record("Галявина", "Денис", True, 150.0, 12, 320))
    save_record(path, Record("Галявина", "Інший", False, 60.0, 3, 30))
    path.write_text(path.read_text(encoding="utf-8") + "битий рядок\n", encoding="utf-8")
    records = load_records(path)
    assert len(records) == 2
    assert top_records(records, "Галявина")[0].player == "Денис"
