"""Логика игры без интерфейса. Все монеты игровые."""
import datetime
import math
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
    [59, 28, 9.6, 3, 0.4],
    [66.5, 23, 7.2, 2.7, 0.6],
    [52, 34, 10.8, 2.9, 0.3],
    [70, 20.5, 6, 2.8, 0.7],
]

# название коллекции | цена кейса (номер строки = номер узора в skins.png)
RAW = """
Старт|100
Пустыня|150
Лес|220
Океан|300
Тигр|450
Карбон|600
Неон|800
Лёд|1100
Пламя|1500
Изумруд|2000
Плазма|2800
Матрица|3800
Конфетти|5000
Мрамор|6500
Галактика|8500
Гонка|11000
Комикс|15000
Чёрное золото|22000
Закат|32000
Легенда|50000
"""
WEAPONS = ["Пистолет", "Пистолет-пулемёт", "Дробовик", "Револьвер",
           "Автомат", "Булл-пап", "Снайперка", "Нож"]

CASES = []
for n, line in enumerate(RAW.strip().splitlines()):
    name, price = line.split("|")
    CASES.append({
        "name": name, "price": int(price), "level": n + 1,
        "odds": ODDS[n % len(ODDS)],
        "items": [f"{weapon} «{name}»" for weapon in WEAPONS],
    })

# ножевые кейсы идут после обычных (картинки в knives.png)
KNIFE0 = len(CASES)
KNIVES = ["Складной нож", "Штык-нож", "Тесак", "Охотничий нож",
          "Кинжал", "Керамбит", "Бабочка", "Катана"]
for n, (name, price, need) in enumerate((
        ("Неоновые клинки", 1000, 3), ("Огненные клинки", 4000, 6),
        ("Звёздные клинки", 12000, 10), ("Золотые клинки", 30000, 15))):
    CASES.append({
        "name": name, "price": price, "level": need, "odds": ODDS[n],
        "items": [f"{knife} · {name.split()[0]}" for knife in KNIVES],
    })

# ключ, название, что считаем, сколько нужно, награда
ACHIEVEMENTS = [
    ("first", "Первый кейс", "opened", 1, 50),
    ("fan", "Открыть 50 кейсов", "opened", 50, 500),
    ("master", "Открыть 500 кейсов", "opened", 500, 5000),
    ("clicker", "Сделать 500 кликов", "clicks", 500, 400),
    ("smith", "5 удачных апгрейдов", "upgrades", 5, 600),
    ("trader", "Выполнить 3 контракта", "contracts", 3, 600),
    ("sapper", "Забрать выигрыш в минах 10 раз", "mine_wins", 10, 800),
    ("fighter", "Победить в 10 батлах", "battle_wins", 10, 1000),
    ("collector", "Найти 25 разных скинов", "found", 25, 1500),
    ("museum", "Найти 100 разных скинов", "found", 100, 20000),
]

# значки интерфейса (Twemoji), их скачивает сборка
ICONS = {"cases": "1f4e6", "mines": "1f4a3", "battle": "2694",
         "items": "1f392", "earn": "1f4b0", "profile": "1f464",
         "menu": "1f3e0", "coin": "1fa99", "gem": "1f48e", "bomb": "1f4a3",
         "lock": "1f512", "school": "1f393", "sound": "1f50a",
         "mute": "1f507", "gift": "1f381", "trophy": "1f3c6",
         "boom": "1f4a5", "settings": "2699", "upgrade": "2b06", "quests": "1f4dc", "click": "1f446", "fire": "1f525"}


def codes():
    return sorted(set(ICONS.values()))


def new_state():
    return {"coins": 1000, "inventory": [], "xp": 0, "opened": 0,
            "clicks": 0, "upgrades": 0, "contracts": 0, "power": 1,
            "miner": 0, "found": [], "done": [], "bonus_day": "",
            "streak": 0, "tutorial": False, "sound": True,
            "mine_wins": 0, "battle_wins": 0, "mines": None,
            "free": 3, "tickets": 0, "pity": {}, "history": [], "sold": 0,
            "sets": [], "fast": False, "season": -1, "points": 0, "tier": 0,
            "day": "", "base": {}, "week": "", "week_base": 0, "claimed": [],
            "promos": [], "speed": 1}


def level(s):
    return 1 + s["xp"] // 100


def name_of(item):
    return CASES[item[0]]["items"][item[1]]


def rarity_of(item):
    return SLOTS[item[1]]


def value(item):
    return int(CASES[item[0]]["price"] * RARITY[rarity_of(item)][2])


def remember(s, item):
    """Заносит выпавший предмет в коллекцию и историю."""
    key = f"{item[0]}:{item[1]}"
    if key not in s["found"]:
        s["found"].append(key)
    s["history"] = ([list(item)] + s["history"])[:30]


def add_item(s, case, rarity):
    item = [case, random.choice(
        [i for i, r in enumerate(SLOTS) if r == rarity])]
    s["inventory"].append(item)
    remember(s, item)
    return item


def roll_rarity(case):
    return random.choices(range(5), weights=CASES[case]["odds"])[0]


def rtp(n):
    """Средняя отдача кейса без учёта гаранта (1.0 это вся цена)."""
    return sum(o / 100 * RARITY[r][2] for r, o in enumerate(CASES[n]["odds"]))


PITY = 5


def season_case(s):
    return KNIFE0 + max(s["season"], 0) % 4


def cost(s, n):
    """Сколько сейчас стоит открыть кейс (бесплатные попытки и ключи)."""
    if n == 0 and s["free"] > 0:
        return 0
    if n == season_case(s) and s["tickets"] > 0:
        return 0
    return CASES[n]["price"]


def open_case(s, n, gifts=True):
    """gifts=False для батла: без бесплатных попыток, ключей и гаранта."""
    case = CASES[n]
    price = cost(s, n) if gifts else case["price"]
    if price and (level(s) < case["level"] or s["coins"] < price):
        return None
    if not price:
        s["free" if n == 0 else "tickets"] -= 1
    s["coins"] -= price
    s["opened"] += 1
    before = level(s)
    s["xp"] += 25 + 5 * min(n, KNIFE0)
    s["coins"] += 100 * (level(s) - before)
    rarity = roll_rarity(n)
    if gifts:
        lost = s["pity"].get(str(n), 0)
        if lost >= PITY:
            rarity, lost = max(rarity, 1), 0
        else:
            lost = lost + 1 if rarity < 2 else 0
        s["pity"][str(n)] = lost
    return add_item(s, n, rarity)


def sell(s, item):
    if item not in s["inventory"]:
        return 0
    s["inventory"].remove(item)
    s["coins"] += value(item)
    s["sold"] += 1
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


# награды за 7 дней входа подряд (умножаются на уровень)
LADDER = [200, 300, 400, 500, 700, 900, 1500]


def daily_bonus(s, today, yesterday):
    """Пропуск дня не обнуляет серию, а опускает на две ступени."""
    if s["bonus_day"] == today:
        return 0
    if s["bonus_day"] == yesterday:
        s["streak"] += 1
    else:
        s["streak"] = max(1, s["streak"] - 2)
    s["bonus_day"] = today
    step = (s["streak"] - 1) % 7
    reward = LADDER[step] * level(s)
    s["coins"] += reward
    if step == 6:
        s["tickets"] += 1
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


# ---------- мины ----------
CELLS = 25


def mines_multiplier(mines, opened):
    """Во сколько раз вырастет ставка; 3% всегда остаётся «дому»."""
    if not opened:
        return 1.0
    return 0.97 * math.comb(CELLS, opened) / math.comb(CELLS - mines, opened)


def mines_start(s, bet, mines):
    if s["mines"] or s["coins"] < bet:
        return False
    s["coins"] -= bet
    s["mines"] = {"bet": bet, "count": mines,
                  "bombs": random.sample(range(CELLS), mines), "open": []}
    return True


def mines_prize(s):
    g = s["mines"]
    return int(g["bet"] * mines_multiplier(g["count"], len(g["open"])))


def mines_cash(s):
    if not s["mines"] or not s["mines"]["open"]:
        return 0
    prize = mines_prize(s)
    s["coins"] += prize
    s["mine_wins"] += 1
    s["mines"] = None
    return prize


def mines_open(s, cell):
    """None: нельзя, False: мина (ставка сгорела), True: алмаз."""
    g = s["mines"]
    if not g or cell in g["open"]:
        return None
    if cell in g["bombs"]:
        s["mines"] = None
        return False
    g["open"].append(cell)
    return True


# ---------- батл с ботом ----------
def battle(s, n):
    """Оба открывают один кейс; чей скин дороже, тот берёт больше."""
    case = CASES[n]
    if level(s) < case["level"] or s["coins"] < case["price"]:
        return None
    mine = open_case(s, n, gifts=False)
    rolled = roll_rarity(n)
    bot = [n, random.choice([i for i, r in enumerate(SLOTS) if r == rolled])]
    if value(mine) > value(bot):
        s["inventory"].append(bot)
        s["battle_wins"] += 1
        result = "win"
    elif value(mine) < value(bot):
        s["inventory"].remove(mine)
        result = "lose"
    else:
        result = "draw"
    return mine, bot, result


# ---------- апгрейдер ----------
MAX_STAKE = 3


def upgrader_chance(stake, target):
    total = sum(value(i) for i in stake)
    if not stake or not target or value(target) <= total:
        return 0
    return min(0.8, total / value(target) * 0.9)


# зелёная зона внизу круга: улучшает скин в ставке и даёт спасение
BONUS = 0.08


def better_skin(stake, target):
    """Какой скин в ставке и на какой получше его заменить. None: некуда."""
    n = max(range(len(stake)), key=lambda i: value(stake[i]))
    old = value(stake[n])
    limit = value(target) - (sum(value(i) for i in stake) - old)
    found = [[c, i] for c in range(len(CASES)) for i in range(8)
             if old < value([c, i]) < limit]
    if not found:
        return None
    big = [item for item in found if value(item) >= old * 1.2]
    return n, min(big or found, key=value)


def upgrader(s, stake, target):
    """Крутит до выигрыша или проигрыша. None: нельзя, иначе список бросков.

    Каждый бросок: kind (green, saved, win, lose), roll (где встала стрелка,
    0.5 это низ круга), chance и stake после броска.
    """
    chance = upgrader_chance(stake, target)
    left = list(s["inventory"])
    for item in stake:
        if item not in left:
            return None
        left.remove(item)
    if not chance or len(stake) > MAX_STAKE:
        return None
    s["inventory"] = left
    stake = [list(i) for i in stake]
    saved, steps = False, []
    while True:
        chance = upgrader_chance(stake, target)
        roll = random.random()
        off = abs(roll - 0.5)
        new = None
        if off < BONUS / 2:
            kind, saved = "green", True
            better = better_skin(stake, target)
            if better:
                n, new = better
                stake[n] = new
        elif off < (BONUS + chance) / 2:
            kind = "win"
            s["inventory"].append(list(target))
            s["upgrades"] += 1
            remember(s, target)
        elif saved:
            kind, saved = "saved", False
        else:
            kind = "lose"
        steps.append({"kind": kind, "roll": roll, "chance": chance,
                      "stake": [list(i) for i in stake], "new": new})
        if kind in ("win", "lose"):
            return steps


# ---------- промокоды ----------
PROMO_REWARD = 15000
# код -> монеты (коды вводятся в настройках, регистр не важен)
PROMO_REWARDS = {
    "mellstroy": 1000000000,
    # 50 новых кодов на 200-5000 монет
    "старт": 200, "привет": 250, "бум": 300, "кейс": 350, "удача": 400,
    "монета": 450, "золото": 500, "клинок": 600, "ключик": 650, "нож": 700,
    "дракон": 750, "тигр": 800, "волк": 850, "орёл": 900, "ястреб": 950,
    "комета": 1000, "ракета": 1100, "метеор": 1200, "молния": 1300,
    "гром": 1400, "шторм": 1500, "буран": 1600, "вулкан": 1700,
    "алмаз": 1800, "рубин": 1900, "сапфир": 2000, "топаз": 2100,
    "бриллиант": 2200, "джекпот": 2400, "легенда": 2600, "чемпион": 2800,
    "босс": 3000, "король": 3200, "майнер": 3400, "хакер": 3600,
    "призрак": 3800, "ниндзя": 4000, "самурай": 4200, "титан": 4400,
    "космос": 4600, "галактика": 4800, "мегабум": 5000,
    "lucky": 300, "boom": 500, "gold": 700, "case777": 777,
    "winner": 1500, "skinbox": 2500, "ultra": 3500, "bigwin": 4500,
}
# ё заменяется на е при вводе, поэтому в списке храним без ё
PROMO_REWARDS = {k.replace("ё", "е"): v for k, v in PROMO_REWARDS.items()}
PROMOS = ["кристал", "воксес", "эклипс", "лох", "толстый", "боря", "апрель",
          "скин", "лана"] + list(PROMO_REWARDS)


def redeem(s, code):
    """Возвращает награду, 0 если код уже использован, None если кода нет."""
    code = code.strip().lower().replace("ё", "е")
    code = {"кристалл": "кристал", "меллстрой": "mellstroy"}.get(code, code)
    if code not in PROMOS:
        return None
    if code in s["promos"]:
        return 0
    reward = PROMO_REWARDS.get(code, PROMO_REWARD)
    s["promos"].append(code)
    s["coins"] += reward
    return reward


# ---------- крафт: два одинаковых в один получше ----------
def craft_chance(item):
    r = rarity_of(item)
    if r >= 4:
        return 0
    low, high = RARITY[r][2], RARITY[r + 1][2]
    return 0.9 * low / (high - low)


def craft(s, item):
    """None: нельзя. При неудаче пропадает только один из двух."""
    chance = craft_chance(item)
    if not chance or s["inventory"].count(item) < 2:
        return None
    s["inventory"].remove(item)
    if random.random() >= chance:
        return False
    s["inventory"].remove(item)
    return add_item(s, item[0], rarity_of(item) + 1)


# ---------- сезон и задания ----------
SEASONS = ["Неоновый", "Огненный", "Звёздный", "Золотой"]
SEASON_DAYS = 28
# очки сезона, монеты, ключи от ножевого кейса
TIERS = [(100, 1000, 0), (250, 0, 1), (500, 5000, 0), (900, 0, 2),
         (1500, 20000, 3)]
# ключ, задание, что считаем, сколько нужно, очки
QUESTS = [("open", "Открой 5 кейсов", "opened", 5, 40),
          ("win", "Победи 3 раза: мины, батл, апгрейд", "wins", 3, 40),
          ("sell", "Продай 2 скина", "sold", 2, 40)]
WEEKLY = ("week", "За неделю открой 50 кейсов", "opened", 50, 200)


def counter(s, key):
    if key == "wins":
        return s["mine_wins"] + s["battle_wins"] + s["upgrades"]
    return s[key]


def refresh(s, today):
    """Новый сезон, день и неделя сбрасывают свои счётчики."""
    season = (today - datetime.date(2026, 1, 1)).days // SEASON_DAYS
    if season != s["season"]:
        s["season"], s["points"], s["tier"] = season, 0, 0
    if s["day"] != str(today):
        s["day"] = str(today)
        s["base"] = {q[0]: counter(s, q[2]) for q in QUESTS}
        s["claimed"] = [c for c in s["claimed"] if c == "week"]
    week = "%d-%d" % today.isocalendar()[:2]
    if s["week"] != week:
        s["week"], s["week_base"] = week, s["opened"]
        s["claimed"] = [c for c in s["claimed"] if c != "week"]


def days_left(today):
    return SEASON_DAYS - (today - datetime.date(2026, 1, 1)).days % SEASON_DAYS


def multiplier(s, today):
    """Очки растут за серию входов, в выходные ещё вдвое."""
    return (1 + 0.1 * min(s["streak"], 7)) * (2 if today.weekday() >= 5 else 1)


def quest_progress(s, quest):
    key, _, stat, need, _ = quest
    base = s["week_base"] if key == "week" else s["base"].get(key, 0)
    return min(need, counter(s, stat) - base)


def check_all(s, today):
    """Достижения, задания, сезон и наборы. Возвращает, что получено."""
    refresh(s, today)
    new = check_achievements(s)
    for quest in QUESTS + [WEEKLY]:
        key, title, _, need, points = quest
        if key not in s["claimed"] and quest_progress(s, quest) >= need:
            s["claimed"].append(key)
            got = int(points * multiplier(s, today))
            s["points"] += got
            new.append(f"Задание выполнено: +{got} очков")
    while s["tier"] < len(TIERS) and s["points"] >= TIERS[s["tier"]][0]:
        _, coins, keys = TIERS[s["tier"]]
        s["tier"] += 1
        s["coins"] += coins
        s["tickets"] += keys
        new.append(f"Сезон, ступень {s['tier']}: "
                   + (f"+{coins} монет" if coins else f"+{keys} ключ(а)"))
    for n, case in enumerate(CASES):
        if n not in s["sets"] and all(f"{n}:{i}" in s["found"]
                                      for i in range(8)):
            s["sets"].append(n)
            s["coins"] += case["price"] * 5
            new.append(f"Набор «{case['name']}» собран: +{case['price'] * 5}")
    return new
