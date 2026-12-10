import os
from kivy.animation import Animation
from kivy.core.image import Image as CoreImage
from kivy.graphics import Color, Rectangle, RoundedRectangle
# -*- coding: utf-8 -*-
"""Сенсорная версия. Логика игр — в saper_core.py (бывший minesweeper_v7_1.py)."""
import os, sys, time, types, random, threading
from kivy.app import App
from kivy.clock import Clock
from kivy.core.audio import SoundLoader
from kivy.core.window import Window
from kivy.metrics import dp, sp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.gridlayout import GridLayout
from kivy.uix.label import Label
from kivy.uix.scrollview import ScrollView

# подмена Windows-модулей, чтобы ядро запускалось на телефоне
_playing = [None]
def _play_sound(path, flags):
    if _playing[0]:
        _playing[0].stop()
    _playing[0] = SoundLoader.load(path) if path else None
    if _playing[0]:
        _playing[0].play()

sys.modules["msvcrt"] = types.SimpleNamespace(kbhit=lambda: False, getwch=lambda: "")
sys.modules["winsound"] = types.SimpleNamespace(PlaySound=_play_sound, SND_FILENAME=0, SND_ASYNC=0, SND_NODEFAULT=0)
os.environ["APPDATA"] = os.environ.get("ANDROID_PRIVATE") or os.path.dirname(os.path.abspath(__file__))
import saper_core as c

c.put = lambda s: None
c.clear = c.drain_keys = lambda: None
c.celebrate = lambda *a, **k: None
c.explode = lambda game, mines: game.shown_mines.update(mines)
c.Game.render = c.Checkers.render = c.Blackjack.render = lambda self: None
c.Blackjack.wait = lambda self, k=1.0: None

FONT = "DejaVuSans.ttf"
SHOP_KEYS = ("theme", "bj_felt", "bj_face", "bj_back", "ck_board", "ck_pieces", "g2_colors")
SETTINGS = ("theme", "mode", "noguess", "safe", "chord", "hints", "sfx", "pack", "volume", "melody", "boom_snd",
            "bj_felt", "bj_face", "bj_back", "bj_decks", "bj_h17", "bj_hint", "ck_foe", "ck_level", "ck_color",
            "ck_rules", "ck_board", "ck_pieces", "g2_size", "g2_colors", "g2_goal")

def rgb(color):
    return [v / 255 for v in color] + [1]

def ink(bg):
    return rgb((25, 25, 30) if sum(bg) > 420 else (245, 245, 245))

SKINS = [("синие",(24,130,215)),("зелёные",(35,150,85)),("красные",(190,55,60)),("фиолетовые",(125,70,190)),("золотые",(180,130,30))]

class Pill(Button):
    def __init__(self, base, radius=None, **kw):
        super().__init__(background_normal="", background_down="", background_color=(0,0,0,0), bold=True, **kw)
        self.base, self.radius = rgb(base)[:3], radius
        self.bind(pos=self.paint, size=self.paint, state=self.paint)

    def paint(self, *_):
        k = 0.75 if self.state == "down" else 1
        self.canvas.before.clear()
        with self.canvas.before:
            if self.radius is not None:
                Color(*[v*k for v in self.base], 1)
                RoundedRectangle(pos=self.pos, size=self.size, radius=[max(.1, dp(self.radius))])
                return
            for inset, mul in ((0, .45), (dp(3), .8), (dp(7), 1.1)):
                Color(*[min(1, v*mul*k) for v in self.base], 1)
                w, h = self.width-2*inset, self.height-2*inset
                RoundedRectangle(pos=(self.x+inset, self.y+inset), size=(w, h), radius=[max(1, h/2)])

def btn(text, action=None, bg=None, fg=None, size=16, radius=None, **kw):
    base = bg or SKINS[c.CFG.get("btn_skin", 0) % len(SKINS)][1]
    b = Pill(base, radius, text=text, font_name=FONT, font_size=sp(size), color=rgb(fg or (255,246,225)),
             halign="center", valign="middle", **kw)
    b.bind(size=lambda w, s: setattr(w, "text_size", s))
    if action:
        b.bind(on_release=lambda *_: action())
    return b

def label(text, color=None, size=16, h=32):
    return Label(text=text, font_name=FONT, font_size=sp(size), color=rgb(color or c.theme()["text"]),
                 size_hint_y=None, height=dp(h))

def row(*widgets, h=52):
    box = BoxLayout(size_hint_y=None, height=dp(h), spacing=dp(4))
    for w in widgets:
        box.add_widget(w)
    return box

class Cell(Button):
    """Короткое касание — tap, удержание — hold."""
    def __init__(self, tap, hold, **kw):
        super().__init__(font_name=FONT, background_normal="", background_down="", **kw)
        self.tap, self.hold, self.timer, self.held = tap, hold, None, False

    def on_press(self):
        self.held = False
        self.timer = Clock.schedule_once(self.long, 0.5)

    def long(self, *_):
        self.held = True
        self.hold()

    def on_release(self):
        if self.timer:
            self.timer.cancel()
        if not self.held:
            self.tap()

class Swipe(BoxLayout):
    def on_touch_up(self, t):
        dx, dy = t.x - t.ox, t.y - t.oy
        if self.collide_point(t.ox, t.oy) and max(abs(dx), abs(dy)) > dp(40):
            self.swipe(("right" if dx > 0 else "left") if abs(dx) > abs(dy) else ("up" if dy > 0 else "down"))
        return super().on_touch_up(t)

class SaperApp(App):
    def build(self):
        c.CFG.setdefault("btn_skin", c.DEFAULT_CFG.setdefault("btn_skin", 0))
        c.CFG.setdefault("vol_music", c.DEFAULT_CFG.setdefault("vol_music", 30))
        c.CFG.setdefault("vol_talk", c.DEFAULT_CFG.setdefault("vol_talk", 30))
        c.load_data()
        c.sanitize()
        for key, value in list(c.SHOP):
            if c.CFG[key] == value and not c.unlocked(key, value):
                c.CFG[key] = c.DEFAULT_CFG[key]
        if c.CFG["theme"] == -1:
            c.RANDOM_THEME[0] = c.rand_theme()
        self.root_box = BoxLayout(orientation="vertical", padding=dp(8), spacing=dp(6))
        self.tab, self.token = 0, 0
        for name, art in (("menu","Main-Menu"),("levels","saper"),("mines","saper"),("blackjack","blackjack"),
                          ("checkers","checkers"),("play_2048","2048"),("settings","settings")):
            setattr(self, name, self.with_bg(getattr(self, name), art))
        with self.root_box.canvas.before:
            Color(.65, .65, .65, 1)
            self.bg = Rectangle()
        self.root_box.bind(pos=self.fit, size=self.fit)
        self.loops = {}
        for key, name in (("vol_music", "music.wav"), ("vol_talk", "talk.wav")):
            snd = SoundLoader.load(os.path.join(os.path.dirname(os.path.abspath(__file__)), name))
            if snd:
                snd.loop = True
                self.loops[key] = snd
                snd.play()
        self.apply_volume()
        Window.bind(on_keyboard=self.on_key)
        Clock.schedule_interval(self.tick, 0.3)
        self.menu()
        return self.root_box

    def with_bg(self, fn, art):
        def run(*a, **k):
            self.art = art
            self.fit()
            return fn(*a, **k)
        return run

    def fit(self, *_):
        if not hasattr(self, "art"):
            return
        t = CoreImage(os.path.join(os.path.dirname(os.path.abspath(__file__)), self.art + "_background.jpg")).texture
        W, H = self.root_box.size
        k = max(W / t.width, H / t.height)
        u, v = W / (t.width * k), H / (t.height * k)
        self.bg.texture, self.bg.pos, self.bg.size = t, self.root_box.pos, (W, H)
        a, b = (1-u)/2, (1-v)/2
        self.bg.tex_coords = (a, 1-b, 1-a, 1-b, 1-a, b, a, b)

    def volume(self, key):
        steps = (0, 10, 30, 50, 70, 100)
        c.CFG[key] = steps[(steps.index(c.CFG[key]) + 1) % len(steps)] if c.CFG[key] in steps else 30
        self.apply_volume()
        self.menu()

    def apply_volume(self):
        for key, snd in self.loops.items():
            snd.volume = c.CFG[key] / 100

    def on_resume(self):
        for snd in self.loops.values():
            snd.play()

    def skin(self):
        c.CFG["btn_skin"] = (c.CFG["btn_skin"] + 1) % len(SKINS)
        self.menu()

    # ── общее ──
    def page(self, title, back=None):
        self.token += 1
        self.timer, self.back = None, back
        Window.clearcolor = rgb(c.theme()["open"][1])
        self.root_box.clear_widgets()
        if back:
            top = row(btn("← Назад", back, size_hint_x=0.35), label(title, c.theme()["accent"], 20, 48), h=48)
            self.add(top)
        self.toast = label("", (255, 205, 60), 14, 26)
        self.add(self.toast)

    def add(self, w):
        self.root_box.add_widget(w)
        return w

    def listing(self, widgets):
        grid = GridLayout(cols=1, spacing=dp(6), size_hint_y=None)
        grid.bind(minimum_height=grid.setter("height"))
        for w in widgets:
            grid.add_widget(w)
        scroll = ScrollView()
        scroll.add_widget(grid)
        self.add(scroll)

    def item(self, text, action=None, accent=False):
        return btn(text, action, c.theme()["accent"] if accent else None, size_hint_y=None, height=dp(64))

    def tick(self, *_):
        self.toast.text = c.NOTICE[0] if time.time() < c.NOTICE[1] else ""
        if self.timer:
            self.timer()

    def on_key(self, window, key, *_):
        if key == 27 and self.back:
            self.back()
            return True
        return False

    def on_pause(self):
        for snd in self.loops.values():
            snd.stop()
        c.save_data()
        return True

    def on_stop(self):
        c.save_data()

    # ── меню: вкладки «Игры» и «Ещё» ──
    def menu(self, tab=None):
        self.tab = self.tab if tab is None else tab
        c.save_data()
        self.page("")
        T = c.theme()
        ver = self.add(label(f"v{c.VERSION}", T["text"], 16, 24))
        ver.halign, ver.opacity = "left", .5
        ver.bind(size=lambda w, s: setattr(w, "text_size", s))
        self.add(label("ИГРЫ", T["accent"], 40, 64))
        self.add(label(c.header_line(), T["dim"], 13))
        self.add(row(*[btn(n, lambda i=i: self.menu(i), T["accent"] if i == self.tab else None)
                       for i, n in enumerate(("Игры", "Награды"))]))
        if self.tab == 0:
            entries = [("САПЁР", self.levels), ("БЛЭКДЖЕК", self.start_bj), ("ШАШКИ", self.start_ck), ("2048", self.start_2048), ("Настройки", self.settings),
                       (f"Цвет кнопок: {SKINS[c.CFG['btn_skin'] % len(SKINS)][0]}", self.skin),
                       (f"Музыка: {c.CFG['vol_music']}%", lambda: self.volume("vol_music")),
                       *([(f"Разговоры: {c.CFG['vol_talk']}%", lambda: self.volume("vol_talk"))]
                         if "vol_talk" in self.loops else [])]
        else:
            ready = c.ready_rewards()
            entries = [("★ Квесты" + (f" ({ready})" if ready else ""), self.quests), ("♦ Магазин", self.shop),
                       ("Колесо удачи", self.wheel), ("Достижения", self.achievements)]
        self.listing([self.item(n, a) for n, a in entries])
        for text in ("by UPOX & Claude", "walli_arik следил за процессом"):
            w = self.add(label(text, T["dim"], 10, 16))
            w.halign, w.opacity = "right", .45
            w.bind(size=lambda w, s: setattr(w, "text_size", s))

    # ── сапёр ──
    def levels(self):
        self.page("Сапёр", self.menu)
        items = []
        for key in ("1", "2", "3", "c", "d"):
            name, w, h, m = c.get_level(key)
            items.append(self.item(f"{name}   {w}×{h}, мин: {m}", lambda k=key: self.mines(k)))
        self.listing(items)

    def mines(self, key):
        g = c.Game(key, *c.get_level(key))
        if key == "d":
            g.prepare_daily()
        self.page(g.name, self.levels)
        T, flagging = c.theme(), [False]
        info = self.add(label("", size=14))
        cells = {}

        def act(x, y, hold=False):
            if hold or (flagging[0] and not g.opened[y][x]):
                g.toggle_flag(x, y)
            else:
                g.cx, g.cy = x, y
                g.open_cell(x, y)
            draw()

        def draw():
            if g.over and not g.finalized:
                c.finalize(g)
            for (x, y), b in cells.items():
                i = (x + y) % 2
                bg, text, fg = T["closed"][i], "", T["text"]
                if g.opened[y][x]:
                    bg, n = T["open"][i], g.count(x, y)
                    hidden = g.mode == "fog" and not g.over and max(abs(x - g.cx), abs(y - g.cy)) > 2
                    if n:
                        text, fg = ("?", T["dim"]) if hidden else (str(n), T["nums"][n - 1])
                elif g.flag[y][x]:
                    text, fg = ("×" if g.over and not g.mine[y][x] else "▲"), T["flag"]
                elif (x, y) in g.shown_mines:
                    text, fg, bg = "●", T["mine"], T["boom"] if g.boom == (x, y) else T["open"][i]
                b.text, b.color, b.background_color = text, rgb(fg), rgb(bg)
            status()

        def status():
            if g.mode == "blitz" and g.started and not g.over and g.time_left() <= 0:
                g.time_up = True
                g.lose(g.cx, g.cy)
                g.boom = None
                draw()
                return
            clock = g.time_left() if g.mode == "blitz" else g.elapsed()
            end = ("  ПОБЕДА!" if g.won else "  БУМ!") if g.over else ""
            lives = f"  ♥{g.lives}" if g.mode == "lives" else ""
            info.text = f"Мины {g.flags_left()}  Время {clock}  Очки {g.score}{lives}{end}"

        size = max(dp(38), (Window.width - dp(16)) / g.w)
        grid = GridLayout(cols=g.w, size_hint=(None, None), size=(size * g.w, size * g.h), spacing=1)
        for y in range(g.h):
            for x in range(g.w):
                cells[x, y] = Cell(lambda x=x, y=y: act(x, y), lambda x=x, y=y: act(x, y, True), font_size=size * 0.55)
                grid.add_widget(cells[x, y])
        scroll = ScrollView()
        scroll.add_widget(grid)
        self.add(scroll)

        def toggle():
            flagging[0] = not flagging[0]
            mode.text = "Режим: ▲ флаг" if flagging[0] else "Режим: копать"

        def tool(method):
            if method == "radar":
                if c.CFG["radar"] and g.key != "d":
                    g.use_radar(g.cx, g.cy)
            else:
                g.hint()
            draw()

        mode = btn("Режим: копать", toggle, size=14)
        self.add(row(mode, btn("Подсказка", lambda: tool("hint"), size=14), btn("Радар", lambda: tool("radar"), size=14),
                     btn("Заново", lambda: self.mines(key), size=14)))
        self.timer = status
        draw()

    # ── блэкджек ──
    def start_bj(self):
        self.bj = c.Blackjack()
        self.blackjack()

    def blackjack(self):
        g = self.bj
        self.page("Блэкджек", lambda: c.notify("Сначала доиграйте раздачу") if g.phase == "play" else self.menu())
        felt, face = c.FELTS[c.CFG["bj_felt"]], c.FACES[c.CFG["bj_face"]]
        Window.clearcolor = rgb(felt)

        def cards(hand, hole=False):
            out = []
            for i, (rank, suit) in enumerate(hand):
                if hole and i == 1:
                    out.append(btn(c.BACKS[c.CFG["bj_back"]], bg=c.BACK_COLORS[c.CFG["bj_backcolor"]], size=26))
                else:
                    out.append(btn(f"{rank}\n{suit}", bg=face[0], fg=(210, 30, 45) if suit in "♥♦" else face[1], size=22))
            return row(*out, h=96)

        def do(action):
            if action == "deal":
                g.deal()
            elif action in ("+", "-"):
                i = min(range(len(c.BETS)), key=lambda j: abs(c.BETS[j] - g.bet))
                i = max(0, min(len(c.BETS) - 1, i + (1 if action == "+" else -1)))
                g.bet = min(c.BETS[i], max(c.BETS[0], g.st["bank"]))
            else:
                g.act(action)
            self.blackjack()

        white = (245, 245, 240)
        self.add(label(f"Банк {g.st['bank']}   Ставка {g.bet}", white))
        if g.dealer:
            shown = g.dealer[:1] if g.hole else g.dealer
            self.add(label(f"Крупье: {c.hand_value(shown)[0]}", white))
            self.add(cards(g.dealer, g.hole))
        self.add(label(g.msg, (255, 215, 90), 14, 48))
        for i, h in enumerate(g.hands):
            mark = "▶ " if g.phase == "play" and i == g.cur and len(g.hands) > 1 else ""
            self.add(label(f"{mark}{c.hand_value(h['cards'])[0]}  ставка {h['bet']}  {h['result']}", white))
            self.add(cards(h["cards"]))
        self.add(BoxLayout())
        if g.phase == "play":
            if c.CFG["bj_hint"]:
                self.add(label("Совет: " + c.advise(g.hands[g.cur]["cards"], g.dealer[0][0], g.can_double(),
                                                     g.can_split()).split(" (")[0], white))
            acts = [("Ещё", "hit"), ("Хватит", "stand")]
            acts += [("Удвоить", "double")] if g.can_double() else []
            acts += [("Разделить", "split")] if g.can_split() else []
        else:
            acts = [("Ставка −", "-"), ("Раздать", "deal"), ("Ставка +", "+")]
        self.add(row(*[btn(n, lambda a=a: do(a), size=15) for n, a in acts], h=60))

    # ── шашки ──
    def start_ck(self):
        self.ck = c.Checkers()
        self.checkers()

    def checkers(self):
        g = self.ck
        self.page("Шашки", self.menu)
        names = {"w": "белые", "b": "чёрные", "draw": "ничья"}
        ai_turn = not g.two and g.turn != g.human and not g.winner
        self.add(label(f"Итог: {names[g.winner]}" if g.winner else
                       "Компьютер думает…" if ai_turn else g.msg or f"Ходят {names[g.turn]}"))
        light, dark = c.CK_BOARDS[c.CFG["ck_board"]]
        pieces = c.CK_PIECES[c.CFG["ck_pieces"]]
        targets = {s for m in g.candidates() for s in m[0][len(g.picked):]} if g.picked else set()
        hunters = set() if ai_turn or g.winner else {m[0][0] for m in g.moves if m[1]}
        if hunters:
            self.toast.text = "Можно побить! (оранжевые)"
            c.NOTICE[0], c.NOTICE[1] = self.toast.text, time.time() + 4
        size = (Window.width - dp(16)) / 8
        grid = GridLayout(cols=8, size_hint=(None, None), size=(size * 8, size * 8))

        def tap(sq):
            if ai_turn or g.winner:
                return
            move = g.click(sq)
            if move:
                g.make(move, animate=False)
                if g.winner:
                    c.ck_finish(g)
            self.checkers()

        order = range(63, -1, -1) if g.flipped() else range(64)
        for sq in order:
            p = g.board[sq]
            bg = dark if (sq // 8 + sq % 8) % 2 else light
            if sq in g.last:
                bg = c.mix(bg, (255, 230, 60), 0.35)
            if sq in g.picked or sq in targets:
                bg = c.mix(bg, (60, 230, 110), 0.6)
            if sq in hunters and sq not in g.picked:
                bg = c.mix(bg, (255, 140, 0), 0.6)
            color = pieces[0 if p.lower() == "w" else 1]
            text = "" if p == "." else "♛" if p.isupper() else "●"
            grid.add_widget(btn(text, lambda s=sq: tap(s), bg, color, size=28, radius=0))
        self.add(grid)
        self.add(BoxLayout())

        def undo():
            g.undo()
            self.checkers()

        self.add(row(Label(), btn("Заново", self.start_ck), Label()))
        if ai_turn:
            token, board = self.token, g.board[:]

            def done(move, *_):
                if token != self.token:     # игрок уже ушёл с этого экрана
                    return
                g.make(move, animate=False)
                if g.winner:
                    c.ck_finish(g)
                self.checkers()

            def think():
                move = c.ck_best(board, g.turn, c.CFG["ck_level"], g.russian)
                Clock.schedule_once(lambda *_: done(move), 0.35)

            threading.Thread(target=think, daemon=True).start()

    # ── 2048 ──
    def start_2048(self):
        self.g2 = c.Game2048()
        self.play_2048()

    def play_2048(self):
        g = self.g2
        self.page("2048", self.menu)
        self.add(label(f"Очки {g.score}   Рекорд {c.DATA['g2048'].get(str(g.n), 0)}"))
        area = Swipe(orientation="vertical")
        size = (Window.width - dp(16)) / g.n
        grid = GridLayout(cols=g.n, size_hint=(None, None), size=(size * g.n, size * g.n), spacing=dp(6), padding=dp(8))
        with grid.canvas.before:
            Color(.2, .2, .26, .95)
            plate = RoundedRectangle(radius=[dp(18)])
        grid.bind(pos=lambda w, p: setattr(plate, "pos", p), size=lambda w, s: setattr(plate, "size", s))
        old, self.old2048 = getattr(self, "old2048", None), [v for line in g.grid for v in line]
        for line in g.grid:
            for v in line:
                bg = c.TILE_SETS[c.CFG["g2_colors"]][min(11, v.bit_length() - 1) if v else 0]
                i, tile = len(grid.children), btn(str(v or ""), bg=bg, size=24, radius=12)
                if old and v and len(old) == g.n * g.n and old[i] != v:
                    tile.opacity = 0
                    Animation(opacity=1, duration=.22).start(tile)
                grid.add_widget(tile)
        area.add_widget(grid)
        area.add_widget(BoxLayout())

        def swipe(way):
            g.move(way)
            Clock.schedule_once(lambda *_: self.g2 is g and self.play_2048() if self.back == self.menu else None)

        area.swipe = swipe
        self.add(area)
        self.add(label("Ходов больше нет" if g.over else "Цель собрана!" if g.won else "Проводите пальцем по экрану"))

        def undo():
            g.undo()
            self.play_2048()

        self.add(row(btn("Отмена хода", undo), btn("Заново", self.start_2048)))

    # ── вкладка «Ещё» ──
    def quests(self, career=False):
        self.page("Квесты", self.menu)
        p = c.profile()
        self.add(row(btn("На сегодня", lambda: self.quests(False)), btn("За всё время", lambda: self.quests(True))))
        store, done = (p["career"], p["claimed"]) if career else (p["daily"], p["taken"])

        def take(q):
            c.claim(q, not career)
            self.quests(career)

        def gift(amount, key=None):
            if key:
                if p[key] == c.today():
                    return
                p[key] = c.today()
            elif c.DATA["bj"]["bank"] >= c.BETS[0]:
                c.notify("Подработка — когда меньше 10 фишек")
                return
            c.DATA["bj"]["bank"] += amount
            c.notify(f"+{amount} фишек")
            c.save_data()
            self.quests(career)

        items = []
        for q in (c.CAREER if career else c.daily_list()):
            state = "получено" if q[0] in done else f"{store.get(q[0], 0)}/{q[3]}  награда {q[4]}"
            items.append(self.item(f"{q[1]}\n{state}", lambda q=q: take(q), q[0] not in done and store.get(q[0], 0) >= q[3]))
        if not career:
            items.append(self.item("Ежедневный подарок +150", lambda: gift(150, "bonus"), p["bonus"] != c.today()))
        items.append(self.item("Подработка +100", lambda: gift(100)))
        self.listing(items)

    def shop(self):
        self.page("Магазин", self.menu)
        self.add(label(f"Фишки: {c.DATA['bj']['bank']}"))

        def buy(key, value, price):
            if not c.unlocked(key, value):
                if c.DATA["bj"]["bank"] < price:
                    c.notify("Не хватает фишек")
                    return
                c.DATA["bj"]["bank"] -= price
                c.unlock(key, value)
            c.CFG[key] = value
            c.save_data()
            self.shop()

        self.listing([self.item(
            f"{name}\n" + ("надето" if c.CFG[k] == v else "надеть" if c.unlocked(k, v) else f"{price} фишек"),
            lambda k=k, v=v, price=price: buy(k, v, price))
            for (k, v), (price, name) in c.SHOP.items() if k in SHOP_KEYS])

    def wheel(self, message="Одно бесплатное вращение в день"):
        self.page("Колесо удачи", self.menu)
        self.add(BoxLayout())
        shown = self.add(label("?", c.theme()["accent"], 48, 90))
        result = self.add(label(message))
        self.add(BoxLayout())

        def spin():
            p = c.profile()
            if p["wheel"] == c.today():
                result.text = "Сегодня уже крутили"
                return
            p["wheel"] = c.today()
            prize, chips, xp = random.choices(c.PRIZES, c.WEIGHTS)[0]
            msg = f"Выпало: {prize}"
            if chips < 0:
                locked = [i for i in c.SHOP if not c.unlocked(*i)]
                if locked:
                    won = random.choice(locked)
                    c.unlock(*won)
                    msg, chips = f"Подарок: {c.SHOP[won][1]}", 0
                else:
                    msg, chips = "Всё открыто: +700 фишек", 700
            c.DATA["bj"]["bank"] += chips
            if xp:
                c.add_xp(xp)
            c.save_data()          # приз сохранён ещё до анимации
            token, left = self.token, [25]

            def step(*_):
                if token != self.token:
                    return
                left[0] -= 1
                if left[0]:
                    shown.text = random.choice(c.PRIZES)[0]
                    c.SND.play("wheel")
                    Clock.schedule_once(step, 0.03 + 0.3 * (1 - left[0] / 25) ** 4)
                else:
                    shown.text, result.text = prize, msg
                    c.SND.play("quest", 3)
            step()

        self.add(row(btn("Крутить", spin, size=22), h=72))

    def achievements(self):
        self.page("Достижения", self.menu)
        self.listing([self.item(f"{'★' if k in c.DATA['ach'] else '☆'} {n}\n{d}") for k, n, d in c.ACHIEVEMENTS])

    def settings(self):
        self.page("Настройки", self.menu)
        specs = {s["key"]: s for s in c.SPEC}
        items = []
        for key in SETTINGS:
            spec = specs[key]
            b = self.item("")

            def show(b=b, spec=spec):
                value = next((n for v, n in spec["opts"] if v == c.CFG[spec["key"]]), c.CFG[spec["key"]])
                b.text = f"{spec['label']}\n{value}"

            def cycle(spec=spec, show=show):
                c.change(spec, 1)
                show()
                c.save_data()
                if spec["key"] == "theme":
                    self.settings()

            show()
            b.bind(on_release=lambda w, f=cycle: f())
            items.append(b)
        self.listing(items)

if __name__ == "__main__":
    SaperApp().run()
