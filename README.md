# PvZ-lite — tower defense на сітці 5×9 (Python, pygame + консоль)

Зомбі сунуть рядами справа наліво. Гравець курсором висаджує рослини:
горохострели атакують свій ряд, соняшники дають сонце (валюту), горіхи тримають удар.
Поразка — зомбі дійшов до лівого краю. Перемога — відбито всі хвилі.

## Відео

[![Відео гри PvZ-lite](https://img.youtube.com/vi/35WXQwKYKYQ/hqdefault.jpg)](https://youtu.be/35WXQwKYKYQ)

▶ https://youtu.be/35WXQwKYKYQ

Є дві версії на одному рушії:
- **графічна** (pygame, за замовчуванням) — вікно з лужайкою, анімованими рослинами й зомбі, керування мишею;
- **консольна** — `python main.py --console` (поле текстом, керування клавішами).

Найпростіше — двічі клацнути **`Грати.bat`** (сам поставить pygame, якщо його немає).

## Запуск у VS Code

1. `File → Open Folder…` → відкрити цю папку (`pvz_lite`).
2. Потрібен **Python 3.10+** (перевірити: `python --version` у терміналі).
3. Запуск гри (у вбудованому терміналі VS Code: Terminal → New Terminal):
   ```
   pip install pygame
   python main.py
   ```
   або `python -m pvz`. Консольна версія: `python main.py --console`
   (одразу рівень: `python main.py --console levels/level2.txt`).
4. Тести і перевірка типів:
   ```
   pip install -r requirements.txt
   python -m pytest
   python -m mypy
   ```

> Консольна версія читає клавіші без Enter, тому запускай її саме в терміналі (не в Debug Console).

## Керування (графічна версія)

| Дія | Як |
|---|---|
| обрати рослину | клік по картці зверху або клавіші 1–4 |
| посадити | клік по клітинці |
| зібрати сонце | клік по сонцю |
| лопата | картка з лопатою або X |
| скасувати вибір | права кнопка миші |
| курсор з клавіатури | WASD / стрілки, Пробіл — посадити обрану рослину |
| пауза / зберегти / завантажити | P / K / L |
| у меню | Esc |

## Керування (консольна версія)

| Клавіша | Дія |
|---|---|
| WASD / стрілки | рух курсора (працює й українська розкладка: Ц Ф І В) |
| 1 / 2 / 3 / 4 | посадити горохострел / соняшник / горіх / двострел |
| X | лопата — викопати рослину |
| навести курсор на `*` | зібрати сонце (+25) |
| P | пауза |
| K / L | зберегти / завантажити гру (`data/save.dat`) |
| F | налагоджувальна інформація |
| Q | вийти в меню |

Позначення: `P R S W` — рослини, `Z C B F` — зомбі (звичайний, з конусом, з відром, швидкий),
`*` — сонце, `o` — горошина, `#` `+` — камінь/могила (садити не можна), `<` праворуч — у ряду є зомбі.

## Структура

```
pvz_lite/
├── main.py              точка входу
├── pvz/                 пакет гри
│   ├── __init__.py  __main__.py
│   ├── exceptions.py    власні винятки
│   ├── tiles.py         клітинки поля (Tile → Grass, Stone, Grave)
│   ├── entities.py      Entity → рослини, зомбі, горошини, сонце + міксини
│   ├── board.py         поле-матриця з протоколом послідовності
│   ├── level.py         розбір файлів рівнів, генератори хвиль
│   ├── engine.py        рушій (Game) — нічого не друкує
│   ├── decorators.py    @logged, @require_running, @timed
│   ├── storage.py       рекорди (txt) і збереження (pickle)
│   ├── render.py        консольний вивід
│   ├── gui.py           графічний вивід (pygame) — той самий рушій
│   ├── keyboard.py      читання клавіш (Windows/Linux)
│   └── app.py           меню та ігровий цикл
├── levels/              index.txt + level1..3.txt
├── tests/               pytest: рушій, рівні, сутності
└── data/                створюється автоматично: records.txt, save.dat
```

Формат рівня описано на початку `pvz/level.py`. Свій рівень: створити `levels/levelN.txt`
і дописати його імʼя в `levels/index.txt`.

## Де що з вимог (для захисту)

### Лаба 1 — основи
| Вимога | Де |
|---|---|
| Поле на екрані | `render.py` → `ConsoleRenderer.render_field` |
| Зчитати клавішу | `keyboard.py` → `KeyReader.read_all` |
| Перемістити гравця (курсор) | `engine.py` → `Game.move_cursor` |
| Перевірити клітинку | `Game._react_cursor` (сонце збирається), `Game.plant` (камінь, зайнято), край поля — хід не виконується |
| Ігровий цикл | `app.py` → `run_game`: клавіші → дія → `tick` → малювання, поки не виграш/програш |
| Власні функції | `main`, `run_game`, `choose_level`, `play_level`, … |
| Додатково | `str/int/float/bool/None` скрізь; `elif/else`, `and/or/not`; `1 <= number <= len(levels)` (`choose_level`); `for`, `while`, `range`, `continue`, `break`, **`while … else`** (`run_game`); keyword-only `*` (`Game.__init__`), positional-only `/` (`decorators.py`); `lambda` (`app.py`, `storage.top_records`); вбудовані `min, max, any, sum, sorted, enumerate, zip, isinstance`; вкладені функції (`run_game`); **`global`** (`toggle_debug`), **`nonlocal`** (`do_load`, `do_quit`) |

### Лаба 2 — структури даних і файли
| Вимога | Де |
|---|---|
| Поле — список списків | `Board._tiles`, доступ `board[y][x]` |
| Словник елементів | `Tile.registry`, `TILE_INFO` (символ → властивості), `Plant.registry` |
| Кортежі напрямків | `app.KEY_TO_DIR` (клавіша → `(dx, dy)`), координати `(x, y)` |
| Рівень з текстового файлу | `level.load_level`, `levels/*.txt` |
| Збереження результату в текстовий файл | `storage.save_record` → `data/records.txt` |
| Рядкові методи, f-рядки | `parse_level` (`split`, `strip`, `partition`, `replace`), `Record.to_line` (`join`), вивід |
| Додатково | спискові включення (`Board.from_strings`, `_cleanup`), словникові (`_cleanup`, `handlers`), зрізи (`board[1:]`, `top_records`), `enumerate`, `zip` (`keyboard.LAYOUT`), розпакування `x, y = pos`, `*args/**kwargs` (декоратори), `get` зі значенням за замовчуванням, кілька рівнів + файл-індекс, **pickle** (`save_game/load_game`) |

### Лаба 3 — ООП
| Вимога | Де |
|---|---|
| Класи головних сутностей | `Game`, `Board`, `Level`, `Tile`, `Entity`, `Plant`, `Zombie`, … |
| Базовий клас і спадкування | `Entity.update / on_cursor` перевизначаються в `Shooter`, `Producer`, `Zombie`, `Pea`, `Sun` — рушій не перевіряє типи |
| Системні методи | `__init__`, `__str__`, `__repr__`, `__eq__`, `__hash__` (`Tile`), `__lt__` (`Zombie`), `__len__/__getitem__/__iter__/__contains__` (`Board`) |
| Двіжок окремо від виводу | `engine.py` нічого не друкує; вивід — `render.py` (консоль) **або** `gui.py` (графіка) — рушій не змінювався, консоль замінено на графіку |
| Додатково | `_protected` атрибути; `@property` (`is_alive`, `is_over`, `won`, `progress`) і **setter з перевіркою** (`Entity.hp`); міксини `Movable, Shooter, Producer, Dangerous, Collectable` + `super()` і MRO (тест `test_mro_of_mixins`); атрибути класу-лічильники (`Zombie.total_created`), `@classmethod` (`Zombie.create`, `Tile.from_symbol`), `@staticmethod` (`Zombie.kinds`), реєстр через `__init_subclass__` |

### Лаба 4 — просунуті можливості
| Вимога | Де |
|---|---|
| Пакет із модулів | `pvz/` з `__init__.py`, запуск `main.py` або `python -m pvz` |
| Власні винятки | `exceptions.py` (`LevelError`, `InvalidMoveError`, `NotEnoughSunError`, …) |
| try / except / finally, raise … from … | `level.load_level`, `storage.load_game`, `app.main` (`finally`), `decorators.timed` |
| Анотації типів | усі публічні функції; `python -m mypy` (strict) — без помилок |
| Тести pytest | `tests/` — рух, зіткнення, висадка, виграш/програш, рівні, збереження (67 тестів) |
| Додатково | протокол послідовності зі зрізами (`Board`); генератори `yield` (`Board.cells`, `Game.entities_at`, `level.parse_waves`, `expand_token`), генераторні вирази; замикання — фабрики обробників клавіш (`make_move`, `make_plant`); декоратори (`@logged` — журнал ходів, `@require_running` — перевірка стану, `@timed` — вимір часу); контекстні менеджери (`KeyReader`, `storage.atomic_write`, `with open`); параметризація і фікстури в тестах |
