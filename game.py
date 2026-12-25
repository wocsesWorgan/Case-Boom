"""Логика игры без интерфейса. Все монеты игровые."""
import random

# название, цвет, во сколько раз цена предмета от цены кейса
RARITY = [
    ("Обычный", (0.45, 0.55, 0.65, 1), 0.2),
    ("Редкий", (0.25, 0.45, 0.95, 1), 0.6),
    ("Эпический", (0.6, 0.3, 0.9, 1), 2),
    ("Легендарный", (0.95, 0.65, 0.1, 1), 9),
    ("Мифический", (0.9, 0.2, 0.25, 1), 40),
]
# редкость 8 предметов каждого кейса по порядку
SLOTS = [0, 0, 0, 1, 1, 2, 3, 4]
ODDS = [
    [62, 27, 8, 2.7, 0.3],
    [68, 22, 7, 2.5, 0.5],
    [55, 33, 9, 2.7, 0.3],
    [73, 19, 5, 2.5, 0.5],
]

# название кейса | значок | цена | 8 предметов "имя:код картинки"
RAW = """
Мусорный|1f5d1|100|Яблочный огрызок:1f34e,Старый носок:1f9e6,Ржавый гвоздь:1f529,Банановая кожура:1f34c,Дырявый зонт:2602,Старый телефон:1f4de,Мешок монет:1f4b0,Золотое ведро:1faa3
Фруктовый|1f353|150|Груша:1f350,Лимон:1f34b,Вишня:1f352,Арбуз:1f349,Манго:1f96d,Ананас:1f34d,Волшебный персик:1f351,Звёздный виноград:1f347
Фастфуд|1f354|220|Картошка фри:1f35f,Хот-дог:1f32d,Попкорн:1f37f,Пицца:1f355,Тако:1f32e,Бургер:1f354,Суши-сет:1f363,Королевский торт:1f382
Питомцы|1f436|300|Мышонок:1f42d,Хомяк:1f439,Кролик:1f430,Котик:1f431,Пёсик:1f436,Лиса:1f98a,Панда:1f43c,Единорог:1f984
Океан|1f30a|450|Ракушка:1f41a,Краб:1f980,Рыбка:1f41f,Осьминог:1f419,Дельфин:1f42c,Акула:1f988,Кит:1f433,Трезубец:1f531
Джунгли|1f334|600|Лист:1f343,Лягушка:1f438,Обезьяна:1f435,Попугай:1f99c,Крокодил:1f40a,Тигр:1f42f,Лев:1f981,Древний идол:1f5ff
Спорт|26bd|800|Теннисный мяч:1f3be,Футбольный мяч:26bd,Баскетбол:1f3c0,Боксёрская перчатка:1f94a,Скейтборд:1f6f9,Бронзовая медаль:1f949,Золотая медаль:1f947,Кубок чемпиона:1f3c6
Музыка|1f3b8|1100|Нота:1f3b5,Колокольчик:1f514,Барабан:1f941,Труба:1f3ba,Скрипка:1f3bb,Гитара:1f3b8,Саксофон:1f3b7,Золотой микрофон:1f3a4
Инструменты|1f527|1500|Гайка:1f529,Молоток:1f528,Ключ:1f527,Пила:1fa9a,Топор:1fa93,Кирка:26cf,Магнит:1f9f2,Ящик мастера:1f9f0
Транспорт|1f697|2000|Самокат:1f6f4,Велосипед:1f6b2,Мотоцикл:1f3cd,Такси:1f695,Гоночный болид:1f3ce,Вертолёт:1f681,Самолёт:2708,Ракета:1f680
Арсенал|1f5e1|2800|Бумеранг:1fa83,Рогатый шлем:26d1,Лук:1f3f9,Кинжал:1f5e1,Щит:1f6e1,Скрещённые мечи:2694,Волшебная палочка:1fa84,Корона воина:1f451
Магия|1f52e|3800|Свеча:1f56f,Свиток:1f4dc,Зелье:1f9ea,Книга чар:1f4d5,Шляпа мага:1f3a9,Маг:1f9d9,Шар судьбы:1f52e,Джинн:1f9de
Хэллоуин|1f383|5000|Паутина:1f578,Паук:1f577,Летучая мышь:1f987,Призрак:1f47b,Череп:1f480,Зомби:1f9df,Вампир:1f9db,Тыквенный король:1f383
Зимний|2744|6500|Снежинка:2744,Варежки:1f9e4,Шарф:1f9e3,Снеговик:26c4,Пингвин:1f427,Подарок:1f381,Ёлка:1f384,Дед Мороз:1f385
Сокровища|1f48e|8500|Старая монета:1fa99,Карта:1f5fa,Старый ключ:1f5dd,Компас:1f9ed,Кольцо:1f48d,Корона:1f451,Алмаз:1f48e,Замок:1f3f0
Технологии|1f4bb|11000|Батарейка:1f50b,Лампочка:1f4a1,Клавиатура:2328,Джойстик:1f579,Ноутбук:1f4bb,Спутник:1f6f0,Робот:1f916,Квантовое ядро:269b
Динозавры|1f996|15000|Кость:1f9b4,Зуб:1f9b7,Яйцо:1f95a,Черепаха:1f422,Ящерица:1f98e,Бронтозавр:1f995,Тираннозавр:1f996,Дракон:1f409
Космос|1fa90|22000|Луна:1f319,Комета:2604,Телескоп:1f52d,Астронавт:1f9d1,Пришелец:1f47d,НЛО:1f6f8,Сатурн:1fa90,Галактика:1f30c
Стихии|1f525|32000|Капля:1f4a7,Камень:1faa8,Ветер:1f32c,Молния:26a1,Огонь:1f525,Торнадо:1f32a,Вулкан:1f30b,Радуга:1f308
Легенды|1f451|50000|Амфора:1f3fa,Песочные часы:23f3,Весы:2696,Феникс-орёл:1f985,Единорог света:1f984,Драконий лик:1f432,Всевидящее око:1f9ff,Солнце богов:2600
"""

CASES = []
for n, line in enumerate(RAW.strip().splitlines()):
    name, icon, price, items = line.split("|")
    CASES.append({
        "name": name, "icon": icon, "price": int(price), "level": n + 1,
        "odds": ODDS[n % len(ODDS)],
        "items": [tuple(x.split(":")) for x in items.split(",")],
    })

# ключ, название, что считаем, сколько нужно, награда
ACHIEVEMENTS = [
    ("first", "Первый кейс", "opened", 1, 50),
    ("fan", "Открыть 50 кейсов", "opened", 50, 500),
    ("master", "Открыть 500 кейсов", "opened", 500, 5000),
    ("clicker", "Сделать 500 кликов", "clicks", 500, 400),
    ("smith", "5 удачных апгрейдов", "upgrades", 5, 600),
    ("trader", "Выполнить 3 контракта", "contracts", 3, 600),
    ("collector", "Найти 25 разных предметов", "found", 25, 1500),
    ("museum", "Найти 100 разных предметов", "found", 100, 20000),
]


def codes():
    return sorted({c["icon"] for c in CASES}
                  | {code for c in CASES for _, code in c["items"]})


def new_state():
    return {"coins": 1000, "inventory": [], "xp": 0, "opened": 0,
            "clicks": 0, "upgrades": 0, "contracts": 0, "power": 1,
            "miner": 0, "found": [], "done": [], "bonus_day": "",
            "streak": 0, "tutorial": False, "sound": True}


def level(s):
    return 1 + s["xp"] // 100


def name_of(item):
    return CASES[item[0]]["items"][item[1]][0]


def code_of(item):
    return CASES[item[0]]["items"][item[1]][1]


def rarity_of(item):
    return SLOTS[item[1]]


def value(item):
    return int(CASES[item[0]]["price"] * RARITY[rarity_of(item)][2])


def add_item(s, case, rarity):
    item = [case, random.choice(
        [i for i, r in enumerate(SLOTS) if r == rarity])]
    s["inventory"].append(item)
    key = f"{item[0]}:{item[1]}"
    if key not in s["found"]:
        s["found"].append(key)
    return item


def roll_rarity(case):
    return random.choices(range(5), weights=CASES[case]["odds"])[0]


def open_case(s, n):
    case = CASES[n]
    if level(s) < case["level"] or s["coins"] < case["price"]:
        return None
    s["coins"] -= case["price"]
    s["opened"] += 1
    before = level(s)
    s["xp"] += 25 + 5 * n
    s["coins"] += 100 * (level(s) - before)
    return add_item(s, n, roll_rarity(n))


def sell(s, item):
    if item not in s["inventory"]:
        return 0
    s["inventory"].remove(item)
    s["coins"] += value(item)
    return value(item)


def upgrade_chance(item):
    r = rarity_of(item)
    return 0 if r >= 4 else RARITY[r][2] / RARITY[r + 1][2] * 0.9


def upgrade(s, item):
    """None: нельзя, False: предмет сгорел, список: новый предмет."""
    chance = upgrade_chance(item)
    if not chance or item not in s["inventory"]:
        return None
    s["inventory"].remove(item)
    if random.random() >= chance:
        return False
    s["upgrades"] += 1
    return add_item(s, item[0], rarity_of(item) + 1)


def contract(s, rarity):
    """5 предметов одной редкости меняются на 1 более редкий."""
    same = [i for i in s["inventory"] if rarity_of(i) == rarity]
    if rarity >= 4 or len(same) < 5:
        return None
    used = sorted(same, key=value)[:5]
    for item in used:
        s["inventory"].remove(item)
    s["contracts"] += 1
    return add_item(s, min(i[0] for i in used), rarity + 1)


def click_value(s):
    return s["power"] * level(s)


def click(s):
    s["clicks"] += 1
    s["coins"] += click_value(s)


def price_of(s, what):
    if what == "power":
        return 150 * s["power"] ** 2
    return 300 * (s["miner"] + 1) ** 2


def buy(s, what):
    price = price_of(s, what)
    if s["coins"] < price:
        return False
    s["coins"] -= price
    s[what] += 1
    return True


def daily_bonus(s, today, yesterday):
    if s["bonus_day"] == today:
        return 0
    s["streak"] = s["streak"] + 1 if s["bonus_day"] == yesterday else 1
    s["bonus_day"] = today
    reward = 200 * min(s["streak"], 7) * level(s)
    s["coins"] += reward
    return reward


def progress(s, key):
    return len(s["found"]) if key == "found" else s[key]


def check_achievements(s):
    new = []
    for key, title, stat, need, reward in ACHIEVEMENTS:
        if key not in s["done"] and progress(s, stat) >= need:
            s["done"].append(key)
            s["coins"] += reward
            new.append(f"{title} +{reward}")
    return new
