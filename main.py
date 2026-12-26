import datetime
import json
import math
import os
import random
import struct
import wave

from kivy.animation import Animation
from kivy.app import App
from kivy.clock import Clock
from kivy.core.audio import SoundLoader
from kivy.core.image import Image as CoreImage
from kivy.core.text import LabelBase
from kivy.core.window import Window
from kivy.graphics import Color, Line, Rectangle, RoundedRectangle
from kivy.graphics.texture import Texture
from kivy.metrics import dp, sp
from kivy.properties import NumericProperty
from kivy.uix.behaviors import ButtonBehavior
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.floatlayout import FloatLayout
from kivy.uix.gridlayout import GridLayout
from kivy.uix.image import Image
from kivy.uix.label import Label
from kivy.uix.modalview import ModalView
from kivy.uix.scrollview import ScrollView
from kivy.uix.stencilview import StencilView
from kivy.uix.widget import Widget

import game

HERE = os.path.dirname(os.path.abspath(__file__))


def local(*parts):
    return os.path.join(HERE, *parts)


if os.path.exists(local("font.ttf")):
    LabelBase.register("Roboto", fn_regular=local("font.ttf"),
                       fn_bold=local("font.ttf"))


def rgb(code, a=1):
    return tuple(int(code[i:i + 2], 16) / 255 for i in (0, 2, 4)) + (a,)


GOLD = rgb("ffd23f")
CYAN = rgb("46e6ff")
PINK = rgb("ff3f8e")
GREEN = rgb("17b861")
RED = rgb("e0344c")
PURPLE = rgb("7b3ff2")
BLUE = rgb("2d6cf6")
ORANGE = rgb("ff8a1f")
PANEL = rgb("241a4a")
DIM = rgb("2a2a3a")

TUTORIAL = [
    ("menu", "Привет! Я Воксес. Начни с бесплатного кейса, а я покажу, "
             "что тут к чему."),
    ("quests", "Задания дают очки сезона, за очки монеты и ключи от ножей."),
    ("cases", "Тут 20 кейсов со скинами. Новые открываются с уровнем."),
    ("case", "Внутри видно все скины и шансы. Жми «Открыть»."),
    ("mines", "Мины: выбери ставку и открывай клетки. Забери выигрыш "
              "раньше, чем попадёшь на мину."),
    ("upgrade", "Апгрейдер: поставь до 3 скинов, выбери цель и крути "
                "стрелку. Попала в зелёное, скин твой. Нет — ставка сгорает."),
    ("battle", "Батл: ты и бот открываете один кейс. Чей скин дороже, "
               "тот и победил."),
    ("items", "Твои скины. Нажми на скин: продать или улучшить."),
    ("menu", "Монеты только игровые. Удачи!"),
]

_sheet = None


def cell(col, row):
    """Кусок общей картинки со скинами (клетка 256x128)."""
    global _sheet
    if _sheet is None:
        _sheet = CoreImage(local("skins.png")).texture
    return _sheet.get_region(col * 256, _sheet.height - (row + 1) * 128,
                             256, 128)


_knives = None


def knife_cell(col, row):
    global _knives
    if _knives is None:
        _knives = CoreImage(local("knives.png")).texture
    return _knives.get_region(col * 256, _knives.height - (row + 1) * 128,
                              256, 128)


def skin_texture(item):
    if item[0] >= game.KNIFE0:
        return knife_cell(item[1], item[0] - game.KNIFE0)
    return cell(item[1], item[0])


def crate_texture(case):
    if case >= game.KNIFE0:
        return knife_cell(case - game.KNIFE0, 4)
    return cell(case % 8, 20 + case // 8)


def rarity_color(item):
    return game.RARITY[game.rarity_of(item)][1]


def gradient(top, bottom):
    texture = Texture.create(size=(1, 64), colorfmt="rgb")
    data = bytearray()
    for y in range(64):
        k = y / 63
        data += bytes(int(255 * (b + (t - b) * k))
                      for t, b in zip(top[:3], bottom[:3]))

    def fill(t):
        t.blit_buffer(bytes(data), colorfmt="rgb", bufferfmt="ubyte")

    fill(texture)
    texture.add_reload_observer(fill)
    return texture


def text(value, size=16, height=None, color=(1, 1, 1, 1), outline=1.5):
    label = Label(text=value, font_size=sp(size), halign="center",
                  valign="middle", color=color, outline_width=int(dp(outline)),
                  outline_color=(0, 0, 0, 1))
    if height:
        label.size_hint_y = None
        label.height = dp(height)
    label.bind(size=lambda w, s: setattr(w, "text_size", s))
    return label


def emoji(name, size=36):
    path = local("assets", game.ICONS[name] + ".png")
    if not os.path.exists(path):
        return Widget(size_hint=(None, None), size=(dp(size), dp(size)))
    return Image(source=path, size_hint=(None, None),
                 size=(dp(size), dp(size)), fit_mode="contain",
                 pos_hint={"center_x": 0.5, "center_y": 0.5})


def picture(texture, **kw):
    return Image(texture=texture, fit_mode="contain", **kw)


class Card(ButtonBehavior, BoxLayout):
    """Цветная скруглённая плитка с рамкой, на неё можно нажимать."""

    def __init__(self, color=PANEL, border=None, action=None, **kw):
        kw.setdefault("padding", dp(6))
        kw.setdefault("orientation", "vertical")
        super().__init__(**kw)
        self.color = color
        self.border = border
        self.action = action
        self.bind(pos=self.paint, size=self.paint, state=self.paint)

    def paint(self, *_):
        r = dp(16)
        k = 0.7 if self.state == "down" and self.action else 1
        c = [v * k for v in self.color[:3]] + [self.color[3]]
        self.canvas.before.clear()
        with self.canvas.before:
            Color(0, 0, 0, 0.45)
            RoundedRectangle(pos=(self.x, self.y - dp(3)), size=self.size,
                             radius=[r])
            Color(*c)
            RoundedRectangle(pos=self.pos, size=self.size, radius=[r])
            Color(1, 1, 1, 0.12)
            RoundedRectangle(pos=(self.x + dp(4), self.y + self.height * 0.52),
                             size=(self.width - dp(8),
                                   self.height * 0.48 - dp(4)),
                             radius=[r - dp(4)])
            Color(*(self.border or (1, 1, 1, 0.25)))
            Line(rounded_rectangle=(self.x, self.y, self.width, self.height, r),
                 width=dp(1.6) if self.border else dp(1))

    def on_release(self):
        if self.action:
            self.action()


def button(value, action, color=BLUE, height=54, size=17):
    card = Card(color=color, action=action, padding=dp(4),
                size_hint_y=None, height=dp(height))
    card.add_widget(text(value, size))
    return card


def row(*widgets, height=54):
    box = BoxLayout(size_hint_y=None, height=dp(height), spacing=dp(6))
    for w in widgets:
        box.add_widget(w)
    return box


def grid(cols, height):
    g = GridLayout(cols=cols, spacing=dp(8), padding=(0, 0, 0, dp(6)),
                   size_hint_y=None, row_default_height=dp(height),
                   row_force_default=True)
    g.bind(minimum_height=g.setter("height"))
    return g


class Bar(Widget):
    value = NumericProperty(0)

    def __init__(self, color=CYAN, **kw):
        super().__init__(**kw)
        self.color = color
        self.bind(pos=self.paint, size=self.paint, value=self.paint)

    def paint(self, *_):
        self.canvas.clear()
        with self.canvas:
            Color(0, 0, 0, 0.5)
            RoundedRectangle(pos=self.pos, size=self.size,
                             radius=[self.height / 2])
            Color(*self.color)
            width = max(self.height, self.width * min(1, self.value))
            RoundedRectangle(pos=self.pos, size=(width, self.height),
                             radius=[self.height / 2])


class Roulette(StencilView):
    """Лента скинов, которая прокручивается и встаёт на выигрыше."""
    offset = NumericProperty(0)
    WIN = 34
    STEP = 140

    def __init__(self, case, **kw):
        super().__init__(size_hint_y=None, height=dp(104), **kw)
        self.strip = [self.random_item(case) for _ in range(40)]
        self.last = -1
        self.on_step = None
        self.bind(pos=self.draw, size=self.draw, offset=self.draw)

    @staticmethod
    def random_item(case):
        r = game.roll_rarity(case)
        return [case, random.choice(
            [i for i, x in enumerate(game.SLOTS) if x == r])]

    def draw(self, *_):
        step = dp(self.STEP)
        self.canvas.clear()
        with self.canvas:
            Color(0, 0, 0, 0.45)
            RoundedRectangle(pos=self.pos, size=self.size, radius=[dp(14)])
            for n, item in enumerate(self.strip):
                x = self.center_x - step / 2 + n * step - self.offset
                if x + step < self.x or x > self.right:
                    continue
                c = rarity_color(item)
                Color(c[0] * 0.45, c[1] * 0.45, c[2] * 0.45, 1)
                RoundedRectangle(pos=(x + dp(3), self.y + dp(6)),
                                 size=(step - dp(6), dp(92)), radius=[dp(12)])
                Color(*c)
                Rectangle(pos=(x + dp(12), self.y + dp(8)),
                          size=(step - dp(24), dp(6)))
                Color(1, 1, 1, 1)
                Rectangle(texture=skin_texture(item),
                          pos=(x + dp(6), self.y + dp(20)),
                          size=(step - dp(12), (step - dp(12)) / 2))
            Color(*GOLD)
            Rectangle(pos=(self.center_x - dp(2), self.y),
                      size=(dp(4), self.height))
        current = int(self.offset / step + 0.5)
        if current != self.last:
            self.last = current
            if self.on_step:
                self.on_step()

    def run(self, prize, finished, duration=3.0):
        self.strip[self.WIN] = prize
        animation = Animation(offset=self.WIN * dp(self.STEP), duration=duration,
                              t="out_quart")
        animation.bind(on_complete=lambda *_: finished())
        animation.start(self)


class Wheel(Widget):
    """Круг апгрейда: зелёная дуга это шанс, стрелка показывает исход."""
    angle = NumericProperty(0)
    chance = NumericProperty(0)

    def __init__(self, **kw):
        super().__init__(**kw)
        self.bind(pos=self.paint, size=self.paint, angle=self.paint,
                  chance=self.paint)

    def paint(self, *_):
        x, y = self.center_x, self.center_y
        r = max(dp(20), min(self.width, self.height) / 2 - dp(14))
        a = math.radians(self.angle % 360)
        self.canvas.clear()
        with self.canvas:
            Color(*PANEL)
            Line(circle=(x, y, r), width=dp(10))
            if self.chance:
                Color(*GREEN)
                Line(circle=(x, y, r, 0, 360 * self.chance), width=dp(10),
                     cap="none")
            Color(*GOLD)
            Line(points=[x + (r - dp(24)) * math.sin(a),
                         y + (r - dp(24)) * math.cos(a),
                         x + (r + dp(13)) * math.sin(a),
                         y + (r + dp(13)) * math.cos(a)], width=dp(3))


class Loading(FloatLayout):
    """Экран загрузки с полосой."""

    def __init__(self, finished, **kw):
        super().__init__(**kw)
        with self.canvas.before:
            Color(1, 1, 1, 1)
            back = Rectangle(texture=gradient(rgb("3a1478"), rgb("0a0618")))
        self.bind(size=lambda w, s: setattr(back, "size", s))
        box = BoxLayout(orientation="vertical", padding=dp(30),
                        spacing=dp(12), size_hint=(1, 0.75),
                        pos_hint={"center_x": 0.5, "center_y": 0.5})
        box.add_widget(picture(crate_texture(10)))
        box.add_widget(text("КЕЙС БУМ", 46, 70, GOLD, 3))
        self.status = text("Загружаем скины...", 16, 30, CYAN)
        box.add_widget(self.status)
        bar = Bar(PINK, size_hint_y=None, height=dp(18))
        box.add_widget(bar)
        box.add_widget(text("@Eclipse_cfg", 14, 30, (1, 1, 1, 0.6)))
        self.add_widget(box)
        for delay, words in ((1.0, "Точим ножи..."),
                             (2.0, "Расставляем мины...")):
            Clock.schedule_once(
                lambda _, w=words: setattr(self.status, "text", w), delay)
        fill = Animation(value=1, duration=3, t="in_out_sine")
        fill.bind(on_complete=lambda *_: finished())
        fill.start(bar)

    def on_touch_down(self, touch):
        return True


class CaseGame(App):
    def build(self):
        self.title = "Кейс Бум"
        self.path = os.path.join(self.user_data_dir, "save2.json")
        self.state = game.new_state()
        self.load()
        self.busy = False
        self.loading = True
        self.page = "menu"
        self.case = 0
        self.bet = 100
        self.mine_count = 3
        self.stake = []
        self.target = None
        self.picking_target = False
        self.stake_items = []
        self.last_field = None
        self.guide = None
        self.sounds = self.make_sounds()
        game.refresh(self.state, datetime.date.today())

        base = FloatLayout()
        with base.canvas.before:
            Color(1, 1, 1, 1)
            back = Rectangle(texture=gradient(rgb("2b1263"), rgb("080512")))
        base.bind(size=lambda w, s: setattr(back, "size", s))

        root = BoxLayout(orientation="vertical", padding=dp(8), spacing=dp(6))
        top = row(height=46)
        coins = Card(color=rgb("3a2a10"), border=GOLD, orientation="horizontal",
                     spacing=dp(6))
        coins.add_widget(emoji("coin", 30))
        self.coins = text("", 19, color=GOLD)
        coins.add_widget(self.coins)
        lvl = Card(color=PANEL, border=CYAN, padding=(dp(10), dp(4)))
        self.level = text("", 14, color=CYAN)
        lvl.add_widget(self.level)
        self.xp = Bar(size_hint_y=None, height=dp(7))
        lvl.add_widget(self.xp)
        top.add_widget(coins)
        top.add_widget(lvl)
        self.info = text("", 15, 42, GOLD)
        self.content = BoxLayout(orientation="vertical", spacing=dp(8))
        nav = self.nav = row(height=62)
        self.tabs = {}
        for title, page in (("Меню", "menu"), ("Кейсы", "cases"),
                            ("Апгрейд", "upgrade"), ("Мины", "mines"),
                            ("Скины", "items")):
            tab = Card(action=lambda p=page: self.go(p), padding=dp(4))
            tab.add_widget(emoji(page, 28))
            tab.add_widget(text(title, 12, 18))
            self.tabs[page] = tab
            nav.add_widget(tab)
        for w in (top, self.info, self.content, nav,
                  text("@Eclipse_cfg", 13, 20, (1, 1, 1, 0.5))):
            root.add_widget(w)
        base.add_widget(root)

        splash = Loading(lambda: self.loaded(base, splash))
        base.add_widget(splash)

        self.ticks = 0
        Clock.schedule_interval(self.tick, 1)
        Window.bind(on_keyboard=self.on_key)
        self.render()
        return base

    def loaded(self, base, splash):
        base.remove_widget(splash)
        self.loading = False
        if not self.state["tutorial"]:
            self.start_tutorial()

    # ---------- общее ----------
    def make_sounds(self):
        sounds = {}
        for name, freq, length in (("tick", 700, 0.04), ("win", 1100, 0.35),
                                   ("fail", 180, 0.35), ("gem", 1500, 0.1)):
            path = os.path.join(self.user_data_dir, name + ".wav")
            with wave.open(path, "wb") as f:
                f.setnchannels(1)
                f.setsampwidth(2)
                f.setframerate(22050)
                count = int(22050 * length)
                f.writeframes(b"".join(struct.pack(
                    "<h", int(9000 * (1 - i / count)
                              * math.sin(2 * math.pi * freq * i / 22050)))
                    for i in range(count)))
            sounds[name] = SoundLoader.load(path)
        return sounds

    def play(self, name):
        sound = self.sounds.get(name)
        if self.state["sound"] and sound:
            sound.stop()
            sound.play()

    def update_header(self):
        s = self.state
        self.coins.text = str(s["coins"])
        self.level.text = f"Уровень {game.level(s)}  ·  {s['xp'] % 100}/100"
        self.xp.value = s["xp"] % 100 / 100

    def done(self, message):
        new = self.rewards()
        if new:
            message = (message + "\n" + new).strip()
        self.save()
        self.render()
        self.info.text = message

    def rewards(self):
        return "\n".join(
            game.check_all(self.state, datetime.date.today())[:2])

    def go(self, page):
        if not self.busy:
            self.page = page
            self.info.text = ""
            self.render()

    def on_key(self, window, key, *args):
        if key != 27 or self.page == "menu":
            return False
        self.go("cases" if self.page == "case" else "menu")
        return True

    def render(self):
        self.update_header()
        for page, tab in self.tabs.items():
            tab.color = PURPLE if page == self.page else PANEL
            tab.paint()
        # пока не открыт первый кейс, нижнее меню спрятано
        fresh = not self.state["opened"] and not self.guide
        self.nav.opacity = 0 if fresh else 1
        self.nav.disabled = fresh
        self.content.clear_widgets()
        getattr(self, "page_" + self.page)()

    def scroll(self):
        box = BoxLayout(orientation="vertical", size_hint_y=None,
                        spacing=dp(8), padding=(0, 0, 0, dp(6)))
        box.bind(minimum_height=box.setter("height"))
        scroll = ScrollView()
        scroll.add_widget(box)
        self.content.add_widget(scroll)
        return box

    # ---------- меню и обучение ----------
    def page_menu(self):
        s = self.state
        if not s["opened"]:
            self.page_welcome()
            return
        today = datetime.date.today()
        game.refresh(s, today)
        box = self.scroll()
        box.add_widget(text("КЕЙС БУМ", 40, 58, GOLD, 3))
        box.add_widget(self.season_card(today))
        box.add_widget(self.ladder_card(today))

        knife = game.season_case(s)
        hero = Card(color=rgb("3b1d8f"), border=PINK, action=lambda:
                    self.show_case(knife), size_hint_y=None, height=dp(180))
        hero.add_widget(picture(crate_texture(knife)))
        hero.add_widget(text(game.CASES[knife]["name"], 22, 30, GOLD, 2))
        hero.add_widget(text(
            f"Ключей: {s['tickets']}" if s["tickets"]
            else f"{game.CASES[knife]['price']} монет  ·  с "
                 f"{game.CASES[knife]['level']} уровня", 14, 22))
        box.add_widget(hero)

        tiles = grid(2, 92)
        sound = "sound" if s["sound"] else "mute"
        done = sum(1 for q in game.QUESTS if q[0] in s["claimed"])
        for title, pic, color, action in (
                ("Кейсы и ножи", "cases", BLUE, lambda: self.go("cases")),
                (f"Задания {done}/3", "quests", rgb("b0338a"),
                 lambda: self.go("quests")),
                ("Апгрейд", "upgrade", rgb("0e8f9c"),
                 lambda: self.go("upgrade")),
                ("Мины", "mines", RED, lambda: self.go("mines")),
                ("Батл", "battle", ORANGE, lambda: self.go("battle")),
                ("Мои скины", "items", GREEN, lambda: self.go("items")),
                ("Доход", "earn", rgb("c28a00"), lambda: self.go("earn")),
                ("Профиль", "profile", rgb("5a4a9a"),
                 lambda: self.go("profile")),
                ("Обучение", "school", BLUE, self.start_tutorial),
                ("Звук", sound, PURPLE, self.toggle_sound)):
            tile = Card(color=color, action=action)
            tile.add_widget(emoji(pic, 42))
            tile.add_widget(text(title, 16, 26))
            tiles.add_widget(tile)
        box.add_widget(tiles)

    def page_welcome(self):
        self.content.add_widget(text("ТВОЙ ПЕРВЫЙ КЕЙС", 30, 60, GOLD, 3))
        self.content.add_widget(picture(crate_texture(0)))
        self.content.add_widget(text(
            f"Бесплатных открытий: {self.state['free']}", 18, 40, CYAN))
        self.content.add_widget(button(
            "ОТКРЫТЬ БЕСПЛАТНО", lambda: self.show_case(0), GREEN, 80, 24))

    def season_card(self, today):
        s = self.state
        card = Card(color=PANEL, border=CYAN, action=lambda:
                    self.go("quests"), size_hint_y=None, height=dp(96),
                    spacing=dp(4), padding=dp(10))
        goal = (game.TIERS[s["tier"]][0] if s["tier"] < len(game.TIERS)
                else s["points"] or 1)
        card.add_widget(text(
            f"{game.SEASONS[s['season'] % 4]} сезон · осталось "
            f"{game.days_left(today)} дн.", 16, 26, CYAN))
        bar = Bar(PINK, size_hint_y=None, height=dp(12))
        bar.value = s["points"] / goal
        card.add_widget(bar)
        event = "  ·  ВЫХОДНЫЕ: очки x2" if today.weekday() >= 5 else ""
        card.add_widget(text(f"Очки {s['points']}/{goal}{event}", 13, 24))
        return card

    def ladder_card(self, today):
        s = self.state
        ready = s["bonus_day"] != str(today)
        card = Card(color=rgb("3a2a10"), border=GOLD, size_hint_y=None,
                    height=dp(130), spacing=dp(6), padding=dp(8))
        yesterday = str(today - datetime.timedelta(days=1))
        # какая ступень будет следующей
        if not ready:
            taken = (s["streak"] - 1) % 7 + 1
        elif s["bonus_day"] == yesterday:
            taken = s["streak"] % 7
        else:
            taken = (max(1, s["streak"] - 2) - 1) % 7
        days = row(height=52)
        for n, reward in enumerate(game.LADDER):
            step = Card(color=GREEN if n < taken else
                        ORANGE if n == taken and ready else DIM, padding=dp(2))
            step.add_widget(text(f"{n + 1}", 14))
            step.add_widget(text("ключ" if n == 6 else f"{reward}", 10))
            days.add_widget(step)
        card.add_widget(days)
        card.add_widget(button(
            "ЗАБРАТЬ БОНУС ДНЯ" if ready else "Бонус получен, жду завтра",
            self.bonus, GREEN if ready else DIM, 48, 16))
        return card

    def page_quests(self):
        s = self.state
        today = datetime.date.today()
        game.refresh(s, today)
        box = self.scroll()
        box.add_widget(self.season_card(today))
        box.add_widget(text(
            f"Множитель очков x{game.multiplier(s, today):.1f}", 16, 30, GOLD))
        for quest in game.QUESTS + [game.WEEKLY]:
            key, title, _, need, points = quest
            have = game.quest_progress(s, quest)
            done = key in s["claimed"]
            card = Card(color=GREEN if done else PANEL, size_hint_y=None,
                        height=dp(70), spacing=dp(4))
            card.add_widget(text(
                f"{title}: {'готово' if done else f'{have}/{need}'}"
                f"  (+{points})", 13))
            bar = Bar(GOLD, size_hint_y=None, height=dp(8))
            bar.value = have / need
            card.add_widget(bar)
            box.add_widget(card)
        box.add_widget(text("Награды сезона", 22, 40, GOLD, 2))
        for n, (points, coins, keys) in enumerate(game.TIERS):
            reward = f"{coins} монет" if coins else f"ключи от ножей: {keys}"
            box.add_widget(button(
                f"{points} очков: {reward}", lambda: None,
                GREEN if n < s["tier"] else DIM, 44, 14))

    def toggle_sound(self):
        self.state["sound"] = not self.state["sound"]
        self.save()
        self.render()

    def start_tutorial(self):
        if self.busy or self.guide:
            return
        self.guide = ModalView(size_hint=(0.96, None), height=dp(440),
                               pos_hint={"y": 0.02}, auto_dismiss=False,
                               background_color=(0, 0, 0, 0),
                               overlay_color=(0, 0, 0, 0.35))
        self.guide_box = Card(color=rgb("1d1440"), border=GOLD,
                              padding=dp(12), spacing=dp(8))
        self.guide.add_widget(self.guide_box)
        self.show_step(0)
        self.guide.open()

    def show_step(self, n):
        if n >= len(TUTORIAL):
            self.end_tutorial()
            return
        page, words = TUTORIAL[n]
        self.go(page)
        self.guide_box.clear_widgets()
        if os.path.exists(local("voxes.png")):
            self.guide_box.add_widget(Image(source=local("voxes.png"),
                                            fit_mode="contain",
                                            size_hint_y=None, height=dp(230)))
        self.guide_box.add_widget(text("Воксес", 26, 34, GOLD, 2))
        self.guide_box.add_widget(text(words, 16))
        self.guide_box.add_widget(row(
            button("Пропустить", self.end_tutorial, DIM),
            button("Далее", lambda: self.show_step(n + 1), GREEN)))

    def end_tutorial(self):
        self.guide.dismiss()
        self.guide = None
        self.state["tutorial"] = True
        self.save()
        self.go("menu")

    # ---------- кейсы ----------
    def page_cases(self):
        box = self.scroll()
        knives = range(game.KNIFE0, len(game.CASES))
        for title, numbers in (("Ножи", knives),
                               ("Оружие", range(game.KNIFE0))):
            box.add_widget(text(title, 24, 40, GOLD, 2))
            cards = grid(2, 156)
            for n in numbers:
                case = game.CASES[n]
                price = game.cost(self.state, n)
                locked = price and game.level(self.state) < case["level"]
                card = Card(color=DIM if locked else PANEL,
                            border=None if locked else
                            game.RARITY[1 + n % 4][1],
                            action=lambda n=n: self.show_case(n))
                card.add_widget(picture(crate_texture(n)))
                card.add_widget(text(case["name"], 15, 24))
                card.add_widget(text(
                    f"нужен {case['level']} уровень" if locked
                    else f"{price} монет" if price else "БЕСПЛАТНО", 14, 22,
                    (0.6, 0.6, 0.7, 1) if locked else GOLD))
                cards.add_widget(card)
            box.add_widget(cards)

    def show_case(self, n):
        self.case = n
        self.go("case")

    def skin_card(self, item, bottom, action=None):
        c = rarity_color(item)
        card = Card(color=(c[0] * 0.3, c[1] * 0.3, c[2] * 0.3, 1),
                    border=c, action=action)
        card.add_widget(picture(skin_texture(item)))
        card.add_widget(text(game.name_of(item), 12, 34))
        card.add_widget(text(bottom, 13, 20, GOLD))
        return card

    def page_case(self):
        case = game.CASES[self.case]
        s = self.state
        self.content.add_widget(text(f"Кейс «{case['name']}»", 24, 36, GOLD, 2))
        left = game.PITY - s["pity"].get(str(self.case), 0)
        self.content.add_widget(text(
            f"Возврат ~{game.rtp(self.case):.0%} · гарант редкого через "
            f"{max(left, 0) + 1}", 12, 20, CYAN))
        self.roulette = Roulette(self.case)
        self.content.add_widget(self.roulette)
        price = game.cost(s, self.case)
        self.content.add_widget(row(
            button(f"ОТКРЫТЬ  {price}" if price else "ОТКРЫТЬ БЕСПЛАТНО",
                   self.open_case, GREEN, 60, 18),
            button("Быстро: да" if s["fast"] else "Быстро: нет",
                   self.toggle_fast, PURPLE if s["fast"] else DIM, 60, 13),
            button("Батл", lambda: self.go("battle"), ORANGE, 60, 15),
            height=60))
        box = self.scroll()
        cards = grid(2, 140)
        for i in range(7, -1, -1):
            r = game.SLOTS[i]
            chance = case["odds"][r] / game.SLOTS.count(r)
            item = [self.case, i]
            cards.add_widget(self.skin_card(
                item, f"{game.value(item)} · {chance:.2g}%"))
        box.add_widget(cards)

    def toggle_fast(self):
        if not self.busy:
            self.state["fast"] = not self.state["fast"]
            self.save()
            self.render()

    def open_case(self):
        if self.busy or self.guide:
            return
        prize = game.open_case(self.state, self.case)
        if not prize:
            self.info.text = "Не хватает монет или уровня"
            return
        self.save()
        self.busy = True
        self.update_header()
        self.info.text = "Открываем..."
        self.roulette.on_step = lambda: self.play("tick")
        self.roulette.run(prize, lambda: self.opened(prize),
                          0.5 if self.state["fast"] else 3.0)

    def opened(self, prize):
        self.busy = False
        self.roulette.on_step = None
        self.play("win")
        new = self.rewards()
        self.save()
        self.update_header()
        self.nav.opacity, self.nav.disabled = 1, False
        self.info.text = new
        self.show_prize(prize)

    def popup(self, color, height=380):
        view = ModalView(size_hint=(0.88, None), height=dp(height),
                         background_color=(0, 0, 0, 0),
                         overlay_color=(0, 0, 0, 0.75))
        box = Card(color=rgb("1d1440"), border=color, padding=dp(12),
                   spacing=dp(8))
        view.add_widget(box)
        return view, box

    def show_prize(self, item):
        view, box = self.popup(rarity_color(item))
        rarity = game.RARITY[game.rarity_of(item)]
        box.add_widget(text(rarity[0].upper(), 26, 40, rarity[1], 2))
        box.add_widget(picture(skin_texture(item)))
        box.add_widget(text(game.name_of(item), 20, 56))
        box.add_widget(text(f"{game.value(item)} монет", 22, 36, GOLD))

        def sell():
            view.dismiss()
            self.sell(item)

        box.add_widget(row(button("Продать", sell, RED),
                           button("Забрать", view.dismiss, GREEN)))

        def closed(*_):
            # на экране кейса обновляем цену и счётчик гаранта
            if self.page == "case" and not self.busy:
                words = self.info.text
                self.render()
                self.info.text = words

        view.bind(on_dismiss=closed)
        view.open()

    # ---------- батл ----------
    def page_battle(self):
        case = game.CASES[self.case]
        self.content.add_widget(row(
            button("<", lambda: self.pick_case(-1), PURPLE),
            text(f"Батл: «{case['name']}»\n{case['price']} монет", 16),
            button(">", lambda: self.pick_case(1), PURPLE)))
        self.content.add_widget(text("Ты", 18, 28, CYAN))
        mine = Roulette(self.case)
        self.content.add_widget(mine)
        self.content.add_widget(text("Бот", 18, 28, PINK))
        bot = Roulette(self.case)
        self.content.add_widget(bot)
        self.content.add_widget(button(
            "В БОЙ!", lambda: self.fight(mine, bot), ORANGE, 66, 24))
        self.content.add_widget(Widget())

    def pick_case(self, step):
        if not self.busy:
            have = game.level(self.state)
            opened = [n for n, c in enumerate(game.CASES) if c["level"] <= have]
            at = opened.index(self.case) if self.case in opened else 0
            self.case = opened[(at + step) % len(opened)]
            self.render()

    def fight(self, mine_line, bot_line):
        if self.busy or self.guide:
            return
        result = game.battle(self.state, self.case)
        if not result:
            self.info.text = "Не хватает монет или уровня"
            return
        mine, bot, outcome = result
        self.save()
        self.busy = True
        self.update_header()
        self.info.text = "Идёт бой..."
        mine_line.on_step = lambda: self.play("tick")

        def finish():
            self.busy = False
            mine_line.on_step = None
            self.play("fail" if outcome == "lose" else "win")
            words = {"win": "ПОБЕДА! Оба скина твои",
                     "lose": "Бот победил, скин уходит ему",
                     "draw": "Ничья, твой скин остаётся у тебя"}[outcome]
            new = self.rewards()
            self.save()
            self.update_header()
            self.info.text = (words + "\n" + new).strip()

        mine_line.run(mine, lambda: None)
        bot_line.run(bot, finish)

    # ---------- мины ----------
    def page_mines(self):
        s = self.state
        current = s["mines"]
        if current:
            self.bet, self.mine_count = current["bet"], current["count"]
        head = (f"x{game.mines_multiplier(self.mine_count, len(current['open'])):.2f}"
                if current else "МИНЫ")
        self.content.add_widget(text(head, 34, 46, GOLD, 2))
        field = GridLayout(cols=5, spacing=dp(6))
        for n in range(game.CELLS):
            color, pic = PURPLE, None
            if current and n in current["open"]:
                color, pic = GREEN, "gem"
            elif not current and self.last_field:
                if n in self.last_field["bombs"]:
                    color, pic = RED, ("boom" if n == self.last_field["hit"]
                                       else "bomb")
                elif n in self.last_field["open"]:
                    color, pic = GREEN, "gem"
                else:
                    color = DIM
            tile = Card(color=color, action=lambda n=n: self.dig(n))
            holder = FloatLayout()
            if pic:
                holder.add_widget(emoji(pic, 36))
            tile.add_widget(holder)
            field.add_widget(tile)
        self.content.add_widget(field)
        if current:
            prize = game.mines_prize(s)
            self.content.add_widget(button(
                f"ЗАБРАТЬ  {prize}" if current["open"] else "Открой клетку",
                self.cash, GREEN if current["open"] else DIM, 60, 22))
            return
        self.content.add_widget(text("Ставка", 14, 20))
        self.content.add_widget(row(*[button(
            str(v), lambda v=v: self.choose("bet", v),
            ORANGE if v == self.bet else DIM, 44)
            for v in (100, 500, 2000, 10000)], height=44))
        self.content.add_widget(text("Сколько мин", 14, 20))
        self.content.add_widget(row(*[button(
            str(v), lambda v=v: self.choose("mine_count", v),
            RED if v == self.mine_count else DIM, 44)
            for v in (1, 3, 5, 10)], height=44))
        self.content.add_widget(button(
            "ИГРАТЬ", self.start_mines, GREEN, 60, 22))

    def choose(self, name, value):
        setattr(self, name, value)
        self.render()

    def start_mines(self):
        if self.guide:
            return
        if not game.mines_start(self.state, self.bet, self.mine_count):
            self.info.text = "Не хватает монет"
            return
        self.last_field = None
        self.done("Ищи алмазы!")

    def dig(self, n):
        current = self.state["mines"]
        if self.guide or not current:
            return
        snapshot = {"bombs": current["bombs"], "open": current["open"],
                    "hit": n}
        result = game.mines_open(self.state, n)
        if result is False:
            self.last_field = snapshot
            self.play("fail")
            self.done("БАБАХ! Ставка сгорела")
        elif result:
            self.play("gem")
            if len(current["open"]) == game.CELLS - current["count"]:
                self.cash()
            else:
                self.done("")

    def cash(self):
        current = self.state["mines"]
        if not current or not current["open"]:
            return
        self.last_field = {"bombs": current["bombs"],
                           "open": current["open"], "hit": -1}
        prize = game.mines_cash(self.state)
        self.play("win")
        self.done(f"Ты забрал {prize} монет!")

    # ---------- скины ----------
    def page_items(self):
        box = self.scroll()
        inv = self.state["inventory"]
        if not inv:
            box.add_widget(text("Скинов пока нет. Открой кейс!", 18, 80))
            box.add_widget(button("К кейсам", lambda: self.go("cases"), GREEN))
            return
        box.add_widget(button("Продать всё обычное и редкое",
                              self.sell_cheap, RED))
        for r in range(4):
            have = sum(1 for i in inv if game.rarity_of(i) == r)
            if have >= 5:
                box.add_widget(button(
                    f"Контракт: 5 шт. ({game.RARITY[r][0]}), есть {have}",
                    lambda r=r: self.contract(r), PURPLE))
        groups = {}
        for item in inv:
            groups[tuple(item)] = groups.get(tuple(item), 0) + 1
        ordered = sorted(groups, key=game.value, reverse=True)
        cards = grid(2, 140)
        for key in ordered[:60]:
            item = list(key)
            cards.add_widget(self.skin_card(
                item, f"{game.value(item)}  x{groups[key]}",
                lambda i=item: self.show_item(i)))
        box.add_widget(cards)
        if len(ordered) > 60:
            box.add_widget(text("Показаны 60 самых дорогих", 14, 30))

    def show_item(self, item):
        if self.guide:
            return
        view, box = self.popup(rarity_color(item), 440)
        box.add_widget(text(game.name_of(item), 20, 56))
        box.add_widget(picture(skin_texture(item)))

        def close_and(action):
            view.dismiss()
            action(item)

        box.add_widget(button(f"Продать за {game.value(item)}",
                              lambda: close_and(self.sell), RED))
        chance = game.craft_chance(item)
        if chance and self.state["inventory"].count(item) >= 2:
            box.add_widget(button(f"Крафт из двух, шанс {chance:.0%}",
                                  lambda: close_and(self.craft), ORANGE))
        box.add_widget(button("В апгрейдер",
                              lambda: close_and(self.open_upgrader), PURPLE))
        box.add_widget(button("Закрыть", view.dismiss, DIM))
        view.open()

    def sell(self, item):
        self.done(f"Продано за {game.sell(self.state, item)}")

    def craft(self, item):
        result = game.craft(self.state, item)
        if result:
            self.play("win")
            self.done("Крафт удался!")
            self.show_prize(result)
        elif result is False:
            self.play("fail")
            self.done("Не вышло: сгорел один из двух")

    def sell_cheap(self):
        cheap = [i for i in self.state["inventory"] if game.rarity_of(i) < 2]
        total = sum(game.sell(self.state, i) for i in cheap)
        self.done(f"Продано на {total} монет")

    def contract(self, rarity):
        result = game.contract(self.state, rarity)
        if result:
            self.play("win")
            self.done("Контракт выполнен!")
            self.show_prize(result)

    # ---------- апгрейдер ----------
    def open_upgrader(self, item):
        self.stake_items = [item]
        self.go("upgrade")

    def inventory_sorted(self):
        return sorted(self.state["inventory"], key=game.value, reverse=True)

    def page_upgrade(self):
        mine = self.inventory_sorted()
        # переносим выбранные скины на их места в списке
        chosen, self.stake = [], []
        for item in self.stake_items:
            for n, other in enumerate(mine):
                if other == item and n not in self.stake:
                    self.stake.append(n)
                    chosen.append(item)
                    break
        self.stake_items = chosen
        self.wheel = Wheel(size_hint_y=None, height=dp(190))
        self.content.add_widget(self.wheel)
        self.odds_label = text("", 15, 44)
        self.content.add_widget(self.odds_label)
        self.spin_card = button("ПРОКАЧАТЬ", self.spin, DIM, 54, 20)
        self.content.add_widget(self.spin_card)
        self.content.add_widget(row(
            button(f"Что ставишь (до {game.MAX_STAKE})",
                   lambda: self.switch(False),
                   DIM if self.picking_target else PURPLE, 44, 14),
            button("Что получить", lambda: self.switch(True),
                   PURPLE if self.picking_target else DIM, 44, 14),
            height=44))
        box = self.scroll()
        cards = grid(2, 140)
        self.cards = {}
        if self.picking_target:
            total = sum(game.value(i) for i in chosen)
            targets = sorted(
                ([c, i] for c in range(len(game.CASES)) for i in range(8)
                 if game.value([c, i]) > total), key=game.value)
            for item in targets[:30]:
                key = tuple(item)
                card = self.skin_card(item, f"{game.value(item)} монет",
                                      lambda i=item: self.choose_target(i))
                self.cards[key] = (card, item)
                cards.add_widget(card)
        else:
            if not mine:
                box.add_widget(text("Скинов нет, открой кейс", 16, 60))
            for n, item in enumerate(mine[:40]):
                card = self.skin_card(item, f"{game.value(item)} монет",
                                      lambda n=n: self.toggle_stake(n))
                self.cards[n] = (card, item)
                cards.add_widget(card)
        box.add_widget(cards)
        self.refresh_upgrade()

    def refresh_upgrade(self):
        """Обновляет круг и рамки, не прокручивая список наверх."""
        for key, (card, item) in self.cards.items():
            if self.picking_target:
                selected = item == self.target
            else:
                selected = key in self.stake
            card.border = GREEN if selected else rarity_color(item)
            c = rarity_color(item)
            card.color = (rgb("0f5a34") if selected
                          else (c[0] * 0.3, c[1] * 0.3, c[2] * 0.3, 1))
            card.paint()
        chance = game.upgrader_chance(self.stake_items, self.target)
        self.wheel.chance = chance
        total = sum(game.value(i) for i in self.stake_items)
        goal = (f"{game.name_of(self.target)}: {game.value(self.target)}"
                if self.target else "цель не выбрана")
        self.odds_label.text = (f"Шанс {chance:.1%}  ·  ставка {total}\n"
                                + goal)
        self.spin_card.color = GREEN if chance else DIM
        self.spin_card.paint()

    def switch(self, picking_target):
        if not self.busy:
            self.picking_target = picking_target
            self.render()

    def toggle_stake(self, n):
        if self.busy or self.guide:
            return
        if n in self.stake:
            self.stake.remove(n)
        elif len(self.stake) < game.MAX_STAKE:
            self.stake.append(n)
        mine = self.inventory_sorted()
        self.stake_items = [mine[i] for i in self.stake]
        self.refresh_upgrade()

    def choose_target(self, item):
        if not self.busy and not self.guide:
            self.target = item
            self.refresh_upgrade()

    def spin(self):
        if self.busy or self.guide:
            return
        stake, target = list(self.stake_items), self.target
        chance = game.upgrader_chance(stake, target)
        result = game.upgrader(self.state, stake, target)
        if not result:
            self.info.text = "Выбери скины и цель дороже ставки"
            return
        won, roll = result
        self.save()
        self.busy = True
        self.info.text = "Крутим..."
        self.wheel.chance = chance
        self.wheel.angle = 0
        spin = Animation(angle=360 * 5 + 360 * roll, duration=4,
                         t="out_quart")

        def finish(*_):
            self.busy = False
            self.stake, self.stake_items, self.target = [], [], None
            self.play("win" if won else "fail")
            self.done("Апгрейд удался!" if won
                      else "Не повезло, ставка сгорела")
            if won:
                self.show_prize(target)

        spin.bind(on_complete=finish)
        spin.start(self.wheel)

    # ---------- доход ----------
    def page_earn(self):
        s = self.state
        big = Card(color=ORANGE, border=GOLD, action=self.click)
        big.add_widget(emoji("click", 90))
        big.add_widget(text(f"КЛИК +{game.click_value(s)}", 36, 60, outline=2))
        self.content.add_widget(big)
        self.content.add_widget(button(
            f"Усилить клик: {game.price_of(s, 'power')}",
            lambda: self.buy("power"), BLUE))
        self.content.add_widget(button(
            f"Майнер +{s['miner'] * 5}/сек, улучшить: "
            f"{game.price_of(s, 'miner')}", lambda: self.buy("miner"), PURPLE))
        self.content.add_widget(button("Ежедневный бонус", self.bonus, GREEN))

    def click(self):
        game.click(self.state)
        new = self.rewards()
        if new:
            self.info.text = new
        self.update_header()

    def buy(self, what):
        ok = game.buy(self.state, what)
        self.done("Куплено!" if ok else "Не хватает монет")

    def bonus(self):
        today = datetime.date.today()
        yesterday = today - datetime.timedelta(days=1)
        reward = game.daily_bonus(self.state, str(today), str(yesterday))
        self.done(f"Бонус +{reward}, серия: {self.state['streak']}"
                  if reward else "Сегодня бонус уже получен")

    # ---------- профиль ----------
    def page_profile(self):
        s = self.state
        box = self.scroll()
        total = sum(len(c["items"]) for c in game.CASES)
        stats = grid(2, 76)
        for title, value, color in (
                ("Открыто кейсов", s["opened"], BLUE),
                ("Скинов найдено", f"{len(s['found'])}/{total}", PURPLE),
                ("Побед в батлах", s["battle_wins"], ORANGE),
                ("Побед в минах", s["mine_wins"], RED)):
            card = Card(color=color)
            card.add_widget(text(str(value), 24))
            card.add_widget(text(title, 12, 20))
            stats.add_widget(card)
        box.add_widget(stats)
        if s["history"]:
            box.add_widget(text("Последние дропы", 22, 40, GOLD, 2))
            last = grid(3, 100)
            for item in s["history"][:12]:
                last.add_widget(self.skin_card(item, f"{game.value(item)}"))
            box.add_widget(last)
        box.add_widget(text(f"Собрано наборов: {len(s['sets'])}/"
                            f"{len(game.CASES)}", 16, 30, CYAN))
        box.add_widget(text("Достижения", 22, 40, GOLD, 2))
        for key, title, stat, need, reward in game.ACHIEVEMENTS:
            have = min(game.progress(s, stat), need)
            done = key in s["done"]
            card = Card(color=GREEN if done else PANEL, size_hint_y=None,
                        height=dp(62), spacing=dp(4))
            card.add_widget(text(
                f"{title}: {'готово' if done else f'{have}/{need}'}"
                f"  (+{reward})", 13))
            bar = Bar(GOLD, size_hint_y=None, height=dp(8))
            bar.value = have / need
            card.add_widget(bar)
            box.add_widget(card)
        box.add_widget(text(
            "Значки: Twemoji, CC-BY 4.0 · Шрифт: Fira Sans, OFL", 11, 30,
            (1, 1, 1, 0.5)))

    # ---------- время и сохранение ----------
    def tick(self, _):
        game.refresh(self.state, datetime.date.today())
        if self.state["miner"]:
            self.state["coins"] += self.state["miner"] * 5
            if not self.busy and not self.loading:
                self.update_header()
        self.ticks += 1
        if self.ticks % 10 == 0:
            self.save()

    def load(self):
        try:
            with open(self.path, encoding="utf-8") as f:
                self.state.update(json.load(f))
        except (OSError, ValueError):
            pass

    def save(self):
        with open(self.path, "w", encoding="utf-8") as f:
            json.dump(self.state, f)

    def on_pause(self):
        self.save()
        return True

    def on_stop(self):
        self.save()


if __name__ == "__main__":
    CaseGame().run()
