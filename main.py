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
from kivy.core.window import Window
from kivy.graphics import Color, Rectangle, RoundedRectangle
from kivy.metrics import dp, sp
from kivy.properties import NumericProperty
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.image import Image
from kivy.uix.label import Label
from kivy.uix.modalview import ModalView
from kivy.uix.scrollview import ScrollView
from kivy.uix.stencilview import StencilView

import game

HERE = os.path.dirname(os.path.abspath(__file__))
AVATAR = os.path.join(HERE, "voxes.png")
GOLD = (1, 0.8, 0.3, 1)

# вкладка, которую показать, и слова Воксеса
TUTORIAL = [
    ("menu", "Привет! Я Воксес, твой инструктор. Покажу, что тут к чему."),
    ("cases", "Это кейсы, их 20. Новые открываются с ростом уровня."),
    ("case", "Внутри кейса видно все предметы и шансы. Жми «Открыть»."),
    ("items", "Здесь твои вещи: их можно продать, улучшить или обменять "
              "по контракту. При неудачном апгрейде предмет сгорает."),
    ("earn", "Кончились монеты? Кликай, нанимай майнера и бери бонус."),
    ("profile", "Тут достижения и коллекция. Все монеты игровые. Удачи!"),
]


def picture(code):
    path = os.path.join(HERE, "assets", code + ".png")
    return path if os.path.exists(path) else None


def text(value, size=16, height=32, color=(1, 1, 1, 1)):
    label = Label(text=value, font_size=sp(size), halign="center",
                  valign="middle", color=color,
                  size_hint_y=None, height=dp(height))
    label.bind(size=lambda w, s: setattr(w, "text_size", s))
    return label


def button(value, action, height=52, color=(0.35, 0.4, 0.6, 1)):
    b = Button(text=value, font_size=sp(15), halign="center",
               background_color=color, size_hint_y=None, height=dp(height))
    b.bind(on_release=lambda *_: action())
    return b


def row(*widgets, height=52):
    box = BoxLayout(size_hint_y=None, height=dp(height), spacing=dp(4))
    for w in widgets:
        box.add_widget(w)
    return box


def icon(code, size=52):
    source = picture(code) if code else None
    if not source:
        return Label(text="?", font_size=sp(24),
                     size_hint=(None, None), size=(dp(size), dp(size)))
    return Image(source=source, size_hint=(None, None),
                 size=(dp(size), dp(size)))


class Roulette(StencilView):
    """Лента предметов, которая прокручивается и встаёт на выигрыше."""
    offset = NumericProperty(0)
    WIN = 34

    def __init__(self, case, **kw):
        super().__init__(size_hint_y=None, height=dp(110), **kw)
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
        step = dp(100)
        self.canvas.clear()
        with self.canvas:
            for n, item in enumerate(self.strip):
                x = self.center_x - dp(48) + n * step - self.offset
                if x + step < self.x or x > self.right:
                    continue
                Color(*game.RARITY[game.rarity_of(item)][1])
                RoundedRectangle(pos=(x, self.y + dp(7)),
                                 size=(dp(96), dp(96)), radius=[dp(14)])
                source = picture(game.code_of(item))
                if source:
                    Color(1, 1, 1, 1)
                    Rectangle(source=source, size=(dp(72), dp(72)),
                              pos=(x + dp(12), self.y + dp(19)))
            Color(*GOLD)
            Rectangle(pos=(self.center_x - dp(2), self.y),
                      size=(dp(4), self.height))
        current = int(self.offset / step + 0.5)
        if current != self.last:
            self.last = current
            if self.on_step:
                self.on_step()

    def run(self, prize, finished):
        self.strip[self.WIN] = prize
        animation = Animation(offset=self.WIN * dp(100), duration=4.5,
                              t="out_quart")
        animation.bind(on_complete=lambda *_: finished())
        animation.start(self)


class CaseGame(App):
    def build(self):
        self.title = "Кейс Бум"
        self.path = os.path.join(self.user_data_dir, "save2.json")
        self.state = game.new_state()
        self.load()
        self.busy = False
        self.page = "menu"
        self.case = 0
        self.guide = None
        self.sounds = self.make_sounds()

        root = BoxLayout(orientation="vertical", padding=dp(8), spacing=dp(6))
        with root.canvas.before:
            Color(0.06, 0.07, 0.11, 1)
            bg = Rectangle()
        root.bind(size=lambda w, s: setattr(bg, "size", s))

        self.header = text("", 16, 34, GOLD)
        self.info = text("", 15, 44)
        self.content = BoxLayout(orientation="vertical", spacing=dp(6))
        self.nav = BoxLayout(size_hint_y=None, height=dp(52), spacing=dp(4))
        for title, page in (("Меню", "menu"), ("Кейсы", "cases"),
                            ("Вещи", "items"), ("Доход", "earn"),
                            ("Профиль", "profile")):
            self.nav.add_widget(button(title, lambda p=page: self.go(p)))
        for w in (self.header, self.info, self.content, self.nav,
                  text("@Eclipse_cfg", 14, 22, (1, 1, 1, 0.45))):
            root.add_widget(w)
        self.ticks = 0
        Clock.schedule_interval(self.tick, 1)
        Window.bind(on_keyboard=self.on_key)
        self.render()
        if not self.state["tutorial"]:
            Clock.schedule_once(lambda *_: self.start_tutorial(), 0.5)
        return root

    # ---------- общее ----------
    def make_sounds(self):
        sounds = {}
        for name, freq, length in (("tick", 700, 0.04), ("win", 1100, 0.35),
                                   ("fail", 180, 0.35)):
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
        self.header.text = (f"Монеты: {s['coins']}   Уровень: {game.level(s)}"
                            f"   Опыт: {s['xp'] % 100}/100")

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
        if key != 27 or self.page == "menu":
            return False
        self.go("cases" if self.page == "case" else "menu")
        return True

    def render(self):
        self.update_header()
        self.content.clear_widgets()
        getattr(self, "page_" + self.page)()

    def scroll_list(self):
        box = BoxLayout(orientation="vertical", size_hint_y=None,
                        spacing=dp(4))
        box.bind(minimum_height=box.setter("height"))
        scroll = ScrollView()
        scroll.add_widget(box)
        self.content.add_widget(scroll)
        return box

    # ---------- меню и обучение ----------
    def page_menu(self):
        box = self.scroll_list()
        box.add_widget(text("КЕЙС БУМ", 38, 90, GOLD))
        box.add_widget(button("ИГРАТЬ", lambda: self.go("cases"), 72,
                              (0.2, 0.7, 0.35, 1)))
        box.add_widget(button("Обучение", self.start_tutorial, 60))
        box.add_widget(button(
            "Звук: " + ("вкл" if self.state["sound"] else "выкл"),
            self.toggle_sound, 60))
        box.add_widget(button("Выход", self.stop, 60, (0.7, 0.3, 0.3, 1)))

    def toggle_sound(self):
        self.state["sound"] = not self.state["sound"]
        self.save()
        self.render()

    def start_tutorial(self):
        if self.busy or self.guide:
            return
        self.guide = ModalView(size_hint=(0.96, None), height=dp(290),
                               pos_hint={"y": 0.02}, auto_dismiss=False,
                               overlay_color=(0, 0, 0, 0.35))
        self.guide_box = BoxLayout(orientation="vertical", padding=dp(10),
                                   spacing=dp(6))
        self.guide.add_widget(self.guide_box)
        self.show_step(0)
        self.guide.open()

    def show_step(self, n):
        if n >= len(TUTORIAL):
            self.end_tutorial()
            return
        page, words = TUTORIAL[n]
        self.case = 0
        self.go(page)
        self.guide_box.clear_widgets()
        head = BoxLayout(size_hint_y=None, height=dp(80), spacing=dp(10))
        if os.path.exists(AVATAR):
            head.add_widget(Image(source=AVATAR, size_hint=(None, None),
                                  size=(dp(80), dp(80))))
        head.add_widget(text("Воксес", 24, 80, GOLD))
        self.guide_box.add_widget(head)
        self.guide_box.add_widget(text(words, 16, 110))
        self.guide_box.add_widget(row(
            button("Пропустить", self.end_tutorial),
            button("Далее", lambda: self.show_step(n + 1),
                   color=(0.2, 0.7, 0.35, 1))))

    def end_tutorial(self):
        self.guide.dismiss()
        self.guide = None
        self.state["tutorial"] = True
        self.save()
        self.go("menu")

    # ---------- кейсы ----------
    def page_cases(self):
        box = self.scroll_list()
        for n, case in enumerate(game.CASES):
            locked = game.level(self.state) < case["level"]
            label = f"{case['name']}: {case['price']}"
            if locked:
                label += f"\nнужен {case['level']} уровень"
            box.add_widget(row(
                icon(case["icon"], 64),
                button(label, lambda n=n: self.show_case(n), 64,
                       (0.25, 0.25, 0.3, 1) if locked
                       else (0.35, 0.4, 0.7, 1)),
                height=64))

    def show_case(self, n):
        self.case = n
        self.go("case")

    def page_case(self):
        case = game.CASES[self.case]
        self.content.add_widget(text(case["name"], 22, 34, GOLD))
        self.roulette = Roulette(self.case)
        self.content.add_widget(self.roulette)
        self.content.add_widget(button(
            f"Открыть за {case['price']}", self.open_case, 60,
            (0.2, 0.7, 0.35, 1)))
        box = self.scroll_list()
        for i, (name, code) in enumerate(case["items"]):
            r = game.SLOTS[i]
            chance = case["odds"][r] / game.SLOTS.count(r)
            box.add_widget(row(icon(code), text(
                f"{name}: {chance:.2g}%, {game.value([self.case, i])}",
                15, 52, game.RARITY[r][1])))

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
        self.roulette.run(prize, lambda: self.opened(prize))

    def opened(self, prize):
        self.busy = False
        self.roulette.on_step = None
        self.play("win")
        r = game.rarity_of(prize)
        new = game.check_achievements(self.state)
        self.save()
        self.update_header()
        self.info.text = (f"{game.name_of(prize)} ({game.RARITY[r][0]})"
                          + ("\nДостижение: " + ", ".join(new) if new else ""))

    # ---------- инвентарь ----------
    def page_items(self):
        box = self.scroll_list()
        inv = self.state["inventory"]
        box.add_widget(button("Продать всё обычное и редкое", self.sell_cheap))
        for r in range(4):
            have = sum(1 for i in inv if game.rarity_of(i) == r)
            if have >= 5:
                box.add_widget(button(
                    f"Контракт: 5 шт. ({game.RARITY[r][0]}), есть {have}",
                    lambda r=r: self.contract(r),
                    color=(0.6, 0.3, 0.8, 1)))
        if not inv:
            box.add_widget(text("Пока пусто"))
        groups = {}
        for item in inv:
            groups[tuple(item)] = groups.get(tuple(item), 0) + 1
        ordered = sorted(groups, key=game.value, reverse=True)
        for key in ordered[:60]:
            item = list(key)
            r = game.rarity_of(item)
            box.add_widget(row(icon(game.code_of(item)), text(
                f"{game.name_of(item)} x{groups[key]}: {game.value(item)}",
                15, 52, game.RARITY[r][1])))
            buttons = [button("Продать 1", lambda i=item: self.sell(i), 44)]
            chance = game.upgrade_chance(item)
            if chance:
                buttons.append(button(f"Апгрейд {chance:.0%}",
                                      lambda i=item: self.upgrade(i), 44))
            box.add_widget(row(*buttons, height=44))
        if len(ordered) > 60:
            box.add_widget(text("Показаны 60 самых дорогих"))

    def sell(self, item):
        self.done(f"Продано за {game.sell(self.state, item)}")

    def sell_cheap(self):
        cheap = [i for i in self.state["inventory"] if game.rarity_of(i) < 2]
        total = sum(game.sell(self.state, i) for i in cheap)
        self.done(f"Продано на {total} монет")

    def upgrade(self, item):
        result = game.upgrade(self.state, item)
        if result:
            self.play("win")
            self.done(f"Успех! Получено: {game.name_of(result)}")
        elif result is False:
            self.play("fail")
            self.done(f"Не повезло: {game.name_of(item)} сгорел")

    def contract(self, rarity):
        result = game.contract(self.state, rarity)
        if result:
            self.play("win")
            self.done(f"Контракт выполнен: {game.name_of(result)}")

    # ---------- доход ----------
    def page_earn(self):
        s = self.state
        self.content.add_widget(Button(
            text=f"КЛИК +{game.click_value(s)}", font_size=sp(32),
            background_color=(0.9, 0.6, 0.2, 1),
            on_release=lambda *_: self.click()))
        self.content.add_widget(button(
            f"Усилить клик: {game.price_of(s, 'power')}",
            lambda: self.buy("power")))
        self.content.add_widget(button(
            f"Майнер +{s['miner'] * 5}/сек, улучшить: "
            f"{game.price_of(s, 'miner')}", lambda: self.buy("miner")))
        self.content.add_widget(button("Ежедневный бонус", self.bonus))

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
        self.done(f"Бонус +{reward}, дней подряд: {self.state['streak']}"
                  if reward else "Сегодня бонус уже получен")

    # ---------- профиль ----------
    def page_profile(self):
        s = self.state
        box = self.scroll_list()
        total = sum(len(c["items"]) for c in game.CASES)
        box.add_widget(text(
            f"Открыто кейсов: {s['opened']}\nКликов: {s['clicks']}", 16, 56))
        box.add_widget(text("Достижения", 20, 40, GOLD))
        for key, title, stat, need, reward in game.ACHIEVEMENTS:
            have = min(game.progress(s, stat), need)
            mark = "готово" if key in s["done"] else f"{have}/{need}"
            box.add_widget(text(f"{title}: {mark} (+{reward})", 15))
        box.add_widget(text(f"Коллекция {len(s['found'])}/{total}",
                            20, 40, GOLD))
        for n, case in enumerate(game.CASES):
            have = sum(1 for k in s["found"] if k.split(":")[0] == str(n))
            box.add_widget(row(icon(case["icon"], 36), text(
                f"{case['name']}: {have}/8", 15, 36), height=36))
        box.add_widget(text("Картинки: Twemoji, CC-BY 4.0", 12, 30))

    # ---------- время и сохранение ----------
    def tick(self, _):
        if self.state["miner"]:
            self.state["coins"] += self.state["miner"] * 5
            if not self.busy:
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
