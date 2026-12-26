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
from kivy.graphics import (Color, Ellipse, Line, PopMatrix, PushMatrix,
                           Rectangle, RoundedRectangle, Rotate, Triangle)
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


FONTS = {}
for _name, _file in (("Roboto", "font.ttf"), ("Title", "title.ttf"),
                     ("Speech", "speech.ttf")):
    if os.path.exists(local(_file)):
        LabelBase.register(_name, fn_regular=local(_file),
                           fn_bold=local(_file))
        FONTS[_name] = _name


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
    ("menu", "Привет! Я Воксес, твой инструктор. Покажу, что тут к чему."),
    ("cases", "Тут кейсы со скинами и 6 ножевых. Новые открываются "
              "с уровнем."),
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

_sheets = {}


def cell(col, row, name="skins.png"):
    """Кусок общей картинки (клетка 256x128)."""
    if name not in _sheets:
        _sheets[name] = CoreImage(local(name)).texture
    sheet = _sheets[name]
    return sheet.get_region(col * 256, sheet.height - (row + 1) * 128,
                            256, 128)


# порядок значков в icons.png (4 в ряд, клетка 256x256)
ICON_ORDER = ("cases mines battle items earn profile menu coin gem school "
              "sound mute boom upgrade click bomb").split()


def square(col, row):
    """Один значок из общей картинки."""
    if "icons.png" not in _sheets:
        _sheets["icons.png"] = CoreImage(local("icons.png")).texture
    sheet = _sheets["icons.png"]
    return sheet.get_region(col * 256, sheet.height - (row + 1) * 256,
                            256, 256)


def skin_texture(item):
    if game.CASES[item[0]]["knife"]:
        return cell(item[1], item[0] - game.FIRST_KNIFE, "knives.png")
    return cell(item[1], item[0])


def crate_texture(case):
    if game.CASES[case]["knife"]:
        return cell(case - game.FIRST_KNIFE, 6, "knives.png")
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


def text(value, size=16, height=None, color=(1, 1, 1, 1), outline=1.5,
         font=None):
    # крупные надписи пишем заголовочным шрифтом
    font = font or ("Title" if size >= 17 else "Roboto")
    label = Label(text=value, font_size=sp(size), halign="center",
                  font_name=FONTS.get(font, "Roboto"),
                  valign="middle", color=color, outline_width=int(dp(outline)),
                  outline_color=(0, 0, 0, 1))
    if height:
        label.size_hint_y = None
        label.height = dp(height)
    label.bind(size=lambda w, s: setattr(w, "text_size", s))
    return label


def emoji(name, size=36):
    if name in ICON_ORDER and os.path.exists(local("icons.png")):
        n = ICON_ORDER.index(name)
        return Image(texture=square(n % 4, n // 4), size_hint=(None, None),
                     size=(dp(size), dp(size)), fit_mode="contain",
                     pos_hint={"center_x": 0.5, "center_y": 0.5})
    path = local("assets", game.ICONS[name] + ".png")
    if not os.path.exists(path):
        return Widget(size_hint=(None, None), size=(dp(size), dp(size)))
    return Image(source=path, size_hint=(None, None),
                 size=(dp(size), dp(size)), fit_mode="contain",
                 pos_hint={"center_x": 0.5, "center_y": 0.5})


def picture(texture, **kw):
    return Image(texture=texture, fit_mode="contain", **kw)


_shade = None


def shade():
    """Мягкий градиент для плиток: сверху светлее."""
    global _shade
    if _shade is None:
        _shade = gradient((1, 1, 1), (0.68, 0.68, 0.72))
    return _shade


class Card(ButtonBehavior, BoxLayout):
    """Цветная скруглённая плитка с рамкой, на неё можно нажимать."""

    def __init__(self, color=PANEL, border=None, action=None, sound="tap",
                 **kw):
        kw.setdefault("padding", dp(6))
        kw.setdefault("orientation", "vertical")
        super().__init__(**kw)
        self.color = color
        self.border = border
        self.action = action
        self.sound = sound
        self.bind(pos=self.paint, size=self.paint, state=self.paint)

    def paint(self, *_):
        r = dp(16)
        down = self.state == "down" and self.action
        lip = dp(1) if down else dp(5)
        c = list(self.color)
        edge = [v * 0.5 for v in c[:3]] + [c[3]]
        face = (self.x, self.y + lip)
        size = (self.width, self.height - lip - (dp(4) if down else 0))
        self.canvas.before.clear()
        with self.canvas.before:
            Color(0, 0, 0, 0.35)
            RoundedRectangle(pos=(self.x, self.y - dp(3)), size=self.size,
                             radius=[r])
            Color(*edge)
            RoundedRectangle(pos=self.pos, size=(self.width, size[1] + lip),
                             radius=[r])
            Color(*c)
            RoundedRectangle(pos=face, size=size, radius=[r],
                             texture=shade())
            Color(*(self.border or (1, 1, 1, 0.18)))
            Line(rounded_rectangle=(face[0], face[1], size[0], size[1], r),
                 width=dp(1.5) if self.border else dp(1))

    def on_release(self):
        if self.action:
            if self.sound:
                App.get_running_app().play(self.sound)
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


class Rays(Widget):
    """Вращающиеся лучи за главной картинкой."""

    def __init__(self, color=GOLD, alpha=0.13, **kw):
        super().__init__(**kw)
        self.tint = color[:3] + (alpha,)
        self.turn = None
        self.shown = False
        self.bind(pos=self.paint, size=self.paint)
        self.event = Clock.schedule_interval(self.spin, 1 / 30)

    def paint(self, *_):
        x, y = self.center
        r = min(self.width, self.height) * 0.62
        self.canvas.clear()
        with self.canvas:
            PushMatrix()
            self.turn = Rotate(origin=(x, y), angle=0)
            Color(*self.tint)
            for n in range(12):
                a, b = math.radians(n * 30), math.radians(n * 30 + 13)
                Triangle(points=[x, y, x + r * math.cos(a), y + r * math.sin(a),
                                 x + r * math.cos(b), y + r * math.sin(b)])
            PopMatrix()

    def spin(self, dt):
        # после ухода с экрана останавливаем таймер
        if self.get_root_window() is None:
            return not self.shown
        self.shown = True
        if self.turn:
            self.turn.angle = (self.turn.angle + dt * 18) % 360
        return True


class Sparks(Widget):
    """Медленно летящие огоньки на фоне."""

    def __init__(self, count=28, **kw):
        super().__init__(**kw)
        self.dots = []
        with self.canvas:
            for _ in range(count):
                color = random.choice((GOLD, CYAN, PINK))
                Color(*color[:3], random.uniform(0.12, 0.4))
                size = dp(random.uniform(3, 8))
                self.dots.append([Ellipse(size=(size, size), pos=(-99, -99)),
                                  random.random(), random.random(),
                                  random.uniform(0.02, 0.08)])
        Clock.schedule_interval(self.move, 1 / 30)

    def move(self, dt):
        for dot in self.dots:
            shape, x, y, speed = dot
            dot[2] = (y + speed * dt) % 1
            shape.pos = (self.x + x * self.width, self.y + dot[2] * self.height)


class Showcase(Image):
    """Витрина на главном экране: ножи сменяют друг друга."""

    def __init__(self, **kw):
        self.number = random.randrange(48)
        super().__init__(texture=self.knife(), fit_mode="contain", **kw)
        self.shown = False
        Clock.schedule_interval(self.change, 1.8)

    def knife(self):
        return cell(self.number % 8, self.number // 8, "knives.png")

    def change(self, _):
        if self.get_root_window() is None:
            return not self.shown
        self.shown = True

        def swap(*_):
            self.number = (self.number + 9) % 48
            self.texture = self.knife()
            Animation(opacity=1, duration=0.25).start(self)

        fade = Animation(opacity=0, duration=0.25)
        fade.bind(on_complete=swap)
        fade.start(self)
        return True


def pulse(widget, size):
    """Плавное «дыхание» надписи."""
    anim = (Animation(font_size=sp(size + 4), duration=0.8, t="in_out_sine")
            + Animation(font_size=sp(size), duration=0.8, t="in_out_sine"))
    anim.repeat = True
    anim.start(widget)


class Roulette(StencilView):
    """Лента скинов, которая прокручивается и встаёт на выигрыше."""
    offset = NumericProperty(0)
    WIN = 34
    START = 3
    STEP = 140

    def __init__(self, case, **kw):
        kw.setdefault("offset", self.START * dp(self.STEP))
        super().__init__(size_hint_y=None, height=dp(104), **kw)
        self.case = case
        self.spun = False
        self.strip = [self.random_item(case) for _ in range(40)]
        self.last = -1
        self.on_step = None
        self.bind(pos=self.draw, size=self.draw, offset=self.draw)

    @staticmethod
    def random_item(case):
        return game.random_item(case, game.roll_rarity(case))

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

    def run(self, prize, finished):
        if self.spun:
            # перематываем в начало, сохраняя то, что сейчас на экране
            shown = self.strip[self.WIN - self.START:self.WIN + self.START + 1]
            self.strip = [self.random_item(self.case) for _ in range(40)]
            self.strip[:len(shown)] = shown
            self.offset = self.START * dp(self.STEP)
            self.last = self.START
        self.spun = True
        self.strip[self.WIN] = prize
        animation = Animation(offset=self.WIN * dp(self.STEP), duration=4.5,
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


class Mascot(Widget):
    """Инструктор: вылетает снизу и встаёт всегда на одно и то же место."""
    pop = NumericProperty(0)

    def __init__(self, path, **kw):
        super().__init__(**kw)
        self.picture = CoreImage(path).texture
        self.bind(pos=self.paint, size=self.paint, pop=self.paint)

    def paint(self, *_):
        ratio = self.picture.width / self.picture.height
        height = min(self.height, self.width / ratio)
        k = 0.4 + 0.6 * self.pop
        w, h = height * ratio * k, height * k
        self.canvas.clear()
        with self.canvas:
            Color(1, 1, 1, max(0, min(1, self.pop * 1.5)))
            RoundedRectangle(
                texture=self.picture, size=(w, h), radius=[dp(18)],
                pos=(self.center_x - w / 2,
                     self.y - (1 - self.pop) * self.height))

    def fly(self):
        Animation.cancel_all(self, "pop")
        self.pop = 0
        Animation(pop=1, duration=0.55, t="out_back").start(self)


class Loading(FloatLayout):
    """Стартовый экран: загрузка, потом кнопка «Играть»."""

    def __init__(self, finished, **kw):
        super().__init__(**kw)
        with self.canvas.before:
            Color(1, 1, 1, 1)
            back = Rectangle(texture=gradient(rgb("3a1478"), rgb("0a0618")))
        self.bind(size=lambda w, s: setattr(back, "size", s))
        self.add_widget(Rays(alpha=0.1))
        self.add_widget(Sparks(40))
        box = BoxLayout(orientation="vertical", padding=dp(30),
                        spacing=dp(12), size_hint=(1, 0.82),
                        pos_hint={"center_x": 0.5, "center_y": 0.5})
        title = text("КЕЙС БУМ", 48, 74, GOLD, 3)
        box.add_widget(title)
        pulse(title, 48)
        box.add_widget(picture(crate_texture(10)))
        box.add_widget(Showcase(size_hint_y=None, height=dp(110)))
        self.bottom = BoxLayout(orientation="vertical", spacing=dp(10),
                                size_hint_y=None, height=dp(74))
        self.status = text("Точим ножи...", 16, 30, CYAN)
        bar = Bar(PINK, size_hint_y=None, height=dp(18))
        self.bottom.add_widget(self.status)
        self.bottom.add_widget(bar)
        box.add_widget(self.bottom)
        box.add_widget(text("@Eclipse_cfg", 14, 30, (1, 1, 1, 0.6)))
        self.add_widget(box)
        self.finished = finished
        fill = Animation(value=1, duration=2.2, t="in_out_sine")
        fill.bind(on_complete=lambda *_: self.ready())
        fill.start(bar)

    def ready(self):
        self.bottom.clear_widgets()
        self.bottom.add_widget(button("ИГРАТЬ", self.finished, GREEN, 70, 28))

    def on_touch_down(self, touch):
        super().on_touch_down(touch)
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
        self.shown_level = game.level(self.state)

        base = FloatLayout()
        with base.canvas.before:
            Color(1, 1, 1, 1)
            back = Rectangle(texture=gradient(rgb("2b1263"), rgb("080512")))
        base.bind(size=lambda w, s: setattr(back, "size", s))
        base.add_widget(Sparks())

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
        nav = row(height=72)
        nav.padding = dp(5)
        with nav.canvas.before:
            Color(0, 0, 0, 0.4)
            plate = RoundedRectangle(radius=[dp(22)])
        nav.bind(pos=lambda w, v: setattr(plate, "pos", v),
                 size=lambda w, v: setattr(plate, "size", v))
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
        self.play_music()
        if not self.state["tutorial"]:
            self.start_tutorial()

    # ---------- общее ----------
    def make_sounds(self):
        """Все звуки и музыка синтезируются сами, файлы не нужны."""
        rate = 22050

        def tone(freq, length, volume=0.3, slide=1.0, noise=0.0):
            count = int(rate * length)
            phase, out = 0.0, []
            for i in range(count):
                k = i / count
                phase += 2 * math.pi * freq * slide ** k / rate
                wave_ = math.sin(phase) + 0.3 * math.sin(2 * phase)
                wave_ = wave_ * (1 - noise) + random.uniform(-1, 1) * noise
                env = min(1, i / 120) * (1 - k) ** 2
                out.append(volume * env * wave_)
            return out

        def chord(*notes, length=0.12, last=0.4):
            out = []
            for n, f in enumerate(notes):
                out += tone(f, last if n == len(notes) - 1 else length)
            return out

        def music():
            step = int(rate * 0.25)
            out = [0.0] * (step * 32)
            roots = (220.0, 174.6, 261.6, 196.0)
            tune = (1, 1.5, 2, 1.5, 2.4, 2, 1.5, 2)
            for bar, root in enumerate(roots):
                for n, k in enumerate(tune):
                    start = (bar * 8 + n) * step
                    for i, v in enumerate(tone(root * k, 0.25, 0.16)):
                        out[start + i] += v
                    if n % 4 == 0:
                        for i, v in enumerate(tone(root / 2, 0.5, 0.22)):
                            out[start + i] += v
            return out

        makers = {
            "tap": lambda: tone(520, 0.06, 0.22, 1.5),
            "tick": lambda: tone(900, 0.03, 0.25, 0.7, 0.25),
            "open": lambda: tone(160, 0.45, 0.35, 5, 0.15),
            "win": lambda: chord(523, 659, 784),
            "epic": lambda: chord(523, 659, 784, 1047, 784, 1319, last=0.7),
            "fail": lambda: tone(260, 0.5, 0.35, 0.35),
            "gem": lambda: chord(1319, 1760, length=0.05, last=0.18),
            "boom": lambda: tone(90, 0.7, 0.6, 0.4, 0.7),
            "coin": lambda: chord(988, 1319, length=0.04, last=0.12),
            "spin": lambda: tone(220, 0.8, 0.22, 3.5),
            "level": lambda: chord(392, 523, 659, 784, 1047, last=0.6),
            "pop": lambda: tone(280, 0.16, 0.35, 3),
            "music": music,
        }
        sounds = {}
        for name, make in makers.items():
            path = os.path.join(self.user_data_dir, f"s2_{name}.wav")
            if not os.path.exists(path):
                data = [int(32000 * max(-1, min(1, v))) for v in make()]
                with wave.open(path + ".tmp", "wb") as f:
                    f.setnchannels(1)
                    f.setsampwidth(2)
                    f.setframerate(rate)
                    f.writeframes(struct.pack(f"<{len(data)}h", *data))
                os.replace(path + ".tmp", path)
            sounds[name] = SoundLoader.load(path)
        if sounds["music"]:
            sounds["music"].loop = True
            sounds["music"].volume = 0.3
        return sounds

    def play(self, name):
        sound = self.sounds.get(name)
        if self.state["sound"] and sound:
            sound.stop()
            sound.play()

    def play_music(self):
        music = self.sounds.get("music")
        if not music:
            return
        if self.state["music"] and not self.loading:
            if music.state != "play":
                music.play()
        else:
            music.stop()

    def update_header(self):
        s = self.state
        self.coins.text = str(s["coins"])
        self.level.text = f"Уровень {game.level(s)}  ·  {s['xp'] % 100}/100"
        if game.level(s) > self.shown_level and not self.busy:
            self.shown_level = game.level(s)
            self.play("level")
        self.xp.value = s["xp"] % 100 / 100

    def done(self, message):
        new = game.check_achievements(self.state)
        if new:
            message += "\nДостижение: " + ", ".join(new)
        self.save()
        self.render()
        self.info.text = message

    def go(self, page):
        if not self.busy:
            self.page = page
            self.info.text = ""
            self.render()

    def on_key(self, window, key, *args):
        if key != 27 or self.loading:
            return False
        if self.guide:
            return True
        if self.page == "menu":
            return False
        self.go("cases" if self.page == "case" else "menu")
        return True

    def render(self):
        self.update_header()
        for page, tab in self.tabs.items():
            tab.color = PURPLE if page == self.page else PANEL
            tab.border = GOLD if page == self.page else None
            tab.paint()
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
        box = self.scroll()
        title = text("КЕЙС БУМ", 44, 66, GOLD, 3)
        box.add_widget(title)
        pulse(title, 44)
        hero = Card(color=rgb("3b1d8f"), border=PINK, action=lambda:
                    self.go("cases"), size_hint_y=None, height=dp(250))
        stage = FloatLayout()
        for w in (Rays(), picture(crate_texture(10), size_hint=(0.8, 0.8),
                                  pos_hint={"center_x": 0.5, "top": 1}),
                  Showcase(size_hint=(0.75, 0.42),
                           pos_hint={"center_x": 0.5, "y": 0})):
            if isinstance(w, Rays):
                w.pos_hint = {"x": 0, "y": 0}
            stage.add_widget(w)
        hero.add_widget(stage)
        hero.add_widget(text("ОТКРЫТЬ КЕЙСЫ", 26, 42, GOLD, 2))
        box.add_widget(hero)
        if self.state["bonus_day"] != str(datetime.date.today()):
            box.add_widget(button("ЗАБРАТЬ ЕЖЕДНЕВНЫЙ БОНУС", self.bonus,
                                  GREEN, 60, 18))
        knives = Card(color=rgb("7a1030"), border=GOLD, size_hint_y=None,
                      height=dp(90), orientation="horizontal",
                      action=lambda: self.go("cases"))
        knives.add_widget(picture(crate_texture(game.FIRST_KNIFE)))
        knives.add_widget(text("НОЖЕВЫЕ КЕЙСЫ\n48 ножей", 18, color=GOLD))
        knives.add_widget(picture(cell(1, 3, "knives.png")))
        box.add_widget(knives)
        tiles = grid(2, 96)
        sound = "sound" if self.state["sound"] else "mute"
        for title, pic, color, action in (
                ("Апгрейд", "upgrade", rgb("0e8f9c"),
                 lambda: self.go("upgrade")),
                ("Мины", "mines", RED, lambda: self.go("mines")),
                ("Батл", "battle", ORANGE, lambda: self.go("battle")),
                ("Мои скины", "items", GREEN, lambda: self.go("items")),
                ("Доход", "earn", rgb("c28a00"), lambda: self.go("earn")),
                ("Профиль", "profile", rgb("5a4a9a"),
                 lambda: self.go("profile")),
                ("Обучение", "school", BLUE, self.start_tutorial),
                ("Звук: вкл" if self.state["sound"] else "Звук: выкл",
                 sound, PURPLE, self.toggle_sound),
                ("Музыка: вкл" if self.state["music"] else "Музыка: выкл",
                 sound if self.state["music"] else "mute", PINK,
                 self.toggle_music)):
            tile = Card(color=color, action=action)
            tile.add_widget(emoji(pic, 46))
            tile.add_widget(text(title, 17, 26))
            tiles.add_widget(tile)
        box.add_widget(tiles)

    def toggle_sound(self):
        self.state["sound"] = not self.state["sound"]
        self.save()
        self.render()

    def toggle_music(self):
        self.state["music"] = not self.state["music"]
        self.play_music()
        self.save()
        self.render()

    def start_tutorial(self):
        if self.busy or self.guide:
            return
        self.guide = ModalView(size_hint=(0.96, None), height=dp(480),
                               pos_hint={"y": 0.02}, auto_dismiss=False,
                               background_color=(0, 0, 0, 0),
                               overlay_color=(0, 0, 0, 0.35))
        self.guide_box = Card(color=rgb("1d1440"), border=GOLD,
                              padding=dp(12), spacing=dp(8))
        self.guide.add_widget(self.guide_box)
        # окно собирается один раз, дальше меняется только реплика
        self.mascot = None
        if os.path.exists(local("voxes.png")):
            self.mascot = Mascot(local("voxes.png"), size_hint_y=None,
                                 height=dp(230))
            self.guide_box.add_widget(self.mascot)
        self.guide_box.add_widget(text("Воксес", 26, 34, GOLD, 2))
        bubble = Card(color=rgb("372a75"), padding=dp(10))
        self.words = text("", 17, font="Speech", outline=1)
        bubble.add_widget(self.words)
        self.guide_box.add_widget(bubble)
        self.next_button = button("Далее", self.next_step, GREEN)
        self.guide_box.add_widget(row(
            button("Пропустить", self.end_tutorial, DIM), self.next_button))
        self.show_step(0)
        self.guide.open()

    def next_step(self):
        if self.guide:
            self.show_step(self.step + 1)

    def show_step(self, n):
        if n >= len(TUTORIAL):
            self.end_tutorial()
            return
        self.step = n
        page, words = TUTORIAL[n]
        self.go(page)
        self.words.text = words
        self.words.opacity = 0
        Animation(opacity=1, duration=0.35).start(self.words)
        self.next_button.children[0].text = (
            "Играть!" if n == len(TUTORIAL) - 1 else "Далее")
        if self.mascot:
            self.mascot.fly()
        self.play("pop")

    def end_tutorial(self):
        if not self.guide:
            return
        self.guide.dismiss()
        self.guide = None
        self.state["tutorial"] = True
        self.save()
        self.go("menu")

    # ---------- кейсы ----------
    def page_cases(self):
        box = self.scroll()
        for title, knife in (("НОЖЕВЫЕ КЕЙСЫ", True),
                             ("ОРУЖЕЙНЫЕ КЕЙСЫ", False)):
            box.add_widget(text(title, 22, 40, GOLD, 2))
            box.add_widget(self.case_grid(knife))

    def case_grid(self, knife):
        cards = grid(2, 156)
        for n, case in enumerate(game.CASES):
            if case["knife"] != knife:
                continue
            locked = game.level(self.state) < case["level"]
            card = Card(color=DIM if locked else PANEL,
                        border=None if locked else
                        game.RARITY[1 + n % 4][1],
                        action=lambda n=n: self.show_case(n))
            card.add_widget(picture(crate_texture(n)))
            card.add_widget(text(case["name"], 16, 24))
            card.add_widget(text(
                f"нужен {case['level']} уровень" if locked
                else f"{case['price']} монет", 14, 22,
                (0.6, 0.6, 0.7, 1) if locked else GOLD))
            cards.add_widget(card)
        return cards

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
        self.content.add_widget(text(f"Кейс «{case['name']}»", 24, 36, GOLD, 2))
        self.roulette = Roulette(self.case)
        self.content.add_widget(self.roulette)
        self.content.add_widget(row(
            button(f"ОТКРЫТЬ  {case['price']}", self.open_case, GREEN, 60, 20),
            button("Батл", lambda: self.go("battle"), ORANGE, 60),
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
        self.play("open")
        self.roulette.on_step = lambda: self.play("tick")
        self.roulette.run(prize, lambda: self.opened(prize))

    def opened(self, prize):
        self.busy = False
        self.roulette.on_step = None
        self.play("epic" if game.rarity_of(prize) >= 3 else "win")
        new = game.check_achievements(self.state)
        self.save()
        self.update_header()
        self.info.text = "Достижение: " + ", ".join(new) if new else ""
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
        view, box = self.popup(rarity_color(item), 420)
        rarity = game.RARITY[game.rarity_of(item)]
        box.add_widget(text(rarity[0].upper(), 26, 40, rarity[1], 2))
        stage = FloatLayout()
        stage.add_widget(Rays(rarity[1], 0.35, pos_hint={"x": 0, "y": 0}))
        stage.add_widget(picture(skin_texture(item),
                                 pos_hint={"x": 0, "y": 0}))
        box.add_widget(stage)
        box.add_widget(text(game.name_of(item), 20, 56))
        box.add_widget(text(f"{game.value(item)} монет", 22, 36, GOLD))

        sold = []

        def sell():
            if not sold:
                sold.append(True)
                view.dismiss()
                self.sell(item)

        box.add_widget(row(button("Продать", sell, RED),
                           button("Забрать", view.dismiss, GREEN)))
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
            opened = game.unlocked(self.state)
            if self.case in opened:
                at = opened.index(self.case) + step
            else:
                at = 0
            self.case = opened[at % len(opened)]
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
        self.play("open")
        mine_line.on_step = lambda: self.play("tick")

        def finish():
            self.busy = False
            mine_line.on_step = None
            self.play("fail" if outcome == "lose" else "win")
            words = {"win": "ПОБЕДА! Оба скина твои",
                     "lose": "Бот победил, скин уходит ему",
                     "draw": "Ничья, твой скин остаётся у тебя"}[outcome]
            new = game.check_achievements(self.state)
            self.save()
            self.update_header()
            self.info.text = words + (
                "\nДостижение: " + ", ".join(new) if new else "")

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
            self.play("boom")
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
        view, box = self.popup(rarity_color(item))
        box.add_widget(text(game.name_of(item), 20, 56))
        box.add_widget(picture(skin_texture(item)))

        used = []

        def close_and(action):
            if not used:
                used.append(True)
                view.dismiss()
                action(item)

        box.add_widget(button(f"Продать за {game.value(item)}",
                              lambda: close_and(self.sell), RED))
        box.add_widget(button("В апгрейдер",
                              lambda: close_and(self.open_upgrader), PURPLE))
        box.add_widget(button("Закрыть", view.dismiss, DIM))
        view.open()

    def sell(self, item):
        self.play("coin")
        self.done(f"Продано за {game.sell(self.state, item)}")

    def sell_cheap(self):
        cheap = [i for i in self.state["inventory"] if game.rarity_of(i) < 2]
        total = sum(game.sell(self.state, i) for i in cheap)
        self.play("coin")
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
            for n, item in enumerate(mine):
                if n >= 40 and n not in self.stake:
                    continue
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
        self.play("spin")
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
        big = Card(color=ORANGE, border=GOLD, action=self.click, sound="coin")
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
        if game.check_achievements(self.state):
            self.info.text = "Получено достижение!"
        self.update_header()

    def buy(self, what):
        ok = game.buy(self.state, what)
        self.done("Куплено!" if ok else "Не хватает монет")

    def bonus(self):
        today = datetime.date.today()
        yesterday = today - datetime.timedelta(days=1)
        reward = game.daily_bonus(self.state, str(today), str(yesterday))
        if reward:
            self.play("level")
        self.done(f"Бонус +{reward}, дней подряд: {self.state['streak']}"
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
            "Шрифты: Montserrat, Comic Relief, OFL", 11, 30,
            (1, 1, 1, 0.5)))

    # ---------- время и сохранение ----------
    def tick(self, _):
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
                data = json.load(f)
            if not isinstance(data, dict):
                raise ValueError("bad save")
            self.state.update(data)
        except OSError:
            pass
        except ValueError:
            # повреждённый файл откладываем, чтобы не затереть его новым
            os.replace(self.path, self.path + ".bad")

    def save(self):
        # сначала во временный файл: сбой при записи не убьёт прогресс
        temp = self.path + ".tmp"
        with open(temp, "w", encoding="utf-8") as f:
            json.dump(self.state, f)
        os.replace(temp, self.path)

    def on_pause(self):
        self.save()
        if self.sounds.get("music"):
            self.sounds["music"].stop()
        return True

    def on_resume(self):
        self.play_music()

    def on_stop(self):
        self.save()


if __name__ == "__main__":
    CaseGame().run()
