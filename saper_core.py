# -*- coding: utf-8 -*-
"""
САПЁР v7.1 (+ блэкджек, шашки, 2048, квесты) для командной строки Windows (Windows Terminal / cmd / PowerShell).

Запуск:  python minesweeper_v7_1.py
Нужен только Python 3 — сторонние библиотеки не требуются.
Управление: мышь + клавиатура.

Настройки, рекорды, достижения и звуки лежат в %APPDATA%\\pysaper\\
"""
import os
import re
import sys
import json
import math
import time
import wave
import array
import random
import shutil
import ctypes
from collections import deque

try:
    import msvcrt
except ImportError:
    print("Эта игра работает только в Windows (нужен модуль msvcrt).")
    sys.exit(1)

try:
    import winsound
except ImportError:
    winsound = None

os.system("")  # включает поддержку ANSI/truecolor-цветов в консоли Windows

VERSION = "7.3"

# ───────────────────────────── цвета и вывод ─────────────────────────────

RESET = "\033[0m"
BOLD = "\033[1m"
NOBOLD = "\033[22m"
ANSI_RE = re.compile(r"\033\[[0-9;]*[A-Za-z]")


def fgs(c):
    return f"\033[38;2;{c[0]};{c[1]};{c[2]}m"


def bgs(c):
    return f"\033[48;2;{c[0]};{c[1]};{c[2]}m"


def mix(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


def hsv(h):
    """Яркий цвет по кругу радуги, h в [0..1)."""
    i = int(h * 6) % 6
    f = h * 6 - int(h * 6)
    up, down = int(80 + 175 * f), int(255 - 175 * f)
    return [(255, up, 80), (down, 255, 80), (80, 255, up),
            (80, down, 255), (up, 80, 255), (255, 80, down)][i]


def tc(color, text, bold=False):
    """Раскрашенный текст (фон не трогает)."""
    return fgs(color) + (BOLD if bold else "") + text + NOBOLD + "\033[39m"


def vlen(s):
    """Видимая длина строки без ANSI-кодов."""
    s = ANSI_RE.sub("", s)
    return len(s) + sum(ord(c) > 0xFFFF for c in s)        # эмодзи занимают две колонки


def put(s):
    sys.stdout.write(s)
    sys.stdout.flush()


def clear():
    put("\033[2J\033[H")


def term():
    s = shutil.get_terminal_size((120, 30))
    return s.columns, s.lines


def screen(lines):
    """Собирает кадр: центрирует строки по вертикали. Возвращает (отступ сверху, текст)."""
    _, rows = term()
    vp = max(0, (rows - len(lines)) // 2)
    all_lines = [""] * vp + lines
    text = "\033[H" + "".join(l + "\033[K\n" for l in all_lines[:-1]) + all_lines[-1] + "\033[K\033[J" + toast()
    return vp, text


# Раскладка последнего нарисованного экрана — нужна, чтобы понимать, куда кликнули мышью
LAYOUT = {}

ZOOMS = {"s": (3, 1), "m": (5, 2), "l": (7, 3), "xl": (9, 4)}      # (ширина, высота) клетки


def pick_zoom(w, h, fw, cols, rows):
    """Самый крупный размер клетки, при котором поле помещается в окно."""
    order = ["xl", "l", "m", "s"]
    want = CFG["zoom"]
    for k in (order if want == "auto" else order[order.index(want):]):
        W, H = ZOOMS[k]
        if w * W + fw <= cols - 2 and h * H + fw + 7 <= rows:
            return W, H
    W = 3
    while W > 2 and w * W + fw > cols - 2:
        W -= 1
    return W, 1

# ───────────────────────────────── темы ──────────────────────────────────


def make_theme(name, closed, opened, cursor, cursor_fg, nums, flag, mine, text, dim, accent, border, boom,
               wrong=(255, 80, 80), hl=(255, 255, 255)):
    return {"name": name, "closed": closed, "open": opened, "cursor": cursor, "cursor_fg": cursor_fg,
            "nums": nums, "flag": flag, "mine": mine, "wrong": wrong, "text": text, "dim": dim,
            "accent": accent, "border": border, "hl": hl, "boom": boom}


DARK_NUMS = [(97, 175, 239), (152, 195, 121), (224, 108, 117), (198, 120, 221),
             (229, 192, 123), (86, 182, 194), (220, 223, 228), (150, 155, 165)]
LIGHT_NUMS = [(25, 118, 210), (56, 142, 60), (211, 47, 47), (123, 31, 162),
              (230, 120, 0), (0, 131, 147), (50, 50, 50), (100, 100, 100)]
NEON_NUMS = [(0, 229, 255), (57, 255, 20), (255, 64, 129), (179, 136, 255),
             (255, 234, 0), (0, 255, 200), (255, 255, 255), (160, 160, 190)]

THEMES = [
    make_theme("Ночь", ((62, 68, 81), (55, 61, 73)), ((30, 33, 40), (26, 29, 35)),
               (97, 175, 239), (18, 20, 26), DARK_NUMS, (255, 110, 110), (255, 90, 90),
               (200, 205, 215), (110, 116, 128), (97, 175, 239), (75, 82, 99), (200, 45, 45)),
    make_theme("Лес", ((170, 215, 81), (162, 209, 73)), ((229, 194, 159), (215, 184, 153)),
               (255, 224, 102), (60, 50, 20), LIGHT_NUMS, (230, 50, 40), (50, 50, 50),
               (220, 225, 215), (130, 140, 130), (170, 215, 81), (90, 120, 50), (200, 45, 45), wrong=(200, 0, 0)),
    make_theme("Кофе", ((121, 99, 82), (113, 92, 76)), ((62, 50, 42), (57, 46, 39)),
               (214, 168, 106), (35, 26, 20),
               [(214, 168, 106), (158, 180, 120), (214, 120, 100), (180, 140, 170),
                (230, 200, 120), (130, 180, 170), (235, 225, 210), (170, 155, 140)],
               (232, 140, 90), (220, 110, 90), (225, 212, 196), (140, 125, 110), (214, 168, 106),
               (110, 90, 75), (190, 60, 40), hl=(255, 230, 200)),
    make_theme("Неон", ((28, 26, 48), (34, 31, 58)), ((12, 11, 20), (14, 13, 24)),
               (255, 0, 170), (255, 255, 255), NEON_NUMS, (255, 0, 110), (255, 0, 60),
               (210, 200, 255), (120, 110, 160), (0, 229, 255), (120, 60, 220), (200, 0, 80), hl=(200, 160, 255)),
    make_theme("Классика", ((200, 200, 200), (190, 190, 190)), ((150, 150, 150), (144, 144, 144)),
               (255, 235, 120), (40, 40, 40),
               [(0, 0, 255), (0, 110, 0), (255, 0, 0), (0, 0, 128),
                (128, 0, 0), (0, 110, 110), (0, 0, 0), (60, 60, 60)],
               (220, 0, 0), (0, 0, 0), (220, 220, 220), (140, 140, 140), (120, 170, 255),
               (120, 120, 120), (230, 40, 40), wrong=(200, 0, 0)),
    make_theme("Океан", ((28, 110, 150), (24, 100, 138)), ((10, 38, 62), (8, 33, 55)),
               (120, 255, 220), (5, 30, 45), DARK_NUMS, (255, 150, 100), (255, 120, 90),
               (200, 235, 245), (100, 150, 170), (90, 220, 230), (40, 120, 160), (210, 70, 60)),
    make_theme("Сакура", ((244, 166, 192), (238, 154, 182)), ((255, 232, 238), (250, 222, 230)),
               (180, 60, 120), (255, 255, 255), LIGHT_NUMS, (190, 20, 80), (90, 30, 60),
               (255, 220, 232), (185, 135, 155), (255, 140, 185), (200, 100, 140), (210, 40, 70)),
    make_theme("Матрица", ((0, 70, 25), (0, 60, 21)), ((2, 14, 6), (0, 10, 4)),
               (120, 255, 120), (0, 20, 0),
               [(0, 255, 90), (150, 255, 80), (230, 255, 90), (90, 255, 200),
                (255, 255, 160), (160, 255, 255), (255, 255, 255), (120, 180, 120)],
               (255, 255, 120), (255, 90, 70), (130, 255, 150), (50, 130, 70), (0, 255, 90),
               (0, 140, 50), (180, 40, 20), hl=(120, 255, 120)),
    make_theme("Дракула", ((98, 114, 164), (90, 105, 152)), ((40, 42, 54), (36, 38, 49)),
               (255, 121, 198), (40, 42, 54),
               [(139, 233, 253), (80, 250, 123), (255, 85, 85), (189, 147, 249),
                (255, 184, 108), (241, 250, 140), (248, 248, 242), (150, 155, 180)],
               (255, 184, 108), (255, 85, 85), (248, 248, 242), (125, 135, 170), (189, 147, 249),
               (98, 114, 164), (220, 50, 60)),
    make_theme("Вулкан", ((88, 52, 46), (80, 46, 41)), ((30, 18, 17), (26, 15, 14)),
               (255, 160, 30), (40, 10, 0),
               [(255, 200, 80), (255, 140, 60), (255, 90, 70), (240, 120, 180),
                (255, 230, 140), (200, 200, 120), (255, 245, 235), (170, 140, 130)],
               (255, 210, 60), (255, 80, 30), (245, 220, 200), (150, 110, 100), (255, 120, 50),
               (150, 60, 40), (230, 70, 0)),
    make_theme("Лёд", ((190, 225, 245), (178, 216, 240)), ((236, 247, 253), (226, 241, 250)),
               (40, 90, 200), (255, 255, 255), LIGHT_NUMS, (220, 40, 70), (30, 40, 70),
               (215, 238, 250), (130, 165, 190), (130, 200, 255), (110, 160, 200), (220, 60, 80)),
    make_theme("Синтвейв", ((92, 44, 122), (82, 38, 110)), ((28, 14, 48), (23, 11, 40)),
               (255, 211, 25), (60, 0, 60), NEON_NUMS, (255, 144, 31), (255, 41, 117),
               (255, 200, 240), (150, 100, 170), (255, 41, 117), (140, 30, 255), (255, 41, 117)),
]

SYMS = {
    "uni": {"flag": "►", "mine": "☼", "wrong": "×", "dw": 1},
    "geo": {"flag": "▲", "mine": "●", "wrong": "×", "dw": 1},
    "stars": {"flag": "¶", "mine": "✶", "wrong": "×", "dw": 1},
    "ascii": {"flag": "F", "mine": "*", "wrong": "x", "dw": 1},
    "emoji": {"flag": "🚩", "mine": "💣", "wrong": "❌", "dw": 2},
    "cats": {"flag": "🐾", "mine": "🙀", "wrong": "❌", "dw": 2},
    "ducks": {"flag": "🦆", "mine": "💥", "wrong": "❌", "dw": 2},
    "garden": {"flag": "🌷", "mine": "🐝", "wrong": "❌", "dw": 2},
    "hearts": {"flag": "♥", "mine": "☼", "wrong": "×", "dw": 1},
    "cards": {"flag": "♣", "mine": "♠", "wrong": "×", "dw": 1},
    "music": {"flag": "♪", "mine": "¤", "wrong": "×", "dw": 1},
    "royal": {"flag": "★", "mine": "◆", "wrong": "×", "dw": 1},
    "pin": {"flag": "📌", "mine": "🧨", "wrong": "❌", "dw": 2},
    "space": {"flag": "🚀", "mine": "👾", "wrong": "❌", "dw": 2},
    "spooky": {"flag": "🎃", "mine": "👻", "wrong": "❌", "dw": 2},
    "luck": {"flag": "🍀", "mine": "🐍", "wrong": "❌", "dw": 2},
    "pirate": {"flag": "🏴", "mine": "💀", "wrong": "❌", "dw": 2},
    "gems": {"flag": "💎", "mine": "🔥", "wrong": "❌", "dw": 2},
    "food": {"flag": "🍕", "mine": "🐀", "wrong": "❌", "dw": 2},
}

NUMSETS = {"normal": "12345678", "super": "¹²³⁴⁵⁶⁷⁸", "circle": "①②③④⑤⑥⑦⑧"}
TEXTURES = {"solid": "", "dot": "·", "shade": "░", "diamond": "◆", "plus": "+"}
FRAMES = {"single": "┌─┐││└┘", "double": "╔═╗║║╚╝", "round": "╭─╮││╰╯", "bold": "┏━┓┃┃┗┛", "none": ""}
COLORS = {"red": (255, 70, 70), "green": (60, 230, 110), "blue": (70, 150, 255), "yellow": (255, 220, 60),
          "pink": (255, 90, 200), "orange": (255, 150, 40), "white": (255, 255, 255), "black": (15, 15, 15)}

# ───────────────────────── настройки и сохранение ────────────────────────

DEFAULT_CFG = {
    "theme": 0, "cell": 3, "zoom": "auto", "symbols": "uni", "numbers": "normal", "texture": "solid", "empty_dot": False,
    "checker": True, "cursor_style": "fill", "cursor_color": "theme", "flag_color": "theme",
    "crosshair": True, "frame": "round", "win_fx": "fireworks", "boom_fx": "full",
    "mode": "classic", "safe": "zone", "noguess": False, "radar": True, "chord": True, "hints": 3,
    "wrap": True, "hover": True, "show_timer": True,
    "sfx": True, "pack": "arcade", "volume": 60, "snd_move": False, "snd_menu": True, "melody": "fanfare",
    "boom_snd": "classic", "bg_fx": "stars",
    "bj_felt": "green", "bj_face": "white", "bj_back": "lattice", "bj_backcolor": "red", "bj_four": False,
    "bj_speed": "normal", "bj_decks": 4, "bj_h17": False, "bj_hint": False,
    "ck_foe": "ai", "ck_level": "medium", "ck_color": "w", "ck_rules": "ru", "ck_hints": True, "ck_anim": True,
    "ck_rotate": False, "ck_board": "wood", "ck_pieces": "classic", "ck_style": "disk", "ck_size": "big",
    "g2_size": 4, "g2_colors": "classic",
    "cw": 16, "ch": 12, "cm": 30,
}

ONOFF = [(True, "вкл"), (False, "выкл")]
COLOR_OPTS = [("theme", "из темы"), ("red", "красный"), ("orange", "оранжевый"), ("yellow", "жёлтый"),
              ("green", "зелёный"), ("blue", "синий"), ("pink", "розовый"), ("white", "белый"),
              ("black", "чёрный"), ("rainbow", "РАДУГА")]
MODES = [("classic", "Классика"), ("lives", "3 жизни"), ("blitz", "Блиц"), ("fog", "Туман")]
MODE_HELP = {
    "classic": "Обычный сапёр: одна ошибка — и всё.",
    "lives": "Три жизни: первые две мины только пугают.",
    "blitz": "Таймер идёт вниз, открытые клетки добавляют секунды.",
    "fog": "Цифры видны только рядом с курсором. Запоминайте!",
}

TABS = [
    ("Вид", [
        {"key": "theme", "label": "Тема", "opts": [(i, t["name"]) for i, t in enumerate(THEMES)] + [(-1, "случайная")]},
        {"key": "zoom", "label": "Размер поля", "opts": [("auto", "авто (самое крупное)"), ("s", "маленькое"), ("m", "среднее"),
                                                   ("l", "большое"), ("xl", "огромное")]},
        {"key": "symbols", "label": "Символы флага и мин",
         "opts": [("uni", "► ☼"), ("geo", "▲ ●"), ("stars", "¶ ✶"), ("ascii", "F *"), ("emoji", "🚩 💣"),
                  ("cats", "🐾 🙀"), ("ducks", "🦆 💥"), ("garden", "🌷 🐝"),
                  ("hearts", "♥ ☼"), ("cards", "♣ ♠"), ("music", "♪ ¤"), ("royal", "★ ◆"), ("pin", "📌 🧨"),
                  ("space", "🚀 👾"), ("spooky", "🎃 👻"), ("luck", "🍀 🐍"), ("pirate", "🏴 💀"),
                  ("gems", "💎 🔥"), ("food", "🍕 🐀")]},
        {"key": "numbers", "label": "Цифры", "opts": [("normal", "1 2 3"), ("super", "¹ ² ³"), ("circle", "① ② ③")]},
        {"key": "texture", "label": "Узор закрытых клеток",
         "opts": [("solid", "гладкие"), ("dot", "точки"), ("shade", "штрих"), ("diamond", "ромбы"), ("plus", "плюсы")]},
        {"key": "empty_dot", "label": "Точка в пустых клетках", "opts": ONOFF},
        {"key": "checker", "label": "Шахматные клетки", "opts": ONOFF},
        {"key": "cursor_style", "label": "Вид курсора",
         "opts": [("fill", "заливка"), ("brackets", "[ ]"), ("angle", "> <"), ("curly", "{ }"), ("bar", "▌ ▐")]},
        {"key": "cursor_color", "label": "Цвет курсора", "opts": COLOR_OPTS},
        {"key": "flag_color", "label": "Цвет флажков", "opts": COLOR_OPTS},
        {"key": "crosshair", "label": "Подсветка строки/столбца", "opts": ONOFF},
        {"key": "frame", "label": "Рамка поля",
         "opts": [("single", "тонкая"), ("double", "двойная"), ("round", "круглая"), ("bold", "жирная"), ("none", "без рамки")]},
        {"key": "win_fx", "label": "Эффект победы",
         "opts": [("fireworks", "салют"), ("confetti", "конфетти"), ("matrix", "матрица"), ("snow", "снегопад"),
                  ("hearts", "сердечки"), ("bubbles", "пузыри"), ("rockets", "ракеты"), ("spiral", "спираль"),
                  ("coins", "монетный дождь"), ("sparkle", "искры"), ("rain", "радужный дождь"),
                  ("random", "случайный"), ("off", "выкл")]},
        {"key": "boom_fx", "label": "Эффект взрыва",
         "opts": [("full", "волна"), ("nuke", "ядерный гриб"), ("fire", "пожар"), ("glitch", "глитч"),
                  ("ice", "заморозка"), ("shatter", "осколки"), ("lightning", "молния"), ("toxic", "токсичный"),
                  ("void", "чёрная дыра"), ("simple", "простой"), ("random", "случайный"), ("off", "выкл")]},
        {"key": "bg_fx", "label": "Фон меню",
         "opts": [("stars", "звёзды"), ("snow", "снег"), ("suits", "масти"), ("bubbles", "пузыри"), ("off", "выкл")]},
    ]),
    ("Игра", [
        {"key": "mode", "label": "Режим", "opts": MODES},
        {"key": "noguess", "label": "Поле без угадайки", "opts": ONOFF},
        {"key": "radar", "label": "Радар за комбо (V)", "opts": ONOFF},
        {"key": "safe", "label": "Безопасный первый ход",
         "opts": [("zone", "клетка и соседи"), ("cell", "только клетка"), ("off", "выкл")]},
        {"key": "chord", "label": "Открытие по цифре", "opts": ONOFF},
        {"key": "hints", "label": "Подсказки (+10 с)", "opts": [(0, "нет"), (3, "3"), (5, "5"), (-1, "без лимита")]},
        {"key": "wrap", "label": "Курсор через края", "opts": ONOFF},
        {"key": "hover", "label": "Курсор за мышью", "opts": ONOFF},
        {"key": "show_timer", "label": "Показывать таймер", "opts": ONOFF},
    ]),
    ("Звук", [
        {"key": "sfx", "label": "Звуки", "opts": ONOFF},
        {"key": "pack", "label": "Звуковой набор",
         "opts": [("arcade", "аркада 8-бит"), ("soft", "мягкий"), ("space", "космос"), ("bells", "колокольчики"),
                  ("organ", "орган"), ("marimba", "маримба"), ("laser", "лазеры"), ("deep", "глубокий бас"),
                  ("retro", "ретро-синт"), ("crystal", "хрусталь")]},
        {"key": "volume", "label": "Громкость", "opts": [(v, f"{v}%") for v in (20, 40, 60, 80, 100)]},
        {"key": "melody", "label": "Мелодия победы",
         "opts": [("fanfare", "фанфары"), ("levelup", "левел-ап"), ("chill", "спокойная"), ("march", "марш"),
                  ("magic", "волшебство"), ("chiptune", "чиптюн"), ("epic", "эпичная"), ("jingle", "джингл")]},
        {"key": "boom_snd", "label": "Звук взрыва",
         "opts": [("classic", "бабах"), ("nuke", "ядерный"), ("glass", "стекло"), ("zap", "разряд"),
                  ("bass", "басовый удар"), ("fail", "ва-ва-ваа"), ("bit", "8-бит"),
                 ("thunder", "гром"), ("cannon", "пушка"), ("laser", "лазер"), ("cartoon", "мультяшный"),
                 ("tuba", "грустная туба"), ("glitch", "глитч"), ("drum", "барабаны"), ("echo", "эхо"),
                 ("random", "случайный")]},
        {"key": "snd_move", "label": "Щелчок при движении", "opts": ONOFF},
        {"key": "snd_menu", "label": "Звуки меню", "opts": ONOFF},
    ]),
    ("Поле", [
        {"key": "cw", "label": "Свой уровень: ширина", "lo": 8, "hi": 40},
        {"key": "ch", "label": "Свой уровень: высота", "lo": 6, "hi": 24},
        {"key": "cm", "label": "Свой уровень: мины", "lo": 1, "hi": None},
    ]),
]
SOUND_TAB = TABS[2]
BJ_TABS = [
    ("Вид", [
        {"key": "bj_felt", "label": "Сукно стола", "opts": [("green", "зелёное"), ("blue", "синее"), ("red", "бордовое"),
                                                            ("purple", "фиолетовое"), ("teal", "бирюзовое"), ("black", "чёрное")]},
        {"key": "bj_face", "label": "Лицо карт", "opts": [("white", "белое"), ("cream", "винтажное"), ("dark", "тёмное")]},
        {"key": "bj_back", "label": "Рубашка", "opts": [("lattice", "решётка"), ("dots", "точки"), ("diamond", "ромбы"),
                                                        ("shade", "штрих"), ("waves", "волны"), ("royal", "королевская")]},
        {"key": "bj_backcolor", "label": "Цвет рубашки",
         "opts": [("red", "красный"), ("blue", "синий"), ("green", "зелёный"), ("purple", "фиолетовый"),
                  ("gold", "золотой"), ("black", "чёрный")]},
        {"key": "bj_four", "label": "Четырёхцветная колода", "opts": ONOFF},
        {"key": "bj_speed", "label": "Скорость раздачи",
         "opts": [("slow", "медленно"), ("normal", "обычно"), ("fast", "быстро"), ("instant", "мгновенно")]},
    ]),
    ("Игра", [
        {"key": "bj_decks", "label": "Колод в башмаке", "opts": [(n, str(n)) for n in (1, 2, 4, 6, 8)]},
        {"key": "bj_h17", "label": "Дилер берёт на мягких 17", "opts": ONOFF},
        {"key": "bj_hint", "label": "Советы по стратегии", "opts": ONOFF},
    ]),
    SOUND_TAB,
]
CK_TABS = [
    ("Вид", [
        {"key": "ck_board", "label": "Доска", "opts": [("wood", "дерево"), ("marble", "мрамор"), ("green", "турнирная"),
                                                      ("ocean", "океан"), ("rose", "розовая"), ("neon", "неон"), ("coal", "уголь")]},
        {"key": "ck_pieces", "label": "Цвет шашек", "opts": [("classic", "классика"), ("redwhite", "красно-белые"),
                                                            ("gold", "золото"), ("candy", "конфетные"), ("fire", "огонь")]},
        {"key": "ck_style", "label": "Форма шашек", "opts": [("disk", "диски"), ("ring", "кольца"), ("gem", "самоцветы"),
                                                            ("star", "звёзды")]},
        {"key": "ck_size", "label": "Размер доски", "opts": [("big", "крупная"), ("mid", "средняя"), ("small", "мелкая")]},
        {"key": "ck_hints", "label": "Подсветка ходов", "opts": ONOFF},
        {"key": "ck_anim", "label": "Анимация ходов", "opts": ONOFF},
    ]),
    ("Игра", [
        {"key": "ck_foe", "label": "Соперник", "opts": [("ai", "компьютер"), ("two", "вдвоём")]},
        {"key": "ck_level", "label": "Сложность", "opts": [("easy", "лёгкая"), ("medium", "средняя"),
                                                          ("hard", "сложная"), ("master", "мастер")]},
        {"key": "ck_color", "label": "Вы играете за", "opts": [("w", "белых"), ("b", "чёрных")]},
        {"key": "ck_rules", "label": "Правила", "opts": [("ru", "русские"), ("en", "английские")]},
        {"key": "ck_rotate", "label": "Переворот доски вдвоём", "opts": ONOFF},
    ]),
    SOUND_TAB,
]
G2_TABS = [
    ("Вид", [
        {"key": "g2_colors", "label": "Цвета плиток", "opts": [("classic", "классика"), ("neon", "неон"), ("ocean", "океан"),
                                                              ("fire", "огонь"), ("mono", "монохром")]},
    ]),
    ("Игра", [{"key": "g2_size", "label": "Размер поля", "opts": [(n, f"{n}×{n}") for n in (4, 5, 6)]}]),
    SOUND_TAB,
]
SPEC = [s for group in (TABS, BJ_TABS[:2], CK_TABS[:2], G2_TABS[:2]) for _, specs in group for s in specs]

DESCRIPTIONS = {
    "theme": "Цвета всего: поле, меню, настройки.", "zoom": "Авто подбирает самый крупный размер, который помещается в окно.", "symbols": "Эмодзи лучше всего смотрятся в Windows Terminal.",
    "numbers": "Кружки есть не в каждом шрифте.", "win_fx": "Играет после победы во всех играх. Любая клавиша — пропуск.",
    "boom_fx": "Что происходит на поле, когда вы подорвались.", "bg_fx": "Живой фон по краям меню и настроек.",
    "noguess": "Поле всегда решается логикой, без «50 на 50».", "radar": "Заряд за каждые 10 комбо, клавиша V.",
    "pack": "Тембр всех звуков.", "boom_snd": "Звук при подрыве.", "melody": "Играет после победы.",
    "snd_move": "Тихий щелчок на каждый шаг курсора.", "bj_hint": "Подсказывает ход по базовой стратегии.",
    "bj_h17": "С этим правилом казино играет чуть выгоднее для себя.",
    "ck_rules": "Русские: простые бьют назад, дамка ходит на всю диагональ.",
    "ck_level": "«Мастер» думает до 4 секунд на ход.", "ck_rotate": "Доска поворачивается к тому, кто ходит.",
}

# что трогает кнопка «Случайный стиль»
STYLE_KEYS = ("theme", "symbols", "numbers", "texture", "cursor_style", "cursor_color", "frame",
              "bj_felt", "bj_face", "bj_back", "bj_backcolor", "ck_board", "ck_pieces", "ck_style", "g2_colors")

LEVELS = {
    "1": ("Новичок", 9, 9, 10),
    "2": ("Любитель", 16, 16, 40),
    "3": ("Профи", 30, 16, 99),
}
BLITZ_TIME = {"1": 30, "2": 90, "3": 240}

ACHIEVEMENTS = [
    ("first", "Первая кровь", "выиграть первую игру"),
    ("fast", "Молния", "пройти Новичка быстрее 20 с"),
    ("pro", "Профессионал", "победить на уровне Профи"),
    ("noflag", "Без флагов", "победить, не поставив ни одного флажка"),
    ("combo15", "Комбо-мастер", "набрать комбо x15"),
    ("cascade", "Лавина", "открыть 50+ клеток одним ходом"),
    ("streak3", "Серия", "три победы подряд"),
    ("ten", "Ветеран", "10 побед"),
    ("blitz", "Спринтер", "победить в Блице"),
    ("fog", "Слепой дзен", "победить в Тумане"),
    ("flawless", "Неуязвимый", "пройти «3 жизни», не потеряв ни одной"),
    ("daily", "Задача дня", "решить ежедневное поле"),
    ("boom10", "Сапёр-экспериментатор", "подорваться 10 раз"),
]

DATA_DIR = os.path.join(os.environ.get("APPDATA") or os.path.dirname(os.path.abspath(__file__)), "pysaper")
DATA_FILE = os.path.join(DATA_DIR, "data.json")

DATA = {"settings": dict(DEFAULT_CFG), "best": {}, "daily": {}, "ach": {},
        "stats": {"played": 0, "won": 0, "streak": 0, "best_streak": 0, "best_combo": 0, "best_score": 0},
        "bj": {"bank": 1000, "best": 1000, "hands": 0, "wins": 0, "bj": 0},
        "ck": {"wins": 0, "losses": 0, "draws": 0}, "g2048": {}, "profile": {}}
CFG = DATA["settings"]
RANDOM_THEME = [0]      # какая тема выпала при «случайной»


def clamp_custom():
    CFG["cw"] = max(8, min(40, CFG["cw"]))
    CFG["ch"] = max(6, min(24, CFG["ch"]))
    CFG["cm"] = max(1, min(CFG["cw"] * CFG["ch"] - 9, CFG["cm"]))


def sanitize():
    for spec in SPEC:
        k = spec["key"]
        if "opts" in spec:
            if not any(v == CFG.get(k) and type(v) is type(CFG.get(k)) for v, _ in spec["opts"]):
                CFG[k] = DEFAULT_CFG[k]
        else:
            try:
                CFG[k] = int(CFG[k])
            except Exception:
                CFG[k] = DEFAULT_CFG[k]
    clamp_custom()


def load_data():
    try:
        with open(DATA_FILE, encoding="utf-8") as f:
            raw = json.load(f)
        old = raw.get("settings", {})
        if old.get("frame") is False:       # настройки от прошлой версии
            old["frame"] = "none"
        CFG.update({k: v for k, v in old.items() if k in DEFAULT_CFG})
        for part in ("best", "daily", "ach", "stats", "bj", "ck", "g2048", "profile"):
            DATA[part].update(raw.get(part, {}))
    except Exception:
        pass


def save_data():
    try:
        os.makedirs(DATA_DIR, exist_ok=True)
        with open(DATA_FILE, "w", encoding="utf-8") as f:
            json.dump(DATA, f, ensure_ascii=False, indent=2)
    except Exception:
        pass


def theme():
    i = RANDOM_THEME[0] if CFG["theme"] == -1 else CFG["theme"]
    T = THEMES[i % len(THEMES)]
    if CFG.get("ui_accent", "theme") != "theme":
        T = dict(T, accent=pick_color("ui_accent", T["accent"]))
    return T


def pick_color(key, default):
    v = CFG[key]
    if v == "theme":
        return default
    if v == "rainbow":
        return hsv((time.time() * 0.4) % 1)
    return COLORS[v]


def get_level(k):
    if k == "c":
        return ("Свой", CFG["cw"], CFG["ch"], CFG["cm"])
    if k == "d":
        return ("Задача дня", 16, 16, 40)
    return LEVELS[k]


def best_key(level, mode):
    return level if mode == "classic" else f"{level}:{mode}"


def today():
    return time.strftime("%Y-%m-%d")


# ───────────────────────────────── звуки ─────────────────────────────────
# Звуки синтезируются прямо здесь, сохраняются в .wav и играются асинхронно,
# поэтому игра не «замирает», пока звучит мелодия.

RATE = 22050
SOUND_VERSION = 3

NOTE = {n: 440.0 * 2 ** ((i - 9) / 12.0) for i, n in enumerate(
    ["C4", "C#4", "D4", "D#4", "E4", "F4", "F#4", "G4", "G#4", "A4", "A#4", "B4"])}
for _n, _f in list(NOTE.items()):
    NOTE[_n[:-1] + "3"] = _f / 2
    NOTE[_n[:-1] + "5"] = _f * 2
    NOTE[_n[:-1] + "6"] = _f * 4

PACKS = {   # форма волны, спад, множитель высоты, эхо (задержка, сила)
    "arcade": ("square", 3.0, 1.0, None),
    "soft": ("sine", 5.0, 1.0, None),
    "space": ("saw", 3.5, 0.75, (0.09, 0.45)),
    "bells": ("bell", 6.0, 2.0, (0.12, 0.3)),
    "organ": ("organ", 2.0, 1.0, None),
    "marimba": ("wood", 7.0, 1.0, None),
    "laser": ("pulse", 3.0, 1.3, (0.06, 0.45)),
    "deep": ("tri", 3.0, 0.5, (0.11, 0.35)),
    "retro": ("fm", 3.5, 1.0, None),
    "crystal": ("sine", 4.0, 2.0, (0.15, 0.5)),
}


def osc(shape, p):
    """Значение волны для фазы p (в периодах)."""
    x = p % 1.0
    if shape == "square":
        return 0.55 if x < 0.35 else -0.3
    if shape == "saw":
        return (2 * x - 1) * 0.6
    if shape == "bell":
        return (math.sin(2 * math.pi * x) + 0.5 * math.sin(2 * math.pi * p * 2.76)
                + 0.25 * math.sin(2 * math.pi * p * 5.4)) / 1.5
    if shape == "organ":
        a = 2 * math.pi * p
        return (math.sin(a) + 0.5 * math.sin(2 * a) + 0.3 * math.sin(4 * a)) / 1.6
    if shape == "wood":
        return (math.sin(2 * math.pi * p) + 0.35 * math.sin(8 * math.pi * p)) / 1.25
    if shape == "pulse":
        return 0.7 if x < 0.12 else -0.1
    if shape == "fm":
        return math.sin(2 * math.pi * p + 2.2 * math.sin(4 * math.pi * p)) * 0.8
    if shape == "tri":
        return 4 * abs(x - 0.5) - 1
    return math.sin(2 * math.pi * x)


def tone(freq, dur, shape, decay=4.0, to=None, amp=1.0):
    """Нота; to — частота в конце (для «свиста»)."""
    n = int(RATE * dur)
    out, p = [0.0] * n, 0.0
    attack = max(1, int(RATE * 0.004))
    release = max(1, int(RATE * 0.008))
    for i in range(n):
        t = i / n
        f = freq if to is None else freq * (to / freq) ** t
        p += f / RATE
        env = math.exp(-decay * t) * min(1.0, i / attack, (n - i) / release)
        out[i] = osc(shape, p) * env * amp
    return out


def noise(dur, decay=4.0, smooth=0.5, amp=1.0):
    """Шум с фильтром: чем больше smooth, тем глуше (для взрывов)."""
    rng = random.Random(7)
    n = int(RATE * dur)
    out, v = [0.0] * n, 0.0
    gain = 1 + smooth * 3
    for i in range(n):
        v = v * smooth + (rng.random() * 2 - 1) * (1 - smooth)
        out[i] = v * gain * math.exp(-decay * i / n) * min(1.0, i / 40.0) * amp
    return out


def seq(*parts):
    """Склеивает куски; (кусок, начало_в_секундах) накладываются друг на друга."""
    total = max(int(RATE * at) + len(w) for w, at in parts)
    out = [0.0] * total
    for w, at in parts:
        s = int(RATE * at)
        for i, v in enumerate(w):
            out[s + i] += v
    return out


def arp(notes, step, dur, shape, decay, mul=1.0, amp=0.8):
    return seq(*[(tone(NOTE[n] * mul, dur, shape, decay, amp=amp), i * step) for i, n in enumerate(notes)])


def build_sound(name, pack, melody, boom="classic", var=""):
    shape, dec, mul, echo = PACKS[pack]

    def t(f, d, k=1.0, to=None, amp=0.8):
        if pack == "laser" and to is None:
            to = f * 0.6
        return tone(f * mul, d, shape, dec * k, None if to is None else to * mul, amp)

    scale = ["C4", "D4", "E4", "G4", "A4", "C5", "D5", "E5", "G5", "A5", "C6"]
    extra = build_extra(name, var)
    if extra is not None:
        return extra
    if name == "card":
        return seq((noise(0.07, 6, 0.35, 0.5), 0), (tone(900, 0.03, "tri", 5, 400, 0.3), 0.01))
    if name == "shuffle":
        return seq(*[(noise(0.05, 5, 0.3, 0.4), i * 0.045) for i in range(10)])
    if name == "chip":
        return seq((tone(2200, 0.05, "bell", 5, amp=0.5), 0), (tone(2900, 0.08, "bell", 6, amp=0.4), 0.045))
    if name == "piece":
        return seq((noise(0.05, 7, 0.7, 0.7), 0), (tone(220, 0.07, "sine", 5, 150, 0.7), 0))
    if name == "capture":
        return seq((noise(0.06, 6, 0.5, 0.8), 0), (tone(300, 0.1, "square", 4, 120, 0.5), 0), (t(660, 0.08), 0.07))
    if name == "king":
        return arp(["C5", "E5", "G5", "C6"], 0.07, 0.25, "bell", 4, amp=0.7)
    if name == "bjwin":
        return arp(["G4", "C5", "E5", "G5"], 0.08, 0.22, shape, dec, mul, 0.7)
    if name == "bjlose":
        return arp(["E4", "D#4", "D4", "C4"], 0.13, 0.22, shape, dec * 0.6, mul, 0.6)
    if name == "push":
        return arp(["E4", "E4"], 0.14, 0.14, shape, dec, mul, 0.6)
    if name == "slide":
        return tone(240, 0.07, "sine", 3, 480, 0.4)
    if name == "merge":
        return seq((t(520, 0.07, amp=0.5), 0), (t(780, 0.11, amp=0.5), 0.05))
    if name == "boom" and boom != "classic":
        if boom == "nuke":
            return seq((tone(2400, 0.25, "sine", 1, 200, 0.3), 0), (noise(2.4, 3, 0.93, 1.0), 0.22),
                       (noise(2.4, 5, 0.7, 0.6), 0.22), (tone(90, 2.0, "sine", 2.5, 20, 1.0), 0.22))
        if boom == "glass":
            rng = random.Random(3)
            return seq((noise(0.3, 7, 0.0, 0.7), 0),
                       *[(tone(rng.uniform(1800, 6000), 0.18, "bell", 6, amp=0.3), rng.uniform(0, 0.55))
                         for _ in range(22)])
        if boom == "zap":
            return seq((tone(1800, 0.5, "saw", 2, 60, 0.7), 0), (noise(0.5, 4, 0.1, 0.5), 0),
                       (tone(1200, 0.35, "square", 3, 40, 0.4), 0.12))
        if boom == "bass":
            return seq((tone(120, 1.3, "sine", 3, 25, 1.0), 0), (noise(0.12, 5, 0.8, 0.7), 0))
        if boom == "fail":
            return seq(*[(tone(NOTE[n], d, "saw", 1.2, NOTE[n] * 0.96, 0.6), at) for n, at, d in
                         (("D#4", 0, 0.28), ("D4", 0.32, 0.28), ("C#4", 0.64, 0.28), ("C4", 0.96, 0.8))])
        if boom == "thunder":
            return seq((noise(0.08, 8, 0.0, 0.9), 0), (noise(2.2, 1.8, 0.96, 1.0), 0.05),
                       (tone(55, 2.0, "sine", 1.5, 30, 0.9), 0.05), (noise(1.2, 3, 0.9, 0.7), 0.9))
        if boom == "cannon":
            return seq((noise(0.05, 10, 0.0, 1.0), 0), (tone(180, 0.6, "sine", 4, 35, 1.0), 0),
                       (noise(0.9, 4, 0.85, 0.8), 0.02))
        if boom == "laser":
            return seq((tone(2400, 0.5, "saw", 2.5, 150, 0.6), 0), (tone(1200, 0.5, "pulse", 3, 80, 0.4), 0.05),
                       (noise(0.3, 6, 0.2, 0.4), 0.45))
        if boom == "cartoon":
            return seq((tone(1400, 0.7, "sine", 1.2, 150, 0.7), 0), (tone(130, 0.25, "square", 4, 60, 0.7), 0.7),
                       (tone(200, 0.35, "sine", 3, 520, 0.6), 0.95))
        if boom == "tuba":
            return seq(*[(tone(f, d, "organ", 1.3, f * 0.97, 0.7), at) for f, at, d in
                         ((196, 0, 0.3), (185, 0.33, 0.3), (175, 0.66, 0.3), (165, 0.99, 1.0))])
        if boom == "glitch":
            rng = random.Random(9)
            return seq((noise(0.3, 3, 0.1, 0.5), 0),
                       *[(tone(rng.uniform(80, 2400), 0.04, "square", 1, amp=0.5), i * 0.04) for i in range(18)])
        if boom == "drum":
            return seq((tone(140, 0.35, "sine", 5, 45, 1.0), 0), (noise(0.2, 6, 0.5, 0.6), 0),
                       (tone(100, 0.4, "sine", 5, 40, 0.9), 0.25), (noise(0.3, 5, 0.4, 0.7), 0.25),
                       (tone(80, 0.9, "sine", 3, 30, 1.0), 0.5), (noise(0.8, 4, 0.8, 0.8), 0.5))
        if boom == "echo":
            base = seq((noise(0.9, 4.5, 0.7, 0.8), 0), (tone(130, 0.8, "sine", 3, 30, 1.0), 0))
            return seq((base, 0), ([v * 0.5 for v in base], 0.4), ([v * 0.25 for v in base], 0.8))
        return seq(*[(tone(900 - i * 80, 0.07, "square", 1, amp=0.7), i * 0.055) for i in range(11)])
    if name.startswith("open"):                 # open0..open10: чем выше комбо, тем выше нота
        f = NOTE[scale[int(name[4:])]]
        w = seq((t(f, 0.09), 0), (t(f * 1.5, 0.07, amp=0.35), 0.025))
    elif name == "cascade":
        w = arp(["C4", "E4", "G4", "C5", "E5", "G5", "C6"], 0.035, 0.14, shape, dec, mul, 0.6)
    elif name == "big":
        w = seq((arp(["C4", "G4", "C5", "E5", "G5", "C6", "G5", "C6"], 0.045, 0.22, shape, dec, mul, 0.6), 0),
                (noise(0.5, 5, 0.85, 0.3), 0))
    elif name == "flag":
        w = seq((t(520, 0.06), 0), (t(880, 0.1), 0.05))
    elif name == "unflag":
        w = seq((t(780, 0.06), 0), (t(440, 0.1), 0.05))
    elif name == "move":
        w = tone(1400, 0.018, "tri", 5, amp=0.25)
    elif name == "menu":
        w = t(660, 0.045, amp=0.4)
    elif name == "select":
        w = seq((t(660, 0.06), 0), (t(990, 0.12), 0.05))
    elif name == "deny":
        w = seq((t(180, 0.09, 0.4), 0), (t(150, 0.14, 0.4), 0.1))
    elif name == "hint":
        w = arp(["E5", "B4", "E5", "B5"], 0.06, 0.18, shape, dec, mul, 0.6)
    elif name == "radar":
        w = seq((t(300, 0.35, 0.5, to=1600), 0), (t(1500, 0.18), 0.36), (t(1500, 0.18, amp=0.35), 0.5))
    elif name == "charge":
        w = arp(["G4", "C5", "E5", "G5"], 0.05, 0.15, shape, dec, mul)
    elif name == "hurt":
        w = seq((noise(0.35, 5, 0.8, 0.9), 0), (tone(220, 0.35, "square", 3, 60, 0.6), 0))
    elif name == "tick":
        w = tone(1100, 0.04, "square", 3, amp=0.35)
    elif name == "pause":
        w = arp(["G4", "C4"], 0.09, 0.14, shape, dec, mul)
    elif name == "ach":
        w = arp(["C5", "E5", "G5", "C6", "G5", "C6"], 0.085, 0.3, "bell", 4, amp=0.7)
    elif name == "boom":
        w = seq((noise(1.4, 4.5, 0.55, 0.8), 0), (noise(1.4, 3, 0.95, 1.0), 0),
                (tone(150, 1.1, "sine", 3, 28, 1.0), 0), (tone(300, 0.15, "square", 3, 40, 0.5), 0))
    elif name == "win":
        tunes = {   # (нота, начало, длина)
            "march": [("G4", 0, .15), ("G4", .18, .15), ("G4", .36, .15), ("C5", .54, .4), ("G4", .96, .15),
                      ("C5", 1.14, .15), ("E5", 1.32, .7)],
            "magic": [(n, i * .07, .5) for i, n in enumerate(
                ["C5", "E5", "G5", "B5", "D6", "G5", "B5", "D6", "E6", "G6"])],
            "chiptune": [(n, i * .08, .1) for i, n in enumerate(
                ["C5", "G4", "C5", "E5", "G5", "E5", "G5", "C6", "A#5", "C6"])] + [("C6", .82, .5)],
            "epic": [("C3", 0, 1.9), ("G3", 0, .6), ("C4", .3, .5), ("D#4", .6, .5), ("G4", .9, .5),
                     ("G#3", .9, .5), ("A#3", 1.35, .5), ("A#4", 1.35, .45), ("C4", 1.8, 1.0), ("E4", 1.8, 1.0),
                     ("G4", 1.8, 1.0), ("C5", 1.8, 1.0)],
            "jingle": [("E5", 0, .14), ("E5", .16, .14), ("E5", .32, .28), ("E5", .64, .14), ("E5", .8, .14),
                       ("E5", .96, .28), ("E5", 1.28, .14), ("G5", 1.44, .14), ("C5", 1.6, .2),
                       ("D5", 1.78, .1), ("E5", 1.9, .5)],
        }
        if melody in tunes:
            w = seq(*[(tone(NOTE[n] * mul, d, shape, 2.0, amp=0.55), at) for n, at, d in tunes[melody]])
        elif melody == "levelup":
            w = seq((arp(["C4", "D4", "E4", "G4", "C5", "D5", "E5", "G5"], 0.06, 0.12, shape, dec, mul), 0),
                    (arp(["C6"], 0, 0.7, shape, dec * 0.6, mul), 0.5),
                    (arp(["E5"], 0, 0.7, shape, dec * 0.6, mul, 0.5), 0.5),
                    (arp(["G5"], 0, 0.7, shape, dec * 0.6, mul, 0.5), 0.5))
        elif melody == "chill":
            w = arp(["C4", "G4", "E5", "D5", "G4", "C5"], 0.22, 0.7, "bell", 4, amp=0.6)
        else:
            parts = [(["C5"], 0, .13), (["C5"], .14, .13), (["C5"], .28, .13), (["C5", "E4", "G4"], .42, .4),
                     (["G#4", "C4"], .72, .35), (["A#4", "D4"], 1.0, .35), (["C5", "E4", "G4", "C4"], 1.28, .8)]
            w = seq(*[(tone(NOTE[n] * mul, d, shape, 2.2, amp=0.8 if i == 0 else 0.35), at)
                      for ns, at, d in parts for i, n in enumerate(ns)])
    elif name == "record":
        w = arp(["C5", "E5", "G5", "C6", "E5", "G5", "C6", "E6"],
                0.07, 0.3, shape, dec, mul, 0.6)
    else:
        w = t(440, 0.1)
    if echo and name not in ("move", "menu", "tick", "boom"):
        delay, k = echo
        w = seq((w, 0), ([v * k for v in w], delay), ([v * k * k for v in w], delay * 2))
    return w


class Sound:
    """Играет по одному звуку за раз; важные (взрыв, победа) не перебиваются мелкими."""

    def __init__(self):
        self.busy_until, self.prio = 0.0, 0

    def path(self, name):
        pack, vol, melody, boom = CFG["pack"], CFG["volume"], CFG["melody"], CFG["boom_snd"]
        var = variant(name)
        extra = f"_{var}" if var else ""
        folder = os.path.join(DATA_DIR, f"sounds{SOUND_VERSION}")
        path = os.path.join(folder, f"{pack}_{name}{extra}_{vol}.wav")
        if not os.path.exists(path):
            os.makedirs(folder, exist_ok=True)
            data = build_sound(name, pack, melody, boom, var)
            peak = max(1.0, max(abs(v) for v in data))      # без перегруза
            k = 30000 * (vol / 100.0) / peak
            pcm = array.array("h", (int(v * k) for v in data))
            with wave.open(path + ".tmp", "wb") as f:
                f.setnchannels(1)
                f.setsampwidth(2)
                f.setframerate(RATE)
                f.writeframes(pcm.tobytes())
            os.replace(path + ".tmp", path)
        return path

    def play(self, name, prio=1):
        if not CFG["sfx"] or winsound is None:
            return
        now = time.time()
        if now < self.busy_until and prio < self.prio:
            return
        try:
            if name == "boom" and CFG["boom_snd"] == "random":
                CFG["boom_snd"] = random.choice(BOOM_SOUNDS)
                try:
                    path = self.path(name)
                finally:
                    CFG["boom_snd"] = "random"
            else:
                path = self.path(name)
            winsound.PlaySound(path, winsound.SND_FILENAME | winsound.SND_ASYNC | winsound.SND_NODEFAULT)
            with wave.open(path, "rb") as f:
                length = f.getnframes() / f.getframerate()
            self.busy_until, self.prio = time.time() + (length if prio > 1 else 0), prio
        except Exception:
            pass

    def menu(self, name="menu"):
        if CFG["snd_menu"]:
            self.play(name)

    def stop(self):
        try:
            if winsound is not None:
                winsound.PlaySound(None, 0)
        except Exception:
            pass


BOOM_SOUNDS = ["classic", "nuke", "glass", "zap", "bass", "fail", "bit", "thunder", "cannon", "laser",
               "cartoon", "tuba", "glitch", "drum", "echo"]
SND = Sound()


# ──────────────────────────── интерфейс: общее ───────────────────────────

# крупные буквы: 6 строк «пикселей» превращаются в 3 строки полублоков
_GLYPHS = {
    "С": "..... .###. #.... #.... #.... .###.", "А": "..... .###. #...# ##### #...# #...#",
    "П": "..... ##### #...# #...# #...# #...#", "Ё": ".#.#. ##### #.... ####. #.... #####",
    "Р": "..... ####. #...# ####. #.... #....", "И": "..... #...# #..## #.#.# ##..# #...#",
    "Г": "..... ##### #.... #.... #.... #....", "Ы": "..... #...# #...# ###.# #.#.# ###.#",
    "Ш": "..... #.#.# #.#.# #.#.# #.#.# #####", "К": "..... #..#. #.#.. ##... #.#.. #..#.",
    "Б": "..... ##### #.... ####. #...# ####.", "Л": "..... ..### .#..# .#..# .#..# #...#",
    "Э": "..... .###. ....# ..### ....# .###.", "Д": "..... .###. .#.#. .#.#. ##### #...#",
    "Ж": "..... #.#.# .###. ..#.. .###. #.#.#", "Е": "..... ##### #.... ####. #.... #####",
    "2": "..... ####. ....# .###. #.... #####", "0": "..... .###. #..## #.#.# ##..# .###.",
    "4": "..... #..#. #..#. ##### ...#. ...#.", "8": "..... .###. #...# .###. #...# .###.",
    "В": "..... ####. #...# ####. #...# ####.", "Т": "..... ##### ..#.. ..#.. ..#.. ..#..",
    "М": "..... #...# ##.## #.#.# #...# #...#", "Н": "..... #...# #...# ##### #...# #...#",
    "О": "..... .###. #...# #...# #...# .###.", "З": "..... ####. ....# .###. ....# ####.",
    " ": "... ... ... ... ... ...",
}


def gradient(t):
    """Плавный перелив по цветам темы, t — любое число."""
    T = theme()
    stops = LOGO_PALETTES[CFG["ui_logo"]] or [T["nums"][0], T["nums"][3], T["nums"][2], T["nums"][4], T["nums"][1]]
    t = (t % 1.0) * len(stops)
    i = int(t)
    return mix(stops[i], stops[(i + 1) % len(stops)], t - i)


def big_text(word, phase=0.0):
    rows = [""] * 6
    for ch in word:
        glyph = _GLYPHS.get(ch, _GLYPHS[" "]).split()
        for i in range(6):
            rows[i] += glyph[i] + "."
    width = len(rows[0]) - 1
    out = []
    for y in range(0, 6, 2):
        line = ""
        for x in range(width):
            top, bot = rows[y][x] == "#", rows[y + 1][x] == "#"
            ch = "█" if top and bot else "▀" if top else "▄" if bot else " "
            line += " " if ch == " " else fgs(gradient(x / (width * 1.6) - phase)) + ch
        out.append(line + "\033[39m")
    return out


def pad_to(s, width):
    return s + " " * max(0, width - vlen(s))


def center(s, width):
    left = max(0, (width - vlen(s)) // 2)
    return pad_to(" " * left + s, width)


def panel(content, width, title="", color=None):
    """Рамка с заголовком. width — внутренняя ширина."""
    T = theme()
    b = fgs(color or T["border"])
    tl, tr, bl, br, h, v = BORDERS[CFG["ui_border"]]
    head = f"─ {title} " if title else ""
    top = b + tl + ((h + " " + BOLD + fgs(T["accent"]) + title + NOBOLD + b + " ") if title else "")
    top += h * (width - len(head)) + tr + RESET
    body = [b + v + RESET + pad_to(line, width) + RESET + b + v + RESET for line in content]
    return [top] + body + [b + bl + h * width + br + RESET]


def highlight(text, width, strong=0.45):
    """Полоса выделения с плавным затуханием вправо. text — без ANSI-кодов."""
    T = theme()
    text = pad_to(text, width)
    style = CFG["ui_select"]
    if style == "line":
        return "\033[4m" + tc(T["accent"], text, True) + "\033[24m" + RESET
    if style == "arrows":
        return tc(T["accent"], text.rstrip() + " ◀", True) + " " * max(0, width - len(text.rstrip()) - 2) + RESET
    if style == "solid":
        strong = 0.6
        flat = mix(T["open"][0], T["accent"], strong)
        return bgs(flat) + tc((255, 255, 255) if sum(flat) < 420 else (20, 20, 25), text, True) + RESET
    a = mix(T["open"][0], T["accent"], strong)
    z = mix(T["open"][0], T["accent"], 0.08)
    fg = (255, 255, 255) if sum(a) < 420 else (20, 20, 25)
    out = BOLD
    for i, ch in enumerate(text):
        out += bgs(mix(a, z, i / max(1, width - 1))) + fgs(fg if i < width * 0.6 else T["text"]) + ch
    return out + RESET


def backdrop(left, right, cols, rows):
    """Анимированный фон по бокам от панели."""
    kind = CFG["bg_fx"]
    if kind == "off":
        return ""
    T = theme()
    chars = {"stars": "·•✦·+", "snow": "·∙*·•", "suits": "♠♥♦♣", "bubbles": "∘○°·"}[kind]
    out, now = [], time.time()
    rng = random.Random(5)
    for i in range(cols // 3):
        x, y0 = rng.randrange(max(1, cols - 1)), rng.randrange(max(1, rows))
        speed, phase = rng.uniform(0.4, 1.8), rng.random()
        if left - 2 <= x <= right + 1:
            continue
        if kind == "stars":
            y, bright = y0, 0.25 + 0.55 * abs(math.sin(now * speed + phase * 6))
        else:
            direction = -1 if kind == "bubbles" else 1
            y, bright = int(y0 + direction * now * speed * 1.5) % rows, 0.3 + 0.4 * phase
        base = T["nums"][i % 6] if kind == "suits" else T["accent"]
        out.append(f"\033[{y + 1};{x + 1}H" + tc(mix((20, 20, 25), base, bright), chars[i % len(chars)]))
    return "".join(out)


def present(lines, regions=()):
    """Выводит кадр. regions: (x1, x2, номер_строки, id) — что можно кликнуть."""
    vp, text = screen(lines)
    LAYOUT["hit"] = [(x1, x2, vp + i, key) for x1, x2, i, key in regions]
    return text


def hit_test(x, y):
    for x1, x2, yy, key in LAYOUT.get("hit", []):
        if y == yy and x1 <= x < x2:
            return key
    return None


BTN_ICONS = {"r": "↻", "m": "☰", "p": "‖", "h": "✦", "o": "⚙", "u": "↶", "t": "★", "enter": "▶",
             "s": "■", "d": "×", "a": "✪"}


def button_bar(buttons, line_index, cols):
    """Ряд красивых кнопок [(клавиша, подпись)] по центру: (строка, кликабельные зоны)."""
    T = theme()
    hover = hit_test(MOUSE[1], MOUSE[2]) if MOUSE[0] in ("move", "click") else None
    caps = {"left": "←", "up": "↑", "down": "↓", "right": "→", "enter": "Enter"}
    acc = T["accent"]
    badge_fg = (20, 20, 25) if sum(acc) > 380 else (255, 255, 255)
    parts, total = [], 0
    for key, label in buttons:
        badge = f" {caps.get(key, key.upper())} "
        icon = BTN_ICONS.get(key, "")
        body = " " + (icon + " " if icon else "") + (label + " " if label else "")
        parts.append((key, badge, body))
        total += len(badge) + len(body)
    total += 2 * (len(parts) - 1)
    x = max(0, (cols - total) // 2)
    row, regions = " " * x, []
    for key, badge, body in parts:
        on = key == hover
        row += (bgs(mix(acc, (255, 255, 255), 0.3) if on else acc) + fgs(badge_fg) + BOLD + badge + NOBOLD
                + bgs(mix(T["open"][0], acc, 0.6 if on else 0.28))
                + fgs((255, 255, 255) if on else T["text"]) + (BOLD if on else "") + body + NOBOLD + RESET + "  ")
        regions.append((x, x + len(badge) + len(body), line_index, key))
        x += len(badge) + len(body) + 2
    return row, regions


def pick(build, store, slot):
    """Красивое меню. build() -> (слово, подзаголовок, пункты, подвал).
    Пункт: dict(id, text, right, sep, glow). Возвращает (id, клавиша)."""
    sel = store.get(slot, 0)
    clear()
    last = None
    dirty = True
    while True:
        word, subtitle, items, footer = build()
        sel %= len(items)
        if dirty:
            T = theme()
            cols, rows = term()
            width = min(66, cols - 4)
            pad = " " * max(0, (cols - width - 2) // 2)
            now = time.time()
            logo = big_text(word, now * 0.12 if CFG["ui_anim"] else 0)
            if rows < 28:
                logo = [tc(T["accent"], " ".join(word), True)]
            lines = [" " * max(0, (cols - vlen(l)) // 2) + l for l in logo]
            lines.append(" " * max(0, (cols - vlen(subtitle)) // 2) + tc(T["dim"], subtitle))
            body, where = [], {}
            room = max(5, rows - len(lines) - len(footer) - 5)
            first = min(max(0, sel - room // 2), max(0, len(items) - room))
            if first:
                body.append(tc(T["dim"], "   ▲ ещё"))
            for i, it in list(enumerate(items))[first:first + room]:
                if it.get("sep"):
                    body.append(tc(T["border"], "  " + "┄" * (width - 4)))
                right = it.get("right", "")
                text = ("▶ " if i == sel else "  ") + it["text"]
                gap = " " * max(1, width - 4 - vlen(text) - vlen(right))
                where[i] = len(body)
                if i == sel:
                    body.append(" " + highlight(" " + text + gap + right, width - 2))
                else:
                    color = gradient(now * 0.25) if it.get("glow") else T["text"]
                    body.append("  " + tc(color, text, bool(it.get("glow"))) + gap + tc(T["dim"], right))
            if first + room < len(items):
                body.append(tc(T["dim"], "   ▼ ещё"))
            top = len(lines)
            lines += [pad + l for l in panel(body, width)]
            lines += [" " * max(0, (cols - vlen(f)) // 2) + tc(T["dim"], f) for f in footer]
            regions = [(len(pad), len(pad) + width + 2, top + 1 + where[i], i) for i in where]
            put(present(lines, regions) + backdrop(len(pad), len(pad) + width + 2, cols, rows))
            dirty = False
        k = read_key()
        if k is None:
            time.sleep(0.015)
            sig = (term(), int(time.time() * 5))
            if sig != last:
                if last and sig[0] != last[0]:
                    clear()
                last = sig
                dirty = True
            continue
        if k == "mouse":
            kind, x, y, b = MOUSE
            idx = hit_test(x, y)
            if kind == "wheel":
                k = "up" if b > 0 else "down"
            elif kind == "move":
                if idx is not None and idx != sel:
                    sel, dirty = idx, True
                    SND.menu()
                continue
            elif kind == "click" and idx is not None and b in (1, 2):
                sel = idx
                k = "enter" if b == 1 else "left"
            else:
                continue
        dirty = True
        k = {"w": "up", "a": "left", "d": "right", "space": "enter"}.get(k, k)
        if k in ("up", "down"):
            sel = (sel + (1 if k == "down" else -1)) % len(items)
            SND.menu()
            continue
        store[slot] = sel
        return items[sel]["id"], k


# ───────────────────── ввод: клавиатура + мышь (WinAPI) ───────────────────

RU = "йцукенгшщзхъфывапролджэячсмитьбюё"
EN = "qwertyuiop[]asdfghjkl;'zxcvbnm,.`"
KEYMAP = dict(zip(RU, EN))
VKMAP = {0x25: "left", 0x26: "up", 0x27: "right", 0x28: "down",
         0x21: "pgup", 0x22: "pgdn", 0x0D: "enter", 0x1B: "esc", 0x20: "space"}
LAST_RAW = ""          # последний набранный символ как есть (для «Д/Y» в вопросах)
MOUSE = ("move", 0, 0, 0)   # последнее событие мыши: (вид, x, y, кнопка/направление)

try:
    from ctypes import wintypes

    class COORD(ctypes.Structure):
        _fields_ = [("X", ctypes.c_short), ("Y", ctypes.c_short)]

    class SMALL_RECT(ctypes.Structure):
        _fields_ = [("Left", ctypes.c_short), ("Top", ctypes.c_short),
                    ("Right", ctypes.c_short), ("Bottom", ctypes.c_short)]

    class CSBI(ctypes.Structure):
        _fields_ = [("dwSize", COORD), ("dwCursorPosition", COORD),
                    ("wAttributes", wintypes.WORD), ("srWindow", SMALL_RECT),
                    ("dwMaximumWindowSize", COORD)]

    class KEY_EVENT_RECORD(ctypes.Structure):
        _fields_ = [("bKeyDown", wintypes.BOOL), ("wRepeatCount", wintypes.WORD),
                    ("wVirtualKeyCode", wintypes.WORD), ("wVirtualScanCode", wintypes.WORD),
                    ("uChar", wintypes.WCHAR), ("dwControlKeyState", wintypes.DWORD)]

    class MOUSE_EVENT_RECORD(ctypes.Structure):
        _fields_ = [("dwMousePosition", COORD), ("dwButtonState", wintypes.DWORD),
                    ("dwControlKeyState", wintypes.DWORD), ("dwEventFlags", wintypes.DWORD)]

    class WINDOW_BUFFER_SIZE_RECORD(ctypes.Structure):
        _fields_ = [("dwSize", COORD)]

    class _EVENT(ctypes.Union):
        _fields_ = [("KeyEvent", KEY_EVENT_RECORD), ("MouseEvent", MOUSE_EVENT_RECORD),
                    ("WindowBufferSizeEvent", WINDOW_BUFFER_SIZE_RECORD)]

    class INPUT_RECORD(ctypes.Structure):
        _fields_ = [("EventType", wintypes.WORD), ("Event", _EVENT)]

    STRUCTS_OK = True
except Exception:
    STRUCTS_OK = False

k32 = None
try:
    k32 = ctypes.windll.kernel32
    k32.GetStdHandle.restype = wintypes.HANDLE
    k32.GetConsoleMode.argtypes = [wintypes.HANDLE, ctypes.POINTER(wintypes.DWORD)]
    k32.SetConsoleMode.argtypes = [wintypes.HANDLE, wintypes.DWORD]
    k32.GetNumberOfConsoleInputEvents.argtypes = [wintypes.HANDLE, ctypes.POINTER(wintypes.DWORD)]
    k32.ReadConsoleInputW.argtypes = [wintypes.HANDLE, ctypes.POINTER(INPUT_RECORD),
                                      wintypes.DWORD, ctypes.POINTER(wintypes.DWORD)]
    k32.FlushConsoleInputBuffer.argtypes = [wintypes.HANDLE]
    k32.GetConsoleScreenBufferInfo.argtypes = [wintypes.HANDLE, ctypes.POINTER(CSBI)]
except Exception:
    k32 = None


class ConsoleInput:
    """Читает события консоли: клавиши и мышь. Без WinAPI работает только клавиатура (msvcrt)."""

    def __init__(self):
        self.ok = False
        self.q = deque()
        self.prev_buttons = 0
        self.old_mode = None
        self.h_in = self.h_out = None

    def start(self):
        if k32 is None or not STRUCTS_OK:
            return
        try:
            self.h_in = k32.GetStdHandle(-10)
            self.h_out = k32.GetStdHandle(-11)
            mode = wintypes.DWORD()
            if not k32.GetConsoleMode(self.h_in, ctypes.byref(mode)):
                return
            self.old_mode = mode.value
            # + события мыши, − выделение мышью (QuickEdit), − VT-ввод
            new = (mode.value | 0x0010 | 0x0080) & ~0x0040 & ~0x0200
            if k32.SetConsoleMode(self.h_in, new):
                self.ok = True
        except Exception:
            self.ok = False

    def stop(self):
        if self.ok and self.old_mode is not None:
            try:
                k32.SetConsoleMode(self.h_in, self.old_mode)
            except Exception:
                pass

    def origin(self):
        try:
            info = CSBI()
            if k32.GetConsoleScreenBufferInfo(self.h_out, ctypes.byref(info)):
                return info.srWindow.Left, info.srWindow.Top
        except Exception:
            pass
        return 0, 0

    def pump(self):
        n = wintypes.DWORD()
        if not k32.GetNumberOfConsoleInputEvents(self.h_in, ctypes.byref(n)) or n.value == 0:
            return
        buf = (INPUT_RECORD * min(n.value, 64))()
        got = wintypes.DWORD()
        if not k32.ReadConsoleInputW(self.h_in, buf, len(buf), ctypes.byref(got)):
            return
        for i in range(got.value):
            rec = buf[i]
            if rec.EventType == 1:
                self._key(rec.Event.KeyEvent)
            elif rec.EventType == 2:
                self._mouse(rec.Event.MouseEvent)

    def _key(self, e):
        if not e.bKeyDown:
            return
        vk = e.wVirtualKeyCode
        if vk in VKMAP:
            self.q.append(("key", VKMAP[vk], ""))
            return
        ch = e.uChar
        if ch == "\x03":
            raise KeyboardInterrupt
        if ch and ch >= " ":
            self.q.append(("key", KEYMAP.get(ch.lower(), ch.lower()), ch))

    def _mouse(self, e):
        ox, oy = self.origin()
        x, y = e.dwMousePosition.X - ox, e.dwMousePosition.Y - oy
        flags, btn = e.dwEventFlags, e.dwButtonState
        if flags & 0x4:                                  # колёсико
            delta = ctypes.c_short((btn >> 16) & 0xFFFF).value
            self.q.append(("wheel", x, y, 1 if delta > 0 else -1))
        elif flags & 0x1:                                # движение
            self.prev_buttons = btn & 0x7
            ev = ("move", x, y, 0)
            if self.q and self.q[-1][0] == "move":
                self.q[-1] = ev                          # склеиваем поток движений
            else:
                self.q.append(ev)
        else:                                            # нажатие / отпускание
            pressed = btn & ~self.prev_buttons & 0x7
            self.prev_buttons = btn & 0x7
            for b in (1, 2, 4):
                if pressed & b:
                    self.q.append(("click", x, y, b))

    def _legacy(self):
        if not msvcrt.kbhit():
            return None
        ch = msvcrt.getwch()
        if ch in ("\x00", "\xe0"):
            code = msvcrt.getwch()
            name = {"H": "up", "P": "down", "K": "left", "M": "right",
                    "I": "pgup", "Q": "pgdn"}.get(code, "")
            return ("key", name, "")
        if ch == "\r":
            return ("key", "enter", "")
        if ch == " ":
            return ("key", "space", "")
        if ch == "\x1b":
            return ("key", "esc", "")
        if ch == "\x03":
            raise KeyboardInterrupt
        return ("key", KEYMAP.get(ch.lower(), ch.lower()), ch)

    def poll(self):
        if self.ok:
            if not self.q:
                self.pump()
            return self.q.popleft() if self.q else None
        return self._legacy()

    def flush(self):
        self.q.clear()
        if self.ok:
            try:
                k32.FlushConsoleInputBuffer(self.h_in)
            except Exception:
                pass
        else:
            while msvcrt.kbhit():
                msvcrt.getwch()


INP = ConsoleInput()


def read_key():
    """Имя клавиши, "mouse" (подробности в MOUSE) или None, если событий нет."""
    global LAST_RAW, MOUSE
    ev = INP.poll()
    if ev is None:
        return None
    if ev[0] == "key":
        LAST_RAW = ev[2]
        return ev[1]
    MOUSE = ev
    return "mouse"


def wait_key():
    while True:
        k = read_key()
        if k is not None:
            return k
        time.sleep(0.015)


def drain_keys():
    INP.flush()


# ───────────────────────────── поле без угадайки ─────────────────────────


def neighbor_table(w, h):
    return [[ny * w + nx
             for ny in range(max(0, y - 1), min(h, y + 2))
             for nx in range(max(0, x - 1), min(w, x + 2))
             if (nx, ny) != (x, y)]
            for y in range(h) for x in range(w)]


def solvable(w, h, mines, start, nb):
    """Можно ли пройти поле из клетки start одной логикой. mines — множество индексов."""
    total = w * h
    count = [sum(j in mines for j in nb[i]) for i in range(total)]
    opened, flagged = set(), set()

    def reveal(i):
        stack = [i]
        while stack:
            c = stack.pop()
            if c in opened:
                continue
            opened.add(c)
            if count[c] == 0:
                stack.extend(nb[c])

    reveal(start)
    goal = total - len(mines)
    while len(opened) < goal:
        safe, bad, cons = set(), set(), {}
        for i in opened:
            if count[i]:
                unknown = frozenset(j for j in nb[i] if j not in opened and j not in flagged)
                if unknown:
                    cons[unknown] = count[i] - sum(j in flagged for j in nb[i])
        for cells, need in cons.items():
            if need == 0:
                safe |= cells
            elif need == len(cells):
                bad |= cells
        if not safe and not bad:
            # правило подмножеств: если A внутри B, то в B−A ровно need(B)−need(A) мин
            by_cell = {}
            for cells in cons:
                for c in cells:
                    by_cell.setdefault(c, []).append(cells)
            for a, na in cons.items():
                for b in by_cell[next(iter(a))]:
                    if a < b:
                        rest, need = b - a, cons[b] - na
                        if need == 0:
                            safe |= rest
                        elif need == len(rest):
                            bad |= rest
        if not safe and not bad:
            # общий счётчик мин
            left = len(mines) - len(flagged)
            unknown = [i for i in range(total) if i not in opened and i not in flagged]
            if left == 0:
                safe |= set(unknown)
            elif left == len(unknown):
                bad |= set(unknown)
            else:
                return False
        flagged |= bad
        for i in safe:
            reveal(i)
    return True


# ───────────────────────────────── игра ──────────────────────────────────

COMBO_WINDOW = 3.0      # секунд между ходами, чтобы комбо не сгорело
RADAR_EVERY = 10        # каждые N комбо дают заряд радара


class Game:
    def __init__(self, key, name, w, h, mines, mode=None):
        self.key, self.name = key, name
        self.w, self.h, self.mines = w, h, mines
        self.mode = mode or ("classic" if key == "d" else CFG["mode"])
        self.mine = [[False] * w for _ in range(h)]
        self.opened = [[False] * w for _ in range(h)]
        self.flag = [[False] * w for _ in range(h)]
        self.cx, self.cy = w // 2, h // 2
        self.started = self.over = self.won = self.placed = False
        self.t0 = self.t_end = self.pause_t = 0.0
        self.paused = False
        self.penalty = 0
        self.hints_used = 0
        self.shown_mines = set()
        self.defused = set()        # мины, на которых потеряли жизнь
        self.boom = None
        self.fake = None            # для предпросмотра в настройках
        self.msg, self.msg_color, self.msg_until = "", "accent", 0.0
        self.prompt = ""
        self.finalized = False
        self.new_record = False
        self.lives = 3 if self.mode == "lives" else 1
        self.combo = self.max_combo = self.score = self.radar = 0
        self.last_move = 0.0
        self.used_flags = False
        self.max_cascade = 0
        self.time_limit = BLITZ_TIME.get(key, max(30, int(mines * 2.5)))
        self.time_up = False
        self.ring = None            # радиус взрывной волны (для анимации)
        self.ring_color, self.trail, self.flash = (255, 190, 60), None, False
        self.shake = 0
        self.new_ach = []

    # ----- логика -----
    def neighbors(self, x, y):
        for dy in (-1, 0, 1):
            for dx in (-1, 0, 1):
                if dx or dy:
                    nx, ny = x + dx, y + dy
                    if 0 <= nx < self.w and 0 <= ny < self.h:
                        yield nx, ny

    def count(self, x, y):
        if self.fake is not None:
            return self.fake.get((x, y), 0)
        return sum(self.mine[ny][nx] for nx, ny in self.neighbors(x, y))

    def place_mines(self, sx, sy, rng=random, noguess=None):
        """Расставляет мины. Возвращает False, если просили «без угадайки», но не вышло."""
        daily = self.key == "d"
        noguess = CFG["noguess"] if noguess is None else noguess
        mode = "zone" if (noguess or daily) else CFG["safe"]
        if mode == "zone":
            safe = {(sx, sy), *self.neighbors(sx, sy)}
        elif mode == "cell":
            safe = {(sx, sy)}
        else:
            safe = set()
        w = self.w
        cells = [y * w + x for y in range(self.h) for x in range(w) if (x, y) not in safe]
        n = min(self.mines, len(cells))
        ok = True
        chosen = rng.sample(cells, n)
        if noguess:
            nb = neighbor_table(w, self.h)
            # для задачи дня считаем попытки, а не секунды — поле одинаково на любом компьютере
            deadline = time.time() + 4.0
            tries = 0
            while not solvable(w, self.h, set(chosen), sy * w + sx, nb):
                tries += 1
                if tries >= 3000 or (not daily and time.time() > deadline):
                    ok = False
                    break
                chosen = rng.sample(cells, n)
        for i in chosen:
            self.mine[i // w][i % w] = True
        self.placed = True
        return ok

    def prepare_daily(self):
        """Поле дня: у всех одинаковое, центр уже открыт."""
        self.place_mines(self.cx, self.cy, random.Random("saper-" + today()), noguess=True)
        self.flood(self.cx, self.cy)

    def flood(self, x, y):
        opened = 0
        stack = [(x, y)]
        while stack:
            cx, cy = stack.pop()
            if self.opened[cy][cx] or self.flag[cy][cx]:
                continue
            self.opened[cy][cx] = True
            opened += 1
            if self.count(cx, cy) == 0:
                stack.extend(self.neighbors(cx, cy))
        return opened

    def begin(self, x, y):
        if not self.placed:
            if CFG["noguess"]:
                self.say("Генерирую поле без угадайки…", secs=10)
                self.render()
            if self.place_mines(x, y):
                self.msg_until = 0
            else:
                self.say("Слишком плотное поле: без угадайки не вышло, поле обычное", "wrong", 4)
        self.started = True
        self.t0 = time.time()

    def open_cell(self, x, y):
        """Ход игрока: открыть клетку (или «по цифре»)."""
        if self.over or self.paused or self.flag[y][x]:
            return
        if not self.started:
            self.begin(x, y)
        if self.opened[y][x]:
            if CFG["chord"]:
                self.do_chord(x, y)
            return
        if self.mine[y][x]:
            self.hit(x, y)
            return
        self.reward(self.flood(x, y))
        self.check_win()

    def do_chord(self, x, y):
        """Открыть всё вокруг цифры (СКМ / клавиша C / повторный клик)."""
        if self.over or self.paused or not self.opened[y][x]:
            return
        n = self.count(x, y)
        nb = list(self.neighbors(x, y))
        if n == 0 or sum(self.flag[ny][nx] for nx, ny in nb) != n:
            return
        got = 0
        for nx, ny in nb:
            if self.over:
                break
            if not self.flag[ny][nx] and not self.opened[ny][nx]:
                if self.mine[ny][nx]:
                    self.hit(nx, ny)
                else:
                    got += self.flood(nx, ny)
        if got and not self.over:
            self.reward(got)
            self.check_win()

    def reward(self, cells):
        """Комбо, очки, звук и бонусы за удачный ход."""
        if not cells:
            return
        now = time.time()
        self.combo = self.combo + 1 if now - self.last_move <= COMBO_WINDOW else 1
        self.last_move = now
        self.max_combo = max(self.max_combo, self.combo)
        self.max_cascade = max(self.max_cascade, cells)
        emit("cells", cells)
        emit("combo", self.combo)
        mult = min(5, 1 + self.combo // 5)
        self.score += cells * 10 * mult
        if self.mode == "blitz":
            self.t0 += min(5, 1 + cells // 10)
        if CFG["radar"] and self.key != "d" and self.combo % RADAR_EVERY == 0 and self.radar < 3:
            self.radar += 1
            self.say(f"Комбо x{self.combo}! +1 радар (клавиша V)", secs=3)
            SND.play("charge", 2)
        elif cells >= 30:
            self.say(f"ЛАВИНА! {cells} клеток разом", secs=2)
            SND.play("big", 2)
        elif cells >= 6:
            SND.play("cascade")
        else:
            SND.play(f"open{min(10, self.combo - 1)}")

    def hit(self, x, y):
        """Наступили на мину."""
        self.combo = 0
        if self.lives > 1:
            self.lives -= 1
            self.flag[y][x] = True
            self.defused.add((x, y))
            self.say(f"БАХ! Осталось жизней: {self.lives}", "wrong", 3)
            SND.play("hurt", 3)
            return
        self.lives = 0
        self.lose(x, y)

    def use_radar(self, x, y):
        if self.over or self.paused:
            return
        if not self.started or self.radar <= 0:
            self.say(f"Радар пуст: набирайте комбо x{RADAR_EVERY}", "wrong")
            SND.play("deny")
            return
        self.radar -= 1
        emit("radar")
        SND.play("radar", 2)
        area = [(x, y), *self.neighbors(x, y)]
        for nx, ny in area:
            if self.mine[ny][nx]:
                self.flag[ny][nx] = True
        got = 0
        for nx, ny in area:
            if not self.mine[ny][nx]:
                self.flag[ny][nx] = False
                got += self.flood(nx, ny)
        self.score += got * 5
        self.say("Радар: область 3×3 разведана")
        self.check_win()

    def toggle_flag(self, x, y):
        if self.over or self.paused or self.opened[y][x] or (x, y) in self.defused:
            return
        self.flag[y][x] = not self.flag[y][x]
        self.used_flags = True
        SND.play("flag" if self.flag[y][x] else "unflag")

    def flags_left(self):
        return self.mines - sum(sum(r) for r in self.flag)

    def check_win(self):
        for y in range(self.h):
            for x in range(self.w):
                if not self.mine[y][x] and not self.opened[y][x]:
                    return
        self.over = self.won = True
        self.t_end = time.time()
        for y in range(self.h):
            for x in range(self.w):
                if self.mine[y][x]:
                    self.flag[y][x] = True

    def lose(self, x, y):
        self.over = True
        self.boom = (x, y)
        self.t_end = time.time()

    def toggle_pause(self):
        if not self.started or self.over:
            return
        now = time.time()
        if self.paused:
            self.t0 += now - self.pause_t
            self.last_move += now - self.pause_t
            self.paused = False
        else:
            self.pause_t = now
            self.paused = True
        SND.play("pause")

    def hint(self):
        if self.over or self.paused:
            return
        limit = 0 if self.key == "d" else CFG["hints"]
        problem = None
        if not self.started:
            problem = "Сначала сделайте первый ход"
        elif limit == 0:
            problem = "Подсказки здесь выключены"
        price = 0
        if not problem and limit != -1 and self.hints_used >= limit:
            n = self.hints_used - limit + 1
            price = 100 if n == 1 else 200 * (n - 1)
            if DATA["bj"]["bank"] < price:
                problem = f"Нужно {price} фишек на подсказку"
        if problem:
            self.say(problem, "wrong")
            SND.play("deny")
            return
        cand = [(x, y) for y in range(self.h) for x in range(self.w)
                if not self.mine[y][x] and not self.opened[y][x] and not self.flag[y][x]]
        near = [(x, y) for x, y in cand if any(self.opened[ny][nx] for nx, ny in self.neighbors(x, y))]
        pool = near or cand
        if not pool:
            return
        x, y = random.choice(pool)
        self.hints_used += 1
        if price:
            DATA["bj"]["bank"] -= price
            save_data()
            self.say(f"Подсказка куплена: −{price} фишек", "wrong")
        self.penalty += 10
        self.combo = 0
        self.cx, self.cy = x, y
        self.flood(x, y)
        SND.play("hint", 2)
        self.say("Подсказка: безопасная клетка открыта (+10 c)")
        self.check_win()

    def say(self, text, color="accent", secs=2.5):
        self.msg, self.msg_color, self.msg_until = text, color, time.time() + secs

    def raw_elapsed(self):
        if not self.started:
            return 0.0
        if self.over:
            end = self.t_end
        elif self.paused:
            end = self.pause_t
        else:
            end = time.time()
        return end - self.t0 + self.penalty

    def elapsed(self):
        return max(0, min(999, int(self.raw_elapsed())))

    def time_left(self):
        return max(0, math.ceil(self.time_limit - self.raw_elapsed()))

    # ----- отрисовка -----
    def cell_ansi(self, x, y, W, T, SS, mid=True):
        idx = (x + y) % 2 if CFG["checker"] else 0
        if self.paused:
            return bgs(T["closed"][idx]) + " " * W + RESET
        opened = self.opened[y][x]
        base = T["open"][idx] if opened else T["closed"][idx]
        sym, color, bold, dw = "", T["text"], False, 1
        hidden_by_fog = (self.mode == "fog" and not self.over and self.fake is None
                         and max(abs(x - self.cx), abs(y - self.cy)) > 2)
        if opened:
            n = self.count(x, y)
            if hidden_by_fog:
                sym, color = "?", mix(base, T["dim"], 0.6)
            elif n:
                sym, color, bold = NUMSETS[CFG["numbers"]][n - 1], T["nums"][n - 1], True
            elif CFG["empty_dot"]:
                sym, color = "·", mix(base, T["dim"], 0.7)
        elif (x, y) in self.defused:
            sym, color, dw, base = SS["mine"], (255, 255, 255), SS["dw"], T["boom"]
        elif self.flag[y][x]:
            if self.over and not self.mine[y][x]:
                sym, color, dw = SS["wrong"], T["wrong"], SS["dw"]
            else:
                sym, color, dw = SS["flag"], pick_color("flag_color", T["flag"]), SS["dw"]
        elif self.mine[y][x] and (x, y) in self.shown_mines:
            sym, color, dw = SS["mine"], T["mine"], SS["dw"]
            base = T["open"][idx]
            if self.boom == (x, y):
                base, color = T["boom"], (255, 255, 255)
        elif TEXTURES[CFG["texture"]]:
            sym, color = TEXTURES[CFG["texture"]], mix(base, T["hl"], 0.28)

        if self.ring is not None and self.boom:
            d = math.hypot(x - self.boom[0], y - self.boom[1])
            glow = 1 - abs(d - self.ring) / 2.0
            if self.trail and d < self.ring:
                base = mix(base, self.trail, 0.4 + 0.3 * random.random())
            if glow > 0:
                base = mix(base, self.ring_color, glow * 0.85)
        if self.flash:
            base = (255, 255, 240)

        is_cur = (x, y) == (self.cx, self.cy) and not self.over
        style = CFG["cursor_style"]
        if is_cur and style != "fill" and (W < 3 or W - 2 < dw):
            style = "fill"
        if CFG["crosshair"] and not self.over and not is_cur and (x == self.cx or y == self.cy):
            base = mix(base, T["hl"], 0.10)
        cursor = pick_color("cursor_color", T["cursor"]) if is_cur else None
        if is_cur and style == "fill":
            base = cursor
            color = T["cursor_fg"] if CFG["cursor_color"] == "theme" else \
                ((255, 255, 255) if sum(cursor) < 300 else (20, 20, 20))

        if not mid:             # верхние/нижние строки высокой клетки — просто заливка
            return bgs(base) + " " * W + RESET
        pair = {"brackets": "[]", "angle": "><", "curly": "{}", "bar": "▌▐"}.get(style) if is_cur else None
        inner_w = W - 2 if pair else W
        left = (inner_w - dw) // 2
        inner = (" " * left + sym + " " * (inner_w - dw - left)) if sym else " " * inner_w
        s = bgs(base)
        if pair:
            s += fgs(cursor) + BOLD + pair[0] + NOBOLD
        s += fgs(color) + (BOLD if bold else "") + inner + NOBOLD
        if pair:
            s += fgs(cursor) + BOLD + pair[1] + NOBOLD
        return s + RESET

    def board_lines(self, W, H=1):
        T, SS = theme(), SYMS[CFG["symbols"]]
        border = fgs(T["border"])
        lines = []
        f = FRAMES[CFG["frame"]]
        if f:
            lines.append(border + f[0] + f[1] * (self.w * W) + f[2] + RESET)
        for y in range(self.h):
            for r in range(H):
                row = "".join(self.cell_ansi(x, y, W, T, SS, r == H // 2) for x in range(self.w))
                if f:
                    row = border + f[3] + RESET + row + border + f[4] + RESET
                lines.append(row)
        if f:
            lines.append(border + f[5] + f[1] * (self.w * W) + f[6] + RESET)
        return lines

    def frame_text(self):
        """Собирает весь игровой экран и запоминает, где что кликается."""
        T = theme()
        cols, rows = term()
        frame = bool(FRAMES[CFG["frame"]])
        fw = 2 if frame else 0
        W, H = pick_zoom(self.w, self.h, fw, cols, rows)
        bw = self.w * W + fw
        block = max(bw, 72)
        margin = max(0, (cols - block) // 2)
        lm = " " * margin
        n_lines = 3 + self.h * H + fw + 1 + 3
        vp = max(0, (rows - n_lines) // 2)

        def ctr(s):
            return lm + " " * max(0, (block - vlen(s)) // 2) + s

        L = []
        title = (tc(T["accent"], "САПЁР", True) + tc(T["dim"], "  ·  ") + tc(T["text"], self.name)
                 + tc(T["dim"], f"  {self.w}×{self.h}"))
        if self.mode != "classic":
            title += tc(T["dim"], "  ·  ") + tc(T["nums"][4], dict(MODES)[self.mode], True)
        L.append(ctr(title))

        if not CFG["show_timer"] and self.mode != "blitz":
            timer = tc(T["dim"], "Время ") + tc(T["text"], "---", True)
        elif self.mode == "blitz":
            left = self.time_left()
            col = T["wrong"] if left <= 10 else T["text"]
            timer = tc(T["dim"], "Осталось ") + tc(col, f"{left:03d}", True)
        else:
            timer = tc(T["dim"], "Время ") + tc(T["text"], f"{self.elapsed():03d}", True)
        stat = (tc(T["dim"], "Мины ") + tc(pick_color("flag_color", T["flag"]), f"{self.flags_left():>3}", True)
                + "   " + timer + tc(T["dim"], "   Очки ") + tc(T["text"], str(self.score), True))
        if CFG["hints"] != 0 and self.key != "d":
            left = "∞" if CFG["hints"] == -1 else str(max(0, CFG["hints"] - self.hints_used))
            stat += tc(T["dim"], "   Подск. ") + tc(T["text"], left, True)
        if CFG["radar"] and self.key != "d":
            stat += tc(T["dim"], "   Радар ") + tc(T["nums"][1], str(self.radar), True)
        if self.mode == "lives":
            stat += "   " + tc(T["wrong"], "♥" * self.lives, True) + tc(T["dim"], "♡" * (3 - self.lives))
        L.append(ctr(stat))

        prompt_pos = None
        now = time.time()
        if bw > cols:
            status = tc(T["wrong"], "Окно слишком узкое — растяните его", True)
        elif rows < n_lines:
            status = tc(T["wrong"], "Окно слишком низкое — растяните его", True)
        elif self.prompt:
            yes, no = " Да (Д) ", " Нет (Н) "
            plen = vlen(self.prompt)
            vis = plen + 3 + len(yes) + 2 + len(no)
            start = margin + max(0, (block - vis) // 2)
            x_yes = start + plen + 3
            x_no = x_yes + len(yes) + 2
            prompt_pos = (vp + 2, x_yes, x_yes + len(yes), x_no, x_no + len(no))
            chip = bgs(mix(T["closed"][0], T["accent"], 0.35))
            status = (tc(T["accent"], self.prompt, True) + "   "
                      + chip + tc(T["text"], yes, True) + RESET + "  "
                      + chip + tc(T["text"], no, True) + RESET)
        elif self.paused:
            status = tc(T["accent"], "ПАУЗА — нажмите P или кликните по полю", True)
        elif now < self.msg_until:
            status = tc(T[self.msg_color], self.msg, True)
        elif self.combo >= 2 and now - self.last_move <= COMBO_WINDOW and not self.over:
            left = 1 - (now - self.last_move) / COMBO_WINDOW
            bar = "■" * max(1, round(left * 10))
            col = T["nums"][min(7, self.combo // 5)]
            status = (tc(col, f"КОМБО x{self.combo}  ", True) + tc(col, bar) + tc(T["dim"], "·" * (10 - len(bar)))
                      + tc(T["dim"], f"  очки ×{min(5, 1 + self.combo // 5)}"))
        else:
            status = ""
        L.append(ctr(status))

        bpad = lm + " " * ((block - bw) // 2)
        shake = " " * max(0, self.shake)
        for line in self.board_lines(W, H):
            L.append(shake + bpad[max(0, -self.shake):] + line)
        L.append("")

        if self.over and self.won:
            a = tc(T["nums"][1], "ПОБЕДА!", True) + tc(T["text"], f"  Время: {self.elapsed()} c  ·  очки {self.score}")
            if self.new_record:
                a += tc(T["nums"][4], "  ★ новый рекорд!", True)
            b = tc(T["dim"], "R — заново  ·  M — уровни  ·  Q — главное меню")
        elif self.over:
            if self.time_up:
                a = tc(T["wrong"], "ВРЕМЯ ВЫШЛО!", True)
            else:
                a = tc(T["wrong"], "БУМ!", True) + tc(T["text"], "  Вы подорвались.")
            a += tc(T["text"], f"  Очки {self.score} · лучшее комбо x{self.max_combo}")
            b = tc(T["dim"], "R — заново  ·  M — уровни  ·  Q — главное меню")
        else:
            a = tc(T["dim"], "Мышь: ЛКМ — открыть  ·  ПКМ — флаг  ·  СКМ — вокруг цифры")
            b = tc(T["dim"], "←↑↓→/WASD ход · Пробел открыть · F флаг · C цифра · V радар")
        L.append(ctr(a))
        L.append(ctr(b))

        # ряд кнопок (нажимаются мышью и клавишами)
        btns = [("r", "Заново"), ("m", "Уровни"),
                ("p", "Продолжить" if self.paused else "Пауза"),
                ("h", "Подсказка"), ("o", "Настройки")]
        row, regs = button_bar(btns, len(L), cols)
        L.append(row)

        LAYOUT["board"] = (margin + (block - bw) // 2 + (1 if frame else 0),
                           vp + 3 + (1 if frame else 0), W, H)
        LAYOUT["buttons"] = [(x1, x2, vp + i, key) for x1, x2, i, key in regs]
        LAYOUT["hit"] = LAYOUT["buttons"]
        LAYOUT["prompt"] = prompt_pos
        return screen(L)[1]

    def render(self):
        put(self.frame_text())


# ─────────────────────────────── эффекты ─────────────────────────────────

WIN_FX = ["fireworks", "confetti", "matrix", "snow", "hearts", "bubbles", "rockets", "spiral", "coins",
          "sparkle", "rain"]
BOOM_FX = ["full", "simple", "nuke", "fire", "glitch", "ice", "shatter", "lightning", "toxic", "void"]


def skipped():
    """Нажали клавишу или кликнули во время анимации — пропускаем её."""
    k = read_key()
    return k is not None and not (k == "mouse" and MOUSE[0] != "click")


def celebrate(frame_text, duration=2.4):
    """Эффект победы поверх любого экрана; frame_text() рисует то, что под ним."""
    kind = CFG["win_fx"]
    if kind == "off":
        return
    if kind == "random":
        kind = random.choice(WIN_FX)
    cols, rows = term()
    parts = []      # [x, y, vx, vy, жизнь, символ, цвет, гравитация]
    start = time.time()
    frame = 0
    rnd, uni = random.random, random.uniform

    def add(x, y, vx, vy, life, ch, color, g=0.0):
        parts.append([x, y, vx, vy, life, ch, color, g])

    def burst(ox, oy, color, chars="*•+✶·", n=28):
        for i in range(n):
            a, s = i / n * 2 * math.pi, uni(0.5, 1.4)
            add(ox, oy, math.cos(a) * s * 1.8, math.sin(a) * s * 0.8, random.randint(7, 13),
                random.choice(chars), color, 0.06)

    while time.time() - start < duration:
        spawn = time.time() - start < duration * 0.7
        if spawn:
            if kind == "fireworks" and frame % 7 == 0:
                burst(random.randint(8, max(9, cols - 9)), random.randint(3, max(4, rows // 2)), hsv(rnd()))
            elif kind == "confetti":
                for _ in range(8):
                    add(random.randrange(cols), 0, uni(-0.6, 0.6), uni(0.5, 1.4), 40,
                        random.choice("▪▫♦●▲~"), hsv(rnd()))
            elif kind == "matrix":
                for _ in range(5):
                    x = random.randrange(cols)
                    for j in range(5):
                        add(x, -j, 0, 1.0, 45, random.choice("01<>[]#$%&"), (0, 255 - j * 40, 90))
            elif kind == "snow":
                for _ in range(6):
                    add(random.randrange(cols), 0, uni(-0.4, 0.4), uni(0.3, 0.9), 60,
                        random.choice("*·•+"), random.choice([(255, 255, 255), (170, 215, 255)]))
            elif kind == "hearts":
                for _ in range(3):
                    add(random.randrange(cols), rows - 2, uni(-0.3, 0.3), -uni(0.5, 1.2), 30, "♥",
                        random.choice([(255, 60, 100), (255, 130, 180), (230, 30, 60)]))
            elif kind == "bubbles":
                for _ in range(4):
                    add(random.randrange(cols), rows - 2, uni(-0.5, 0.5), -uni(0.4, 1.0), 30,
                        random.choice("∘○°O"), (140, 210, 255))
            elif kind == "rockets" and frame % 4 == 0:
                add(random.randint(4, max(5, cols - 5)), rows - 2, uni(-0.3, 0.3), -uni(1.2, 1.8),
                    random.randint(10, 16), "▲", hsv(rnd()))
            elif kind == "spiral":
                for i in range(4):
                    a = frame * 0.35 + i * math.pi / 2
                    add(cols / 2, rows / 2, math.cos(a) * 2.0, math.sin(a) * 0.8, 24, "✶", hsv((frame / 30 + i / 4) % 1))
            elif kind == "coins":
                for _ in range(4):
                    add(random.randrange(cols), 0, 0, uni(0.4, 1.0), 40, random.choice("$¢●◎"),
                        random.choice([(255, 215, 0), (255, 180, 30)]), 0.08)
            elif kind == "money":
                for _ in range(3):
                    add(random.randrange(cols), 0, uni(-0.3, 0.3), uni(0.4, 1.0), 40, random.choice(["[$]", "$", "[€]", "¤"]),
                        random.choice([(80, 230, 110), (160, 255, 170), (255, 215, 0)]), 0.03)
            elif kind == "sparkle":
                for _ in range(14):
                    add(random.randrange(cols), random.randrange(rows - 1), 0, 0, random.randint(3, 8),
                        random.choice("✦✧+*·"), random.choice([(255, 255, 255), (255, 240, 150), hsv(rnd())]))
            elif kind == "rain":
                for x in range(frame % 3, cols, 3):
                    if rnd() < 0.25:
                        add(x, 0, 0, uni(1.0, 1.8), 25, "│", hsv((x / cols + frame / 40) % 1))
        out = [frame_text()]
        alive, booms = [], []
        for p in parts:
            p[0] += p[2]
            p[1] += p[3]
            p[3] += p[7]
            p[4] -= 1
            x, y = int(p[0]), int(p[1])
            if p[5] == "▲" and p[4] <= 0:
                booms.append((x, max(2, y), p[6]))
            if p[4] > 0 and y < rows - 1:
                alive.append(p)
                if 0 <= x < cols - len(p[5]) and y >= 0:
                    out.append(f"\033[{y + 1};{x + 1}H" + tc(p[6], p[5], True))
        parts = alive
        for ox, oy, color in booms:
            burst(ox, oy, color, n=18)
        put("".join(out))
        frame += 1
        if skipped():
            break
        time.sleep(0.04)
    clear()


# цвет взрывной волны, символы осколков, остаётся ли след за волной
BOOM_LOOK = {
    "full": ((255, 190, 60), "", None),
    "nuke": ((255, 250, 200), "░▒▓", (120, 70, 30)),
    "fire": ((255, 130, 20), "▲^*", (190, 50, 10)),
    "glitch": ((0, 255, 220), "#%&@$?", None),
    "ice": ((200, 245, 255), "*+·", (90, 160, 220)),
    "shatter": ((255, 255, 255), "◢◣◤◥▪", None),
    "lightning": ((255, 245, 120), "╲╱│", None),
    "toxic": ((130, 255, 40), "°○∘", (40, 120, 20)),
    "void": ((170, 60, 255), "·∙•", (20, 0, 40)),
}


def explode(game, mines):
    kind = CFG["boom_fx"]
    if kind == "random":
        kind = random.choice(BOOM_FX)
    if kind in ("off", "simple") or not game.boom:
        if kind == "simple":
            for i, m in enumerate(mines):
                game.shown_mines.add(m)
                if i % max(1, len(mines) // 20) == 0:
                    game.render()
                    time.sleep(0.03)
        game.shown_mines.update(mines)
        return
    color, debris, trail = BOOM_LOOK[kind]
    bx, by = game.boom
    mines.sort(key=lambda p: math.hypot(p[0] - bx, p[1] - by))
    reach = math.hypot(game.w, game.h) + 2
    steps = 26
    parts = []
    for i in range(1, steps + 1):
        radius = reach * i / steps
        if kind == "void" and i <= 8:
            radius = reach * (8 - i) / 16          # сначала всё втягивается
        while mines and math.hypot(mines[0][0] - bx, mines[0][1] - by) <= radius:
            game.shown_mines.add(mines.pop(0))
        game.ring, game.ring_color, game.trail = radius, color, trail
        game.shake = (3, -3, 2, -2, 1, -1)[i - 1] if i <= 6 else 0
        if kind == "glitch" and i % 3 == 0:
            game.shake = random.randint(-3, 3)
        game.flash = kind == "nuke" and i in (1, 3)
        cols, rows = term()
        out = [game.frame_text()]
        left, top, W, H = LAYOUT.get("board", (0, 0, 3, 1))
        ox, oy = left + bx * W + W // 2, top + by * H + H // 2
        if debris and i <= 12:
            for _ in range(10 if kind != "shatter" else 22):
                a, s = random.random() * 2 * math.pi, random.uniform(0.6, 2.2)
                parts.append([ox, oy, math.cos(a) * s * 2, math.sin(a) * s, random.randint(5, 14),
                              random.choice(debris)])
        for p in parts:
            p[0] += p[2]
            p[1] += p[3]
            p[4] -= 1
            if kind in ("shatter", "toxic"):
                p[3] += 0.12 if kind == "shatter" else -0.1
            if p[4] > 0 and 0 <= p[0] < cols - 1 and 0 <= p[1] < rows - 1:
                out.append(f"\033[{int(p[1]) + 1};{int(p[0]) + 1}H" + tc(color, p[5], True))
        if kind == "lightning" and i % 4 < 2 and i < 18:
            for _ in range(3):
                x = ox + random.randint(-14, 14)
                for y in range(0, oy + 1):
                    step = random.choice((-1, 0, 1)) + (1 if x < ox else -1 if x > ox else 0)
                    x += step
                    if 0 <= x < cols - 1:
                        out.append(f"\033[{y + 1};{x + 1}H" + tc(color, "╲" if step > 0 else "╱" if step < 0 else "│", True))
        if kind == "nuke" and i > 6:
            cloud = ["   ▄▄▓▓▓▓▓▄▄   ", " ▄▓▓▒▒▒▒▒▒▒▓▓▄ ", " ▀▓▓▓▒▒▒▒▒▓▓▓▀ ", "    ▀▀▓▒▓▀▀    ",
                     "      ▐▒▌      ", "    ▄▄▓▒▓▄▄    "]
            lift = max(0, oy - min(6, (i - 6)))
            for n, row in enumerate(cloud):
                x = max(0, min(cols - len(row) - 1, ox - len(row) // 2))
                if 0 <= lift + n < rows - 1:
                    out.append(f"\033[{lift + n + 1};{x + 1}H" + tc((255, 200 - n * 25, 60), row, True))
        put("".join(out))
        if skipped():
            break
        time.sleep(0.04)
    game.shown_mines.update(mines)
    game.ring, game.shake, game.flash, game.trail = None, 0, False, None
    clear()


# ─────────────────────────────── настройки ───────────────────────────────


def mines_preview():
    g = Game("p", "", 9, 3, 0, mode="classic")
    g.fake = {(x, 0): x for x in range(1, 9)}
    for x in range(9):
        g.opened[0][x] = True
    g.flag[1][2] = True
    g.mine[1][5] = True
    g.shown_mines.add((5, 1))
    g.opened[1][7] = g.opened[1][8] = True
    g.cx, g.cy = 4, 1
    return g.board_lines(3, 1)


def value_view(spec):
    """Красиво оформленное значение настройки (без стрелок)."""
    T = theme()
    k = spec["key"]
    if "opts" not in spec:
        extra = f"  (макс {CFG['cw'] * CFG['ch'] - 9})" if k == "cm" else ""
        return tc(T["text"], f"{CFG[k]}{extra}", True)
    if spec["opts"] is ONOFF:
        return tc(T["nums"][1], "● вкл", True) if CFG[k] else tc(T["dim"], "○ выкл")
    if k == "volume":
        n = CFG[k] // 20
        return tc(T["nums"][1], "■" * n) + tc(T["border"], "□" * (5 - n)) + tc(T["text"], f" {CFG[k]}%")
    label = next((l for v, l in spec["opts"] if v == CFG[k] and type(v) == type(CFG[k])), str(CFG[k]))
    color = T["text"]
    if spec["opts"] is COLOR_OPTS and CFG[k] != "theme":
        color = pick_color(k, T["text"])
    return tc(color, label, True)


def settings_items(tabs, tab):
    """Строки текущей вкладки: настройки + кнопки."""
    items = [("opt", s) for s in tabs[tab][1]]
    if tabs[tab][0] in ("Вид", "Меню"):
        items.append(("btn", "random", "✧ Случайный стиль"))
    if tabs[tab][0] == "Звук":
        items.append(("btn", "demo", "♪ Прослушать (ещё раз — следующий звук)"))
    items.append(("btn", "reset", "↺ Сбросить эту вкладку"))
    items.append(("btn", "back", "← Назад"))
    return items


def draw_settings(title, tabs, preview, tab, sel):
    """sel = -1 — выбрана строка вкладок."""
    T = theme()
    cols, rows = term()
    width = CFG["ui_width"]
    where = CFG["ui_preview"]
    pre = preview() if preview and where != "off" else []
    pre_w = max([vlen(l) for l in pre] or [0])
    side = bool(pre) and cols >= width + pre_w + 8
    total = width + 2 + (pre_w + 6 if side else 0)
    start = max(0, (cols - total) // 2)
    pad = start + (pre_w + 6 if side and where == "left" else 0)
    sp = " " * pad

    lines = [sp + " " + tc(T["accent"], f"{CFG['ui_icon']} {title}", True), ""]
    tabrow, regions, x = " ", [], pad + 1
    style = CFG["ui_tabs"]
    for i, (name, _) in enumerate(tabs):
        on = i == tab
        label = f"[{i + 1} {name}]" if style == "brackets" else f" {i + 1} {name} "
        if style == "pills":
            back = mix(T["open"][0], T["accent"], 0.55) if on else mix(T["open"][0], T["text"], 0.08)
            tabrow += bgs(back) + tc((255, 255, 255) if on else T["dim"], label, on) + RESET + " "
        elif style == "line":
            tabrow += ("\033[4m" if on else "") + tc(T["accent"] if on else T["dim"], label, on) + "\033[24m "
        else:
            tabrow += tc(T["accent"] if on else T["dim"], label, on) + " "
        regions.append((x, x + len(label), len(lines), ("tab", i)))
        x += len(label) + 1
    lines.append(sp + (tc(T["accent"], "▶", True) if sel == -1 else " ") + tabrow[1:])

    items = settings_items(tabs, tab)
    spaced = CFG["ui_space"] and 2 * len(items) <= rows - 9
    room = max(5, rows - 9)
    first = min(max(0, sel - room // 2), max(0, len(items) - room))
    body = []
    for i in range(first, min(len(items), first + room)):
        item = items[i]
        on = i == sel
        if item[0] == "opt":
            name = item[1]["label"]
            value = value_view(item[1])
            arrows = (tc(T["accent"], "◄ ", True), tc(T["accent"], " ►", True)) if on else ("  ", "  ")
            left = highlight(" ▶ " + name, 29) if on else "   " + tc(mix(T["text"], T["dim"], 0.3), pad_to(name, 26))
            row = left + arrows[0] + center(value, width - 35) + arrows[1]
        else:
            row = highlight(" ▶ " + item[2], width - 2) if on else "   " + tc(T["accent"], item[2])
        regions.append((pad + 1, pad + width + 1, len(lines) + 1 + len(body), ("item", i)))
        body.append(row)
        if spaced:
            body.append("")
    name = tabs[tab][0]
    if first > 0:
        name += " ▲"
    if first + room < len(items):
        name += " ▼"
    box_top = len(lines)
    lines += [sp + l for l in panel(body, width, name)]

    if CFG["ui_desc"]:
        desc = ""
        if 0 <= sel < len(items) and items[sel][0] == "opt":
            spec = items[sel][1]
            desc = MODE_HELP[CFG["mode"]] if spec["key"] == "mode" else DESCRIPTIONS.get(spec["key"], "")
            locked = sum(not unlocked(spec["key"], o[0]) for o in spec.get("opts", []))
            if locked:
                desc = f"Ещё {locked} ★ можно открыть в магазине или квестах."
        lines.append(sp + " " + tc(T["nums"][4], desc))
    lines.append(sp + " " + tc(T["dim"], f"↑↓ выбор · ←→/клик изменить · 1–{len(tabs)} вкладки · Esc назад"))

    if side:
        box = panel([center(l, pre_w + 2) for l in pre], pre_w + 2, "Предпросмотр")
        at = start if where == "left" else pad + width + 4
        for i, row in enumerate(box):
            j = box_top + i
            while j >= len(lines):
                lines.append("")
            if where == "left":
                lines[j] = " " * at + pad_to(row, pre_w + 6) + lines[j][pad:]
            else:
                lines[j] = pad_to(lines[j], at) + row
    LAYOUT["val"] = pad + 1 + 29
    put(present(lines, regions) + backdrop(start, start + total, cols, rows))


def change(spec, d):
    if "opts" in spec:
        vals = [o[0] for o in spec["opts"] if unlocked(spec["key"], o[0])]
        i = vals.index(CFG[spec["key"]]) if CFG[spec["key"]] in vals else 0
        CFG[spec["key"]] = vals[(i + (1 if d > 0 else -1)) % len(vals)]
        if spec["key"] == "theme" and CFG["theme"] == -1:
            RANDOM_THEME[0] = rand_theme()
    else:
        CFG[spec["key"]] += d
        clamp_custom()


def settings_screen(title="НАСТРОЙКИ САПЁРА", tabs=None, preview=mines_preview):
    tabs = list(tabs or TABS) + [UI_TAB]
    tab, sel, demo = 0, 0, 0
    demos = ["open3", "cascade", "flag", "radar", "boom", "win", "card", "chip", "capture", "king", "ach"]
    clear()
    last = (term(), 0)
    dirty = True
    while True:
        if dirty:
            draw_settings(title, tabs, preview, tab, sel)
            dirty = False
        k = read_key()
        if k is None:
            time.sleep(0.015)
            sig = (term(), int(time.time() * 5))
            if sig != last:
                if sig[0] != last[0]:
                    clear()
                last = sig
                dirty = True
            continue
        items = settings_items(tabs, tab)
        if k == "mouse":
            kind, x, y, b = MOUSE
            hit = hit_test(x, y)
            if kind == "wheel":
                k = "up" if b > 0 else "down"
            elif kind == "move":
                if hit and hit[0] == "item" and hit[1] != sel:
                    sel, dirty = hit[1], True
                continue
            elif kind == "click" and hit:
                if hit[0] == "tab":
                    tab, sel, dirty = hit[1], 0, True
                    SND.menu()
                    clear()
                    continue
                sel, dirty = hit[1], True
                if items[sel][0] == "btn":
                    k = "enter" if b == 1 else None
                elif b == 2:
                    k = "left"
                elif b == 1:
                    k = "left" if x < LAYOUT["val"] + 6 else "right"
                else:
                    k = None
                if k is None:
                    continue
            else:
                continue
        dirty = True
        k = {"w": "up", "s": "down", "a": "left", "d": "right"}.get(k, k)
        if k in ("up", "down"):
            sel = (sel + 1 + (1 if k == "down" else -1)) % (len(items) + 1) - 1
            SND.menu()
        elif k.isdigit() and 1 <= int(k) <= len(tabs):
            tab, sel = int(k) - 1, 0
            SND.menu()
            clear()
        elif k == "esc":
            break
        elif k in ("left", "right", "enter", "space", "pgup", "pgdn"):
            if sel == -1:
                tab = (tab + (-1 if k == "left" else 1)) % len(tabs)
                SND.menu()
                clear()
                continue
            item = items[sel]
            if item[0] == "opt":
                spec = item[1]
                change(spec, {"left": -1, "right": 1, "enter": 1, "space": 1, "pgup": 5, "pgdn": -5}[k])
                key = spec["key"]
                if key in ("pack", "volume", "sfx"):
                    SND.play("cascade", 2)
                elif key == "melody":
                    SND.play("win", 2)
                elif key == "boom_snd":
                    SND.play("boom", 2)
                elif key in ("bj_snd", "bj_jingle", "ck_snd", "g2_snd"):
                    SND.play({"bj_snd": "card", "bj_jingle": "bjwin", "ck_snd": "capture", "g2_snd": "merge5"}[key], 2)
                elif key == "snd_move":
                    SND.play("move")
                else:
                    SND.menu()
                if key.startswith("ui_") or key in ("bg_fx", "zoom", "ck_size", "g2_size"):
                    clear()
            elif k in ("enter", "space"):
                action = item[1]
                if action == "back":
                    break
                if action == "reset":
                    for spec in tabs[tab][1]:
                        CFG[spec["key"]] = DEFAULT_CFG[spec["key"]]
                    SND.menu("select")
                    clear()
                elif action == "random":
                    for spec in tabs[tab][1]:
                        if spec["key"] in STYLE_KEYS:
                            CFG[spec["key"]] = random.choice([o[0] for o in spec["opts"] if unlocked(spec["key"], o[0])])
                    if CFG["theme"] == -1:
                        RANDOM_THEME[0] = rand_theme()
                    SND.menu("select")
                    clear()
                elif action == "demo":
                    SND.play(demos[demo % len(demos)], 2)
                    demo += 1
    SND.menu("select")
    save_data()
    clear()


def wait_close():
    while True:
        k = wait_key()
        if k == "mouse" and MOUSE[0] in ("move", "wheel"):
            continue
        return


def info_screen(title, body):
    """Окно с текстом; body: список (строка, это_заголовок)."""
    T = theme()
    cols, _ = term()
    width = 70
    content = [" " + (tc(T["accent"], text, True) if head else tc(T["text"], text)) for text, head in body]
    pad = " " * max(0, (cols - width - 2) // 2)
    lines = [pad + l for l in panel(content, width, title)]
    lines.append(center(tc(T["dim"], "Нажмите любую клавишу или кликните…"), cols))
    clear()
    put(screen(lines)[1])
    wait_close()
    clear()


def help_screen():
    info_screen("Как играть в сапёра", [
        ("Открывайте клетки, не попадайте на мины. Цифра — сколько мин рядом.", False),
        ("МЫШЬ: ЛКМ открыть · ПКМ флажок · СКМ открыть вокруг цифры", True),
        ("КЛАВИАТУРА (и в русской раскладке)", True),
        ("←↑↓→ / WASD двигать · Пробел/Enter/Z открыть · F/X флажок", False),
        ("C вокруг цифры · V радар · H подсказка · P/Esc пауза", False),
        ("O настройки · R заново · M уровни · Q главное меню", False),
        ("ФИШКИ", True),
        ("Комбо: ходите быстрее, чем раз в 3 с — очки до ×5.", False),
        (f"Радар: каждые {RADAR_EVERY} комбо — заряд, V разведает квадрат 3×3.", False),
        ("Без угадайки: поле решается чистой логикой (вкл. в настройках).", False),
        ("Задача дня: одно и то же поле весь день.", False),
        *[(f"{label}: {MODE_HELP[k]}", False) for k, label in MODES[1:]],
    ])


def ach_screen():
    st = DATA["stats"]
    done = sum(1 for key, _, _ in ACHIEVEMENTS if key in DATA["ach"])
    body = [(f"{'★' if key in DATA['ach'] else '☆'} {name:<24}{desc}", key in DATA["ach"])
            for key, name, desc in ACHIEVEMENTS]
    body += [("", False),
             (f"Лучшие очки: {st['best_score']}   Лучшее комбо: x{st['best_combo']}", False),
             (f"Серия побед: {st['streak']}   Рекорд серии: {st['best_streak']}", False)]
    info_screen(f"Достижения {done}/{len(ACHIEVEMENTS)}", body)


MENU_STORE = {}


def build_menu():
    items = []
    for key, level in (("1", "1"), ("2", "2"), ("3", "3"), ("4", "c"), ("5", "d")):
        name, w, h, m = get_level(level)
        if level == "d":
            rec = DATA["daily"].get(today())
            right = f"✔ решена за {rec} c" if rec is not None else "ещё не решена"
        elif level == "c":
            right = "настраивается"
        else:
            rec = DATA["best"].get(best_key(level, CFG["mode"]))
            right = f"★ {rec} c" if rec is not None else "★ —"
        items.append({"id": level, "text": f"{key}  {name:<12}{w:>2}×{h:<2}  {m:>3} мин", "right": right})
    items += [
        {"id": "mode", "text": f"◈  Режим:  ◄ {dict(MODES)[CFG['mode']]} ►", "right": "←→", "sep": True},
        {"id": "ach", "text": "★  Достижения",
         "right": f"{sum(1 for k, _, _ in ACHIEVEMENTS if k in DATA['ach'])}/{len(ACHIEVEMENTS)}"},
        {"id": "settings", "text": "⚙  Настройки", "right": "O"},
        {"id": "help", "text": "?  Как играть", "right": "H"},
        {"id": "back", "text": "←  Главное меню", "right": "Esc", "sep": True},
    ]
    st = DATA["stats"]
    pct = int(100 * st["won"] / st["played"]) if st["played"] else 0
    footer = [f"Игр: {st['played']}   Побед: {st['won']} ({pct}%)   Серия: {st['streak']}",
              "↑↓ / мышь — выбор · Enter — старт · 1–5 быстрый старт · Esc — назад"]
    return "САПЁР", f"выбери уровень · v{VERSION}", items, footer


def menu():
    """Выбор уровня сапёра. Возвращает ключ уровня или None (назад в главное меню)."""
    ids = ["1", "2", "3", "c", "d", "mode", "ach", "settings", "help", "back"]
    while True:
        item, k = pick(build_menu, MENU_STORE, "main")
        quick = {"1": "1", "2": "2", "3": "3", "4": "c", "5": "d"}
        if k in quick:
            item, k = quick[k], "enter"
        elif k in ("o", "s"):
            item, k = "settings", "enter"
        elif k in ("h", "/"):
            item, k = "help", "enter"
        elif k in ("q", "esc"):
            return None
        elif k == "t":
            quests_screen()
            continue
        if item == "mode" and k in ("left", "right", "enter"):
            change(TABS[1][1][0], -1 if k == "left" else 1)
            SND.menu("select")
            save_data()
            continue
        if k != "enter":
            continue
        MENU_STORE["main"] = ids.index(item)
        SND.menu("select")
        if item in ("1", "2", "3", "c", "d"):
            clear()
            return item
        if item == "ach":
            ach_screen()
        elif item == "settings":
            settings_screen()
        elif item == "help":
            help_screen()
        else:
            return None


def confirm(game, question):
    """Вопрос «Да / Нет»: клавиши Д / Y или клик по кнопке. Всё остальное — «нет»."""
    game.prompt = question
    game.render()
    ans = False
    while True:
        k = read_key()
        if k is None:
            time.sleep(0.015)
            continue
        if k == "mouse":
            kind, x, y, b = MOUSE
            if kind == "click":
                p = LAYOUT.get("prompt")
                if b == 1 and p and y == p[0]:
                    if p[1] <= x < p[2]:
                        ans = True
                        break
                    if p[3] <= x < p[4]:
                        break
                elif b == 2:
                    break
            continue
        ans = LAST_RAW.lower() in ("y", "д")
        break
    game.prompt = ""
    return ans


def award(game):
    """Выдаёт новые достижения, возвращает их названия."""
    st = DATA["stats"]
    got = set()
    if game.max_combo >= 15:
        got.add("combo15")
    if game.max_cascade >= 50:
        got.add("cascade")
    if st["played"] - st["won"] >= 10:
        got.add("boom10")
    if game.won:
        got.add("first")
        if game.key == "1" and game.elapsed() < 20 and not game.hints_used:
            got.add("fast")
        if game.key == "3":
            got.add("pro")
        if not game.used_flags:
            got.add("noflag")
        if st["streak"] >= 3:
            got.add("streak3")
        if st["won"] >= 10:
            got.add("ten")
        if game.mode in ("blitz", "fog"):
            got.add(game.mode)
        if game.mode == "lives" and game.lives == 3:
            got.add("flawless")
        if game.key == "d":
            got.add("daily")
    new = [(key, name) for key, name, _ in ACHIEVEMENTS if key in got and key not in DATA["ach"]]
    for key, _ in new:
        DATA["ach"][key] = today()
    return [name for _, name in new]


def finalize(game):
    game.finalized = True
    st = DATA["stats"]
    st["played"] += 1
    st["best_combo"] = max(st["best_combo"], game.max_combo)
    if game.won:
        st["won"] += 1
        st["streak"] += 1
        st["best_streak"] = max(st["best_streak"], st["streak"])
        game.score += max(0, 999 - game.elapsed()) + game.mines * 5     # бонус за победу
        st["best_score"] = max(st["best_score"], game.score)
        t = game.elapsed()
        if game.key in LEVELS:
            bk = best_key(game.key, game.mode)
            best = DATA["best"].get(bk)
            if best is None or t < best:
                DATA["best"][bk] = t
                game.new_record = True
        elif game.key == "d":
            prev = DATA["daily"].get(today())
            DATA["daily"][today()] = t if prev is None else min(prev, t)
    else:
        st["streak"] = 0
    game.new_ach = award(game)
    emit("mines_game")
    if game.won:
        emit("mines_win")
        if game.key == "3":
            emit("mines_pro")
        bonus = {"1": 25, "2": 75, "3": 250}.get(game.key, 20)
        DATA["bj"]["bank"] += bonus
        notify(f"Победа: +{bonus} фишек")
        add_xp(bonus)
    save_data()

    game.msg_until = 0
    if game.won:
        SND.play("win", 4)
        celebrate(game.frame_text)
        if game.new_record and not game.new_ach:
            SND.play("record", 3)
    else:
        mines = [(x, y) for y in range(game.h) for x in range(game.w)
                 if game.mine[y][x] and not game.flag[y][x]]
        if game.boom:
            game.shown_mines.add(game.boom)
            SND.play("boom", 4)
        else:
            SND.play("deny", 4)
        explode(game, mines)
    if game.new_ach:
        game.say("★ Достижение: " + ", ".join(game.new_ach), "accent", 8)
        SND.play("ach", 3)      # не перебивает музыку победы / взрыв
    game.render()
    drain_keys()


def mouse_action(game):
    """Переводит событие мыши в «нажатие клавиши» (или None / "redraw")."""
    kind, x, y, b = MOUSE
    if kind == "click":
        for x1, x2, yy, key in LAYOUT.get("buttons", []):
            if y == yy and x1 <= x < x2:
                return key
    bx, by, W, H = LAYOUT.get("board", (0, 0, 3, 1))
    cx, cy = (x - bx) // W, (y - by) // H
    inside = x >= bx and 0 <= cx < game.w and 0 <= cy < game.h
    if kind == "move":
        hov = hit_test(x, y)
        changed = hov != LAYOUT.get("hover")
        LAYOUT["hover"] = hov
        if inside and CFG["hover"] and not game.paused and not game.over \
                and (cx, cy) != (game.cx, game.cy):
            game.cx, game.cy = cx, cy
            return "redraw"
        return "redraw" if changed else None
    if kind == "click" and inside:
        if not game.paused and not game.over:
            game.cx, game.cy = cx, cy
        return {1: "space", 2: "f", 4: "c"}.get(b)
    return None


def play(key):
    name, w, h, m = get_level(key)
    if CFG["theme"] == -1:
        RANDOM_THEME[0] = rand_theme()
    game = Game(key, name, w, h, m)
    clear()
    if key == "d":
        game.say("Готовлю задачу дня…")
        game.render()
        game.prepare_daily()
        game.say("Центр уже открыт. Поле решается без угадайки!", secs=4)
    game.render()
    last = None
    last_tick = None
    dirs = {"up": (0, -1), "down": (0, 1), "left": (-1, 0), "right": (1, 0)}
    while True:
        # Блиц: время вышло / последние секунды
        if game.mode == "blitz" and game.started and not game.over and not game.paused:
            left = game.time_left()
            if left <= 0:
                game.time_up = True
                game.lose(game.cx, game.cy)
                game.boom = None
                finalize(game)
                continue
            if left <= 10 and left != last_tick:
                last_tick = left
                SND.play("tick")

        k = read_key()
        if k is None:
            time.sleep(0.015)
            now = time.time()
            rainbow = "rainbow" in (CFG["cursor_color"], CFG["flag_color"])
            combo_on = game.combo >= 2 and now - game.last_move <= COMBO_WINDOW and not game.over
            sig = (game.elapsed(), now < game.msg_until, term(),
                   int(now * 6) if rainbow else 0, int(now * 4) if combo_on else -1)
            if sig != last:
                if last and sig[2] != last[2]:
                    clear()
                last = sig
                game.render()
            continue

        if k == "mouse":
            before = (game.cx, game.cy)
            k = mouse_action(game)
            if k is None:
                continue
            if k == "redraw":
                if CFG["snd_move"] and before != (game.cx, game.cy):
                    SND.play("move", 0)
                game.render()
                continue

        k = {"w": "up", "a": "left", "s": "down", "d": "right"}.get(k, k)
        running = game.started and not game.over
        if k == "esc" and game.over:
            return "menu"
        elif k in ("p", "esc"):
            if running:
                game.toggle_pause()
        elif k in ("q", "m", "r"):
            res = {"q": "quit", "m": "menu", "r": "restart"}[k]
            question = {"quit": "Выйти в главное меню?", "menu": "К выбору уровня?", "restart": "Начать заново?"}[res]
            if not running:
                return res
            was_paused = game.paused
            if not was_paused:
                game.toggle_pause()         # пока думаем, время стоит
            if confirm(game, question):
                return res
            if not was_paused:
                game.toggle_pause()
        elif k == "o":
            was_paused = game.paused
            if running and not was_paused:
                game.toggle_pause()
            settings_screen()
            clear()
            if running and not was_paused and game.paused:
                game.toggle_pause()
        elif game.paused:
            if k in ("space", "enter", "z"):
                game.toggle_pause()
        elif not game.over:
            if k in dirs:
                dx, dy = dirs[k]
                nx, ny = game.cx + dx, game.cy + dy
                if CFG["wrap"]:
                    nx, ny = nx % game.w, ny % game.h
                else:
                    nx, ny = max(0, min(game.w - 1, nx)), max(0, min(game.h - 1, ny))
                game.cx, game.cy = nx, ny
                if CFG["snd_move"]:
                    SND.play("move", 0)
            elif k in ("space", "enter", "z"):
                game.open_cell(game.cx, game.cy)
            elif k in ("f", "x"):
                game.toggle_flag(game.cx, game.cy)
            elif k == "c":
                game.do_chord(game.cx, game.cy)
            elif k == "v" and CFG["radar"] and game.key != "d":
                game.use_radar(game.cx, game.cy)
            elif k == "h":
                game.hint()

        if game.over and not game.finalized:
            finalize(game)
        game.render()
        last = None


# ═════════════════════════════ другие игры ═══════════════════════════════


def next_event(redraw, tick=5):
    """Ждёт клавишу или клик мыши, перерисовывая экран. Возвращает имя клавиши / id кнопки."""
    last = None
    hover = [None]
    while True:
        k = read_key()
        if k is None:
            time.sleep(0.015)
            sig = (term(), int(time.time() * tick) if tick else 0)
            if sig != last:
                if last and sig[0] != last[0]:
                    clear()
                last = sig
                redraw()
            continue
        if k == "mouse":
            kind, x, y, b = MOUSE
            hit = hit_test(x, y)
            if kind == "move":
                if hit != hover[0] and (isinstance(hit, str) or isinstance(hover[0], str)):
                    hover[0] = hit
                    redraw()
                hover[0] = hit
                continue
            if kind == "click" and hit is not None and b == 1:
                return hit
            if kind == "click" and b == 2:
                return "rclick"
            continue
        return k


# ──────────────────────────────── блэкджек ───────────────────────────────

FELTS = {"green": (18, 100, 62), "blue": (20, 62, 112), "red": (112, 26, 36), "purple": (64, 32, 98),
         "black": (22, 22, 26), "teal": (10, 92, 96)}
FACES = {"white": ((248, 248, 244), (25, 25, 30)), "cream": ((250, 236, 200), (50, 35, 20)),
         "dark": ((36, 38, 46), (230, 230, 235))}
BACKS = {"lattice": "╳", "dots": "·", "diamond": "◆", "shade": "▒", "waves": "≈", "royal": "♛"}
BACK_COLORS = {"red": (170, 30, 45), "blue": (35, 70, 160), "green": (25, 115, 70),
               "purple": (110, 45, 150), "gold": (150, 115, 20), "black": (30, 30, 36)}
RANKS = ["A", "2", "3", "4", "5", "6", "7", "8", "9", "10", "J", "Q", "K"]
SUITS = "♠♥♦♣"
BETS = [10, 25, 50, 100, 250, 500, 1000]


def card_lines(card, hidden=False):
    """Карта 7×5."""
    if hidden:
        bg = BACK_COLORS[CFG["bj_backcolor"]]
        ch = BACKS[CFG["bj_back"]]
        fg, edge = mix(bg, (255, 255, 255), 0.45), mix(bg, (255, 255, 255), 0.8)
        rows = ["       ", " " + (ch + " ") * 2 + ch + " ", "  " + ch + " " + ch + "  ",
                " " + (ch + " ") * 2 + ch + " ", "       "]
        return [bgs(bg) + fgs(edge if i in (0, 4) else fg) + r + RESET for i, r in enumerate(rows)]
    rank, suit = card
    bg, ink = FACES[CFG["bj_face"]]
    pip = suit if CFG["bj_suits"] == "full" else dict(zip(SUITS, "♤♡♢♧"))[suit]
    red, green, blue = (210, 30, 45), (20, 140, 60), (40, 90, 220)
    color = {"♠": ink, "♥": red, "♦": red, "♣": ink}[suit]
    if CFG["bj_four"]:
        color = {"♠": ink, "♥": red, "♦": blue, "♣": green}[suit]
    mid = {"J": "♞", "Q": "♛", "K": "♚"}.get(rank)
    center_row = f" {suit} {mid} {suit} "[:7] if mid else f"   {suit}   "
    if rank == "A":
        center_row = f"  ‹{suit}›  "
    center_row = center_row.replace(suit, pip)
    rows = [f"{rank:<6} ", f"{pip:<6} ", center_row, f" {pip:>6}", f" {rank:>6}"]
    style = CFG["bj_style"]
    if style == "big":
        rows = [f"{rank:<6} ", f"  {pip}{pip}{pip}  ", f"  {pip}{mid or pip}{pip}  ", f"  {pip}{pip}{pip}  ", f" {rank:>6}"]
    elif style == "minimal":
        rows = ["       ", "       ", center(rank + pip, 7), "       ", "       "]
    elif style == "framed":
        rows = [f"{rank:─<6}╮"[:7], "│     │", f"│  {mid or pip}  │", "│     │", f"╰{rank:─>6}"[:7]]
        rows[0], rows[4] = ("╭" + rank).ljust(6, "─") + "╮", "╰" + rank.rjust(5, "─") + "╯"
    return [bgs(bg) + fgs(color) + BOLD + r + NOBOLD + RESET for r in rows]


def hand_value(cards):
    total = sum(11 if r == "A" else 10 if r in ("10", "J", "Q", "K") else int(r) for r, _ in cards)
    aces = sum(r == "A" for r, _ in cards)
    while total > 21 and aces:
        total -= 10
        aces -= 1
    return total, aces > 0          # (очки, «мягкая» ли рука)


def is_blackjack(cards):
    return len(cards) == 2 and hand_value(cards)[0] == 21


def advise(cards, up, can_double, can_split):
    """Упрощённая базовая стратегия."""
    total, soft = hand_value(cards)
    d = 11 if up == "A" else 10 if up in ("10", "J", "Q", "K") else int(up)
    if can_split and cards[0][0] == cards[1][0]:
        r = cards[0][0]
        if r in ("A", "8") or (r in ("2", "3", "7") and d <= 7) or (r == "6" and d <= 6) \
                or (r == "9" and d not in (7, 10, 11)):
            return "разделить (P)"
    if soft:
        if total >= 19:
            return "хватит (S)"
        if can_double and 15 <= total <= 18 and 4 <= d <= 6:
            return "удвоить (D)"
        return "хватит (S)" if total == 18 and d <= 8 else "ещё (H)"
    if can_double and (total == 11 or (total == 10 and d <= 9) or (total == 9 and 3 <= d <= 6)):
        return "удвоить (D)"
    if total >= 17 or (13 <= total <= 16 and d <= 6) or (total == 12 and 4 <= d <= 6):
        return "хватит (S)"
    return "ещё (H)"


class Blackjack:
    def __init__(self):
        self.st = DATA["bj"]
        self.bet = 50
        self.shoe, self.decks = [], 0
        self.dealer, self.hands, self.cur = [], [], 0
        self.phase = "bet"          # bet → play → done
        self.msg, self.color = "Сделайте ставку и нажмите Enter", "text"
        self.hole = True

    # ----- логика -----
    def draw(self):
        if self.decks != CFG["bj_decks"] or len(self.shoe) < 15:
            self.decks = CFG["bj_decks"]
            self.shoe = [(r, s) for _ in range(self.decks) for s in SUITS for r in RANKS]
            random.shuffle(self.shoe)
            SND.play("shuffle", 2)
        return self.shoe.pop()

    def wait(self, k=1.0):
        delay = {"slow": 0.45, "normal": 0.25, "fast": 0.1, "instant": 0}[CFG["bj_speed"]]
        if delay:
            put(self.frame_text())
            time.sleep(delay * k)

    def give(self, cards):
        cards.append(self.draw())
        SND.play("card")
        self.wait()

    def deal(self):
        bank = self.st["bank"]
        if bank < BETS[0]:
            self.msg, self.color = "Фишки кончились! Нажмите T — там квесты и подработка", "lose"
            SND.play("deny")
            return
        self.bet = min(self.bet, bank)
        self.st["bank"] -= self.bet
        self.dealer, self.hands, self.cur = [], [{"cards": [], "bet": self.bet, "done": False, "result": ""}], 0
        self.phase, self.hole, self.msg, self.color = "play", True, DEALERS[CFG["bj_dealer"]][1], "text"
        h = self.hands[0]["cards"]
        for target in (h, self.dealer, h, self.dealer):
            self.give(target)
        if is_blackjack(h) or is_blackjack(self.dealer):
            self.finish()

    def can_double(self):
        h = self.hands[self.cur]
        return len(h["cards"]) == 2 and self.st["bank"] >= h["bet"]

    def can_split(self):
        c = self.hands[self.cur]["cards"]
        value = lambda r: 10 if r in ("10", "J", "Q", "K") else r
        return (len(c) == 2 and value(c[0][0]) == value(c[1][0]) and len(self.hands) < 4
                and self.st["bank"] >= self.hands[self.cur]["bet"])

    def act(self, what):
        h = self.hands[self.cur]
        if what == "hit":
            self.give(h["cards"])
            if hand_value(h["cards"])[0] >= 21:
                h["done"] = True
        elif what == "stand":
            h["done"] = True
        elif what == "double" and self.can_double():
            self.st["bank"] -= h["bet"]
            h["bet"] *= 2
            SND.play("chip")
            self.give(h["cards"])
            h["done"] = True
        elif what == "split" and self.can_split():
            self.st["bank"] -= h["bet"]
            second = {"cards": [h["cards"].pop()], "bet": h["bet"], "done": False, "result": ""}
            self.hands.insert(self.cur + 1, second)
            aces = h["cards"][0][0] == "A"
            for hand in (h, second):
                self.give(hand["cards"])
                hand["split"] = True
                if aces or hand_value(hand["cards"])[0] == 21:
                    hand["done"] = True
        while self.cur < len(self.hands) and self.hands[self.cur]["done"]:
            self.cur += 1
        if self.cur >= len(self.hands):
            self.cur = len(self.hands) - 1
            self.finish()

    def finish(self):
        self.phase, self.hole = "done", False
        SND.play("card")
        self.wait(1.5)
        natural = len(self.hands) == 1 and is_blackjack(self.hands[0]["cards"]) \
            and not self.hands[0].get("split")
        alive = any(hand_value(h["cards"])[0] <= 21 for h in self.hands)
        if alive and not natural:
            while True:
                total, soft = hand_value(self.dealer)
                if total < 17 or (total == 17 and soft and CFG["bj_h17"]):
                    self.give(self.dealer)
                else:
                    break
        dv = hand_value(self.dealer)[0]
        net = 0
        for h in self.hands:
            pv = hand_value(h["cards"])[0]
            bj = natural and not is_blackjack(self.dealer)
            if bj:
                pay, text = h["bet"] + h["bet"] * 3 // 2, "БЛЭКДЖЕК!"
                self.st["bj"] += 1
            elif pv > 21:
                pay, text = 0, "перебор"
            elif is_blackjack(self.dealer) and not natural:
                pay, text = 0, "у дилера блэкджек"
            elif dv > 21 or pv > dv:
                pay, text = h["bet"] * 2, "победа"
            elif pv == dv:
                pay, text = h["bet"], "ничья"
            else:
                pay, text = 0, "проигрыш"
            h["result"] = text
            self.st["bank"] += pay
            net += pay - h["bet"]
            self.st["hands"] += 1
            self.st["wins"] += pay > h["bet"]
        self.st["best"] = max(self.st["best"], self.st["bank"])
        if net > 0:
            self.msg, self.color = f"Вы выиграли {net}!", "win"
            SND.play("win" if natural else "bjwin", 3)
        elif net < 0:
            self.msg, self.color = f"Вы проиграли {-net}", "lose"
            SND.play("bjlose", 3)
        else:
            self.msg, self.color = "Ничья — ставка вернулась", "text"
            SND.play("push", 3)
        words = DEALERS[CFG["bj_dealer"]]
        line = words[4] if natural and net > 0 else words[2] if net > 0 else words[3] if net < 0 else ""
        if line:
            self.msg += f"  «{line}»"
        if self.st["bank"] < BETS[0]:
            self.msg = "Фишки кончились — загляните в квесты (T)"
        for h in self.hands:
            emit("bj_hand")
            if h["result"] in ("победа", "БЛЭКДЖЕК!"):
                emit("bj_win")
                if h["bet"] > self.bet:
                    emit("bj_double")
                if h["result"] == "БЛЭКДЖЕК!":
                    emit("bj_natural")
        save_data()
        if natural and net > 0:
            celebrate(self.frame_text, 1.8)

    # ----- отрисовка -----
    def frame_text(self):
        T = theme()
        cols, rows = term()
        felt = FELTS[CFG["bj_felt"]]
        width = min(78, cols - 4)
        pad = max(0, (cols - width - 2) // 2)
        gold, white, soft = (255, 215, 90), (245, 245, 240), mix(felt, (255, 255, 255), 0.55)

        weave = {"none": "", "dots": "·     ", "suits": "♠   ♥   ♦   ♣   ", "lines": "╱     "}[CFG["bj_pattern"]]

        def felt_row(content=""):
            if weave:
                free = width - vlen(content)
                left = free // 2
                thread = (weave * (width // len(weave) + 2))
                shade = fgs(mix(felt, (255, 255, 255), 0.18))
                return (bgs(felt) + shade + thread[:left] + "\033[39m" + content.replace(RESET, RESET + bgs(felt))
                        + bgs(felt) + shade + thread[width - (free - left):width] + RESET)
            return bgs(felt) + center(content.replace(RESET, RESET + bgs(felt)), width) + RESET

        def cards_row(cards, hide_second=False):
            art = [card_lines(c, hide_second and i == 1) for i, c in enumerate(cards)]
            if not art:
                art = [[tc(soft, r) for r in ("┌╌╌╌╌╌┐", "╎     ╎", "╎     ╎", "╎     ╎", "└╌╌╌╌╌┘")]] * 2
            return [" ".join(a[i] for a in art) for i in range(5)]

        body = [felt_row()]
        shown = self.dealer[:1] if self.hole else self.dealer
        dv = hand_value(shown)[0] if shown else ""
        body.append(felt_row(tc(soft, f" {DEALERS[CFG['bj_dealer']][0].upper()} ") + tc(white, f"{dv} ", True)))
        body += [felt_row(r) for r in cards_row(self.dealer, self.hole)]
        rule = "дилер берёт на мягких 17" if CFG["bj_h17"] else "дилер стоит на 17"
        body.append(felt_row(tc(mix(felt, (255, 255, 255), 0.3), f"─── блэкджек платит 3 к 2 · {rule} ───")))
        color = {"win": gold, "lose": (255, 130, 130), "text": white}[self.color]
        body.append(felt_row(tc(color, self.msg, True)))

        hands = self.hands or [{"cards": [], "bet": self.bet, "result": ""}]
        blocks, labels = [], []
        for i, h in enumerate(hands):
            art = cards_row(h["cards"])
            if len(hands) > 1 and len(h["cards"]) > 2:       # карты внахлёст, чтобы всё влезло
                cs = [card_lines(c) for c in h["cards"]]
                art = ["".join(re.sub(r"^((?:\033\[[0-9;]*m)+(?:\033\[1m)?)(.{3}).*$", r"\1\2" + RESET, c[r])
                               for c in cs[:-1]) + cs[-1][r] for r in range(5)]
            w = max(vlen(art[0]), 13)
            active = self.phase == "play" and i == self.cur
            val = hand_value(h["cards"])[0] if h["cards"] else ""
            label = ("▶ " if active and len(hands) > 1 else "") + f"{val}  ставка {h['bet']}"
            if h["result"] and len(hands) > 1:
                label = f"{val} · {h['result']}"
            blocks.append([center(r, w) for r in art])
            labels.append(center(tc(gold if active else white, label, active), w))
        body += [felt_row("   ".join(b[r] for b in blocks)) for r in range(5)]
        body.append(felt_row("   ".join(labels)))
        body.append(felt_row())

        lines = [center(tc(T["accent"], "♠ ♥  БЛЭКДЖЕК  ♦ ♣", True), cols),
                 center(tc(T["dim"], "Банк ") + tc(gold, str(self.st["bank"]), True)
                        + tc(T["dim"], "   Ставка ") + tc(T["text"], str(self.bet), True)
                        + tc(T["dim"], f"   Рекорд банка {self.st['best']}   Раздач {self.st['hands']}"), cols)]
        lines += [" " * pad + l for l in panel(body, width, color=mix(felt, (255, 220, 130), 0.5))]

        hint = ""
        if self.phase == "play" and CFG["bj_hint"]:
            hint = "Совет: " + advise(self.hands[self.cur]["cards"], self.dealer[0][0],
                                      self.can_double(), self.can_split())
        lines.append(center(tc(T["nums"][4], hint), cols))
        if self.phase == "play":
            buttons = [("h", "Ещё"), ("s", "Хватит")]
            if self.can_double():
                buttons.append(("d", "Удвоить"))
            if self.can_split():
                buttons.append(("p", "Разделить"))
        else:
            buttons = [("enter", "Раздать"), ("-", "Ставка −"), ("+", "Ставка +")]
        row, regions = button_bar(buttons, len(lines), cols)
        lines.append(row)
        row, more = button_bar([("t", "Квесты"), ("o", "Настройки"), ("m", "Выйти")], len(lines), cols)
        lines.append(row)
        return present(lines, regions + more)

    def render(self):
        put(self.frame_text())


def bj_preview():
    a, b, c = card_lines(("A", "♠")), card_lines(("Q", "♦")), card_lines(("K", "♣"), True)
    felt = bgs(FELTS[CFG["bj_felt"]])
    row = [felt + " " + a[i] + felt + " " + b[i] + felt + " " + c[i] + felt + " " + RESET for i in range(5)]
    blank = felt + " " * 25 + RESET
    return [blank] + row + [blank]


def play_blackjack():
    game = Blackjack()
    clear()
    while True:
        k = next_event(game.render, 0)
        k = {"up": "+", "right": "+", "down": "-", "left": "-", "=": "+", "_": "-", "space": "enter"}.get(k, k)
        if k in ("m", "q", "esc"):
            if game.phase == "play":
                game.msg, game.color = "Сначала доиграйте раздачу", "text"
                SND.play("deny")
                game.render()
                continue
            break
        if k == "o":
            settings_screen("НАСТРОЙКИ БЛЭКДЖЕКА", BJ_TABS, bj_preview)
        elif k == "t":
            quests_screen()
        elif game.phase == "play":
            action = {"h": "hit", "enter": "hit", "s": "stand", "d": "double", "p": "split"}.get(k)
            if action:
                game.act(action)
        elif k == "enter":
            game.deal()
        elif k in ("+", "-"):
            i = min(range(len(BETS)), key=lambda j: abs(BETS[j] - game.bet))
            i = max(0, min(len(BETS) - 1, i + (1 if k == "+" else -1)))
            game.bet = min(BETS[i], max(BETS[0], game.st["bank"]))
            SND.play("chip")
        game.render()
        drain_keys()
    save_data()
    clear()


# ───────────────────────────────── шашки ─────────────────────────────────
# доска — список из 64 клеток: '.', 'w'/'W' (белая/дамка), 'b'/'B'

DIRS = ((-1, -1), (-1, 1), (1, -1), (1, 1))


def ck_start():
    return [("b" if r < 3 else "w" if r > 4 else ".") if (r + c) % 2 else "."
            for r in range(8) for c in range(8)]


def _step(pos, d, n=1):
    r, c = pos // 8 + d[0] * n, pos % 8 + d[1] * n
    return r * 8 + c if 0 <= r < 8 and 0 <= c < 8 else None


def _crowns(sq, side):
    return sq // 8 == (0 if side == "w" else 7)


def _jumps(board, pos, side, king, taken, russian):
    """Одиночные взятия из pos: (куда, кого)."""
    forward = -1 if side == "w" else 1
    for d in DIRS:
        if king and russian:                       # «летающая» дамка
            n = 1
            sq = _step(pos, d, n)
            while sq is not None and board[sq] == ".":
                n += 1
                sq = _step(pos, d, n)
            if sq is None or board[sq].lower() == side or sq in taken:
                continue
            n += 1
            land = _step(pos, d, n)
            while land is not None and board[land] == ".":
                yield land, sq, d
                n += 1
                land = _step(pos, d, n)
        else:
            if not king and not russian and d[0] != forward:
                continue
            mid, land = _step(pos, d), _step(pos, d, 2)
            if land is not None and board[land] == "." and board[mid] != "." \
                    and board[mid].lower() != side and mid not in taken:
                yield land, mid, d


def _chains(board, pos, side, king, taken, path, russian, out):
    options = list(_jumps(board, pos, side, king, taken, russian))
    follow = []
    for land, mid, d in options:
        now_king = king or (russian and _crowns(land, side))
        more = False
        if not (not russian and not king and _crowns(land, side)):
            more = any(True for _ in _jumps(board, land, side, now_king, taken + (mid,), russian))
        follow.append((land, mid, d, now_king, more))
    for land, mid, d, now_king, more in follow:
        if king and russian and not more and any(f[4] for f in follow if f[1] == mid):
            continue        # дамка обязана встать туда, откуда можно бить дальше
        if more:
            _chains(board, land, side, now_king, taken + (mid,), path + (land,), russian, out)
        else:
            out.append((path + (land,), taken + (mid,)))


def ck_moves(board, side, russian=True, free=False):
    """Все разрешённые ходы: (путь, побитые). Бить обязательно."""
    captures = []
    for pos, p in enumerate(board):
        if p.lower() == side:
            board[pos] = "."
            _chains(board, pos, side, p.isupper(), (), (pos,), russian, captures)
            board[pos] = p
    if captures and not free:
        return captures
    quiet = []
    forward = -1 if side == "w" else 1
    for pos, p in enumerate(board):
        if p.lower() != side:
            continue
        king = p.isupper()
        for d in DIRS:
            if not king and d[0] != forward:
                continue
            n = 1
            sq = _step(pos, d)
            while sq is not None and board[sq] == ".":
                quiet.append(((pos, sq), ()))
                if not (king and russian):
                    break
                n += 1
                sq = _step(pos, d, n)
    return captures + quiet


def ck_apply(board, move, russian=True):
    path, taken = move
    b = board[:]
    p = b[path[0]]
    b[path[0]] = "."
    side = p.lower()
    for sq in taken:
        b[sq] = "."
    stops = path[1:] if russian else path[-1:]
    if any(_crowns(sq, side) for sq in stops):
        p = p.upper()
    b[path[-1]] = p
    return b


def ck_eval(board, side, russian):
    score = 0
    for pos, p in enumerate(board):
        if p == ".":
            continue
        r, c = pos // 8, pos % 8
        if p.isupper():
            v = 330 if russian else 160
            v += 6 * (3 - int(max(abs(r - 3.5), abs(c - 3.5))))
        else:
            adv = 7 - r if p == "w" else r
            v = 100 + adv * 4 + (6 if adv == 0 else 0) + (4 if 2 <= c <= 5 else 0)
        score += v if p.lower() == side else -v
    return score


class _TimeUp(Exception):
    pass


def ck_search(board, side, depth, alpha, beta, russian, deadline, ply=0):
    if deadline and time.time() > deadline:
        raise _TimeUp
    moves = ck_moves(board, side, russian)
    if not moves:
        return -10000 + ply
    # на нулевой глубине досчитываем обязательные взятия, чтобы не «зевать»
    if depth <= 0 and not (moves[0][1] and depth > -6):
        return ck_eval(board, side, russian)
    other = "b" if side == "w" else "w"
    moves.sort(key=lambda m: -len(m[1]))
    for m in moves:
        score = -ck_search(ck_apply(board, m, russian), other, depth - 1, -beta, -alpha, russian, deadline, ply + 1)
        if score > alpha:
            alpha = score
            if alpha >= beta:
                break
    return alpha


def ck_best(board, side, level, russian=True):
    moves = ck_moves(board, side, russian)
    if len(moves) < 2:
        return moves[0] if moves else None
    max_depth, budget, noise_amp = {"easy": (1, 1.0, 90), "medium": (4, 2.0, 12),
                                    "hard": (8, 2.0, 0), "master": (14, 4.0, 0)}[level]
    other = "b" if side == "w" else "w"
    random.shuffle(moves)
    best = moves[0]
    deadline = time.time() + budget
    try:
        for depth in range(1, max_depth + 1):
            scored = []
            top = -10 ** 6
            for m in moves:
                alpha = -10 ** 6 if noise_amp else top
                s = -ck_search(ck_apply(board, m, russian), other, depth - 1, -10 ** 6, -alpha,
                               russian, deadline if depth > 1 else None)
                if noise_amp:
                    s += random.uniform(-noise_amp, noise_amp)
                scored.append((s, m))
                top = max(top, s)
            scored.sort(key=lambda x: -x[0])
            best = scored[0][1]
            moves = [m for _, m in scored]          # лучшие — первыми на следующей глубине
    except _TimeUp:
        pass
    return best


CK_BOARDS = {"wood": ((222, 184, 135), (139, 90, 43)), "marble": ((225, 225, 220), (95, 105, 115)),
             "green": ((238, 238, 210), (110, 145, 80)), "ocean": ((200, 225, 240), (50, 110, 160)),
             "neon": ((60, 20, 90), (18, 8, 36)), "rose": ((250, 225, 230), (180, 90, 120)),
             "coal": ((130, 130, 135), (50, 50, 56))}
CK_PIECES = {"classic": ((245, 240, 225), (35, 30, 30)), "redwhite": ((240, 240, 240), (190, 35, 35)),
             "gold": ((250, 205, 60), (60, 60, 75)), "candy": ((255, 130, 200), (60, 200, 220)),
             "fire": ((255, 170, 30), (120, 20, 160))}


def sq_name(sq):
    return "abcdefgh"[sq % 8] + str(8 - sq // 8)


def move_name(m):
    return (":" if m[1] else "-").join(sq_name(s) for s in m[0])


def piece_art(p, W, H, bg):
    """Строки одной клетки с шашкой."""
    light, dark = CK_PIECES[CFG["ck_pieces"]]
    color = light if p.lower() == "w" else dark
    mark = mix(color, (0, 0, 0) if sum(color) > 380 else (255, 255, 255), 0.65)
    crown = "♛" if p.isupper() else ""
    style = CFG["ck_style"]
    if H == 1:
        sym = crown or {"disk": "●", "ring": "◎", "gem": "◆", "star": "★", "square": "■", "flower": "✿",
                        "target": "◉", "heart": "♥"}[style]
        return [bgs(bg) + fgs(color) + BOLD + center(sym, W) + NOBOLD + RESET]
    inner = W - 2 if W >= 6 else W
    if style == "disk":
        top = "▗" + "▄" * (inner - 2) + "▖" if W >= 6 else "▄" * (inner - 2)
        bottom = "▝" + "▀" * (inner - 2) + "▘" if W >= 6 else "▀" * (inner - 2)
        mid = crown or " "
        rows = [fgs(color) + center(top, W),
                center(bgs(color) + fgs(mark) + BOLD + center(mid, inner) + NOBOLD + bgs(bg), W),
                fgs(color) + center(bottom, W)]
        if H == 2:
            rows = [fgs(color) + center(top, W),
                    center(bgs(color) + fgs(mark) + BOLD + center(mid, inner) + NOBOLD + bgs(bg), W)]
    else:
        art = {"ring": ("╭───╮", "│ {} │", "╰───╯", "●"), "gem": (" ╱╲ ", "◀{}▶", " ╲╱ ", "◆"),
               "star": (" ✦ ", "✦ {} ✦", " ✦ ", "★"), "square": ("▛▀▀▀▜", "▌ {} ▐", "▙▄▄▄▟", "■"),
               "flower": (" ❀ ", "❀ {} ❀", " ❀ ", "✿"), "target": ("╭───╮", "┤ {} ├", "╰───╯", "◉"),
               "heart": ("▄▀▄▀▄", "▀▄{}▄▀", "  ▀  ", "♥")}[style]
        mid = art[1].format(crown or art[3])
        if style == "gem":
            mid = art[1].format((crown or "■") + (crown or "■"))
        rows = [fgs(color) + BOLD + center(art[0], W), fgs(color) + BOLD + center(mid, W),
                fgs(color) + BOLD + center(art[2], W)]
        rows = rows[:H]
    return [bgs(bg) + r + NOBOLD + RESET for r in rows]


class Checkers:
    def __init__(self):
        self.russian = CFG["ck_rules"] == "ru"
        self.two = CFG["ck_foe"] == "two"
        self.human = CFG["ck_color"]
        self.board = ck_start()
        self.turn = "w"
        self.cursor = 5 * 8 + (2 if self.human == "w" else 4)
        self.picked = []            # выбранная шашка и промежуточные клетки
        self.history, self.log = [], []
        self.quiet = 0
        self.seen = {}
        self.winner = None          # 'w', 'b', 'draw'
        self.msg = ""
        self.last = ()
        self.moves = ck_moves(self.board, "w", self.russian, True)

    def flipped(self):
        if self.two:
            return CFG["ck_rotate"] and self.turn == "b"
        return self.human == "b"

    def candidates(self):
        n = len(self.picked)
        return [m for m in self.moves if list(m[0][:n]) == self.picked]

    def click(self, sq):
        """Выбор шашки / клетки. Возвращает готовый ход или None."""
        self.msg = ""
        if self.picked:
            cands = self.candidates()
            n = len(self.picked)
            step = [m for m in cands if len(m[0]) > n and m[0][n] == sq]
            final = [m for m in cands if m[0][-1] == sq and sq != self.picked[-1]]
            if step:
                if len(step) == 1:
                    return step[0]
                self.picked.append(sq)
                SND.play("menu")
                return None
            if len(final) == 1:
                return final[0]
            if len(final) > 1:
                self.msg = "Несколько путей — кликайте по клеткам по очереди"
                return None
        if any(m[0][0] == sq for m in self.moves):
            self.picked = [sq]
            SND.play("menu")
        elif self.board[sq].lower() == self.turn:
            self.msg = "Обязательно нужно бить другой шашкой!" if self.moves[0][1] else "Этой шашке некуда идти"
            self.picked = []
            SND.play("deny")
        else:
            self.picked = []
        return None

    def make(self, move, animate=True):
        self.history.append((self.board[:], self.turn, self.quiet, self.last, dict(self.seen)))
        path, taken = move
        piece = self.board[path[0]]
        human_move = not self.two and self.turn == self.human
        if human_move and taken:
            emit("ck_capture", len(taken))
        if animate and CFG["ck_anim"]:
            pace = {"slow": 0.34, "normal": 0.18, "fast": 0.07}[CFG["ck_speed"]]
            temp = self.board[:]
            for a, b in zip(path, path[1:]):
                temp[a], temp[b] = ".", temp[a]
                SND.play("capture" if taken else "piece")
                put(self.frame_text(temp, last=(a, b)))
                time.sleep(pace)
            if taken and CFG["ck_capfx"] != "off":
                glyphs = {"boom": "✶*·", "fade": "▓▒░", "spark": "✦+·"}[CFG["ck_capfx"]]
                for ch in glyphs:
                    put(self.frame_text(temp, last=(path[-2], path[-1]), blast={sq: ch for sq in taken}))
                    time.sleep(pace * 0.7)
        else:
            SND.play("capture" if taken else "piece")
        self.board = ck_apply(self.board, move, self.russian)
        if self.board[path[-1]] != piece:
            SND.play("king", 2)
            if human_move:
                emit("ck_king")
        self.log.append(move_name(move))
        self.quiet = 0 if taken or piece.islower() else self.quiet + 1
        self.last = (path[0], path[-1])
        self.picked = []
        self.turn = "b" if self.turn == "w" else "w"
        self.moves = ck_moves(self.board, self.turn, self.russian, True)
        key = ("".join(self.board), self.turn)
        self.seen[key] = self.seen.get(key, 0) + 1
        if not self.moves:
            self.winner = "b" if self.turn == "w" else "w"
        elif self.quiet >= 30 or self.seen[key] >= 3:
            self.winner = "draw"

    def undo(self):
        if not self.history:
            return
        while self.history:
            self.board, self.turn, self.quiet, self.last, self.seen = self.history.pop()
            if self.log:
                self.log.pop()
            if self.two or self.turn == self.human:
                break
        self.winner, self.picked = None, []
        self.moves = ck_moves(self.board, self.turn, self.russian, True)
        SND.play("unflag")

    # ----- отрисовка -----
    def sizes(self):
        cols, rows = term()
        W, H = {"big": (7, 3), "mid": (6, 2), "small": (4, 1)}[CFG["ck_size"]]
        while H > 1 and (8 * H + 6 > rows or 8 * W + 6 > cols):
            W, H = (6, 2) if H == 3 else (4, 1)
        return W, H

    def frame_text(self, board=None, last=None, blast=None):
        T = theme()
        cols, rows = term()
        board = board or self.board
        last = self.last if last is None else last
        W, H = self.sizes()
        light, dark = CK_BOARDS[CFG["ck_board"]]
        glow = {"green": (60, 230, 110), "blue": (60, 160, 255), "yellow": (255, 225, 50), "pink": (255, 80, 190)}[CFG["ck_hl"]]
        coords = CFG["ck_coords"]
        blast = blast or {}
        flip = self.flipped()
        names = {"w": "белые", "b": "чёрные"}
        if self.winner == "draw":
            status = tc(T["nums"][4], "НИЧЬЯ", True)
        elif self.winner:
            who = f"Победили {names[self.winner]}!" if self.two else \
                ("ВЫ ПОБЕДИЛИ!" if self.winner == self.human else "Компьютер победил")
            status = tc(T["nums"][1] if self.two or self.winner == self.human else T["wrong"], who, True)
        elif not self.two and self.turn != self.human:
            status = tc(T["dim"], "Компьютер думает…")
        else:
            must = " · обязательно бить!" if self.moves and self.moves[0][1] else ""
            status = tc(T["accent"], f"Ходят {names[self.turn]}", True) + tc(T["wrong"], must, True)
        if self.msg:
            status = tc(T["wrong"], self.msg, True)

        targets, mids = set(), set()
        if self.picked and CFG["ck_hints"]:
            n = len(self.picked)
            for m in self.candidates():
                if len(m[0]) > n:
                    mids.add(m[0][n])
                    targets.add(m[0][-1])
        movable = {m[0][0] for m in self.moves} if CFG["ck_hints"] and not self.picked else set()
        human_turn = (self.two or self.turn == self.human) and not self.winner

        width = 8 * W + 4
        side_w = 24
        total = width + (side_w + 4 if CFG["ck_panel"] and cols >= width + side_w + 6 else 0)
        pad = max(0, (cols - total) // 2)
        sp = " " * pad
        rule = "русские" if self.russian else "английские"
        lines = [center(tc(T["accent"], "● ○  ШАШКИ  ○ ●", True) + tc(T["dim"], f"   {rule}"), cols),
                 center(status, cols)]
        files = "hgfedcba" if flip else "abcdefgh"
        lines.append(sp + "  " + "".join(tc(T["dim"], center(f if coords else "", W)) for f in files))
        regions = []
        for vr in range(8):
            r = 7 - vr if flip else vr
            cells = []
            for vc in range(8):
                c = 7 - vc if flip else vc
                sq = r * 8 + c
                bg = dark if (r + c) % 2 else light
                if sq in last:
                    bg = mix(bg, (255, 230, 60), 0.35)
                if sq in movable and human_turn:
                    bg = mix(bg, T["accent"], 0.3)
                if sq in self.picked:
                    bg = mix(bg, glow, 0.65)
                if sq in targets or sq in mids:
                    bg = mix(bg, glow, 0.35)
                if sq == self.cursor and human_turn:
                    bg = mix(bg, pick_color("cursor_color", T["cursor"]), 0.75)
                if sq in blast:
                    art = [bgs(mix(bg, (255, 90, 20), 0.7)) + fgs((255, 245, 150)) + BOLD
                           + center((blast[sq] + " ") * 3 if i == H // 2 else blast[sq], W) + NOBOLD + RESET for i in range(H)]
                elif board[sq] != ".":
                    art = piece_art(board[sq], W, H, bg)
                else:
                    dot = "•" if sq in mids or sq in targets else ""
                    art = [bgs(bg) + fgs((235, 255, 235)) + center(dot if i == H // 2 else "", W) + RESET
                           for i in range(H)]
                cells.append(art)
                x = pad + 2 + vc * W
                regions += [(x, x + W, len(lines) + i, ("sq", sq)) for i in range(H)]
            for i in range(H):
                rank = str(8 - r) if i == H // 2 and coords else " "
                lines.append(sp + tc(T["dim"], rank + " ") + "".join(a[i] for a in cells) + tc(T["dim"], " " + rank))
        lines.append(sp + "  " + "".join(tc(T["dim"], center(f if coords else "", W)) for f in files))

        if total > width:
            lw, dk = CK_PIECES[CFG["ck_pieces"]]
            info = []
            for s, color, name in (("w", lw, "Белые"), ("b", dk, "Чёрные")):
                mine = [p for p in board if p.lower() == s]
                lost = 12 - len(mine)
                info.append(tc(color if sum(color) > 250 else mix(color, (255, 255, 255), 0.4), " ● ", True) + tc(T["text"], f"{name:<7}{len(mine):>3} шт", True))
                info.append(tc(T["dim"], "   побито " + "○" * lost))
            info.append("")
            info.append(tc(T["dim"], " Ходы:"))
            room = max(3, 8 * H - len(info) - 2)
            for i, text in list(enumerate(self.log, 1))[-room:]:
                info.append(tc(T["text"], f" {i:>3}. {text}"[:side_w]))
            info += [""] * (8 * H - len(info))
            box = panel(info[:max(8 * H, 8)], side_w, "Партия")
            for i, row in enumerate(box):
                j = 2 + i
                if j >= len(lines):
                    lines.append("")
                lines[j] = pad_to(lines[j], pad + width + 2) + row
        buttons = [("u", "Отмена"), ("r", "Заново"), ("o", "Настройки"), ("m", "Выйти")]
        row, more = button_bar(buttons, len(lines), cols)
        lines.append(row)
        return present(lines, regions + more)

    def render(self):
        put(self.frame_text())


def ck_preview():
    light, dark = CK_BOARDS[CFG["ck_board"]]
    out = []
    for r, row in enumerate((("w", "b"), ("W", "B"))):
        arts = [piece_art(row[0], 7, 3, dark), [bgs(light) + " " * 7 + RESET] * 3,
                piece_art(row[1], 7, 3, dark), [bgs(light) + " " * 7 + RESET] * 3]
        if r:
            arts = [arts[1], arts[0], arts[3], arts[2]]
        out += ["".join(a[i] for a in arts) for i in range(3)]
    return out


def play_checkers():
    game = Checkers()
    clear()
    while True:
        # ход компьютера
        if not game.winner and not game.two and game.turn != game.human:
            game.render()
            started = time.time()
            move = ck_best(game.board, game.turn, CFG["ck_level"], game.russian)
            time.sleep(max(0, 0.35 - (time.time() - started)))
            game.make(move)
            drain_keys()
            if game.winner:
                ck_finish(game)
            continue
        k = next_event(game.render, 0)
        sq = None
        if isinstance(k, tuple):
            sq = k[1]
            game.cursor = sq
            k = "enter"
        if k in ("m", "q") or (k == "esc" and not game.picked):
            break
        if k in ("esc", "rclick"):
            game.picked = []
        elif k == "o":
            before = (CFG["ck_rules"], CFG["ck_foe"], CFG["ck_color"])
            settings_screen("НАСТРОЙКИ ШАШЕК", CK_TABS, ck_preview)
            if before != (CFG["ck_rules"], CFG["ck_foe"], CFG["ck_color"]):
                game = Checkers()
        elif k == "r":
            game = Checkers()
            clear()
        elif k == "u":
            game.undo()
            clear()
        elif not game.winner:
            step = {"up": (-1, 0), "w": (-1, 0), "down": (1, 0), "s": (1, 0),
                    "left": (0, -1), "a": (0, -1), "right": (0, 1), "d": (0, 1)}.get(k)
            if step:
                sign = -1 if game.flipped() else 1
                r = (game.cursor // 8 + step[0] * sign) % 8
                c = (game.cursor % 8 + step[1] * sign) % 8
                game.cursor = r * 8 + c
            elif k in ("enter", "space"):
                move = game.click(game.cursor)
                if move:
                    game.make(move)
                    if game.winner:
                        ck_finish(game)
        game.render()
    clear()


def ck_finish(game):
    st = DATA["ck"]
    if not game.two and game.winner == game.human:
        emit("ck_win")
        bonus = {"easy": 50, "medium": 150, "hard": 300, "master": 600}[CFG["ck_level"]]
        DATA["bj"]["bank"] += bonus
        notify(f"Победа в шашки: +{bonus} фишек")
        add_xp(bonus // 2)
    if game.winner == "draw":
        st["draws"] += 1
        SND.play("push", 3)
    elif not game.two:
        won = game.winner == game.human
        st["wins" if won else "losses"] += 1
        if won:
            SND.play("win", 4)
            celebrate(game.frame_text)
        else:
            SND.play("bjlose", 3)
    else:
        SND.play("win", 4)
        celebrate(game.frame_text)
    save_data()
    game.render()
    drain_keys()


# ───────────────────────────────── 2048 ──────────────────────────────────

TILE_SETS = {
    "classic": [(205, 193, 180), (238, 228, 218), (237, 224, 200), (242, 177, 121), (245, 149, 99), (246, 124, 95),
                (246, 94, 59), (237, 207, 114), (237, 204, 97), (237, 200, 80), (237, 197, 63), (237, 194, 46)],
    "neon": [(30, 28, 48)] + [hsv(i / 11) for i in range(11)],
    "ocean": [(20, 40, 60)] + [mix((190, 235, 250), (10, 40, 140), i / 10) for i in range(11)],
    "fire": [(45, 30, 28)] + [mix((255, 240, 170), (160, 10, 20), i / 10) for i in range(11)],
    "mono": [(40, 40, 44)] + [mix((90, 90, 96), (245, 245, 250), i / 10) for i in range(11)],
}


def merged_cells(grid, way):
    """Клетки, в которых после сдвига окажется результат слияния."""
    n, cells = len(grid), set()
    for i in range(n):
        line = [(i, j) if way in ("left", "right") else (j, i) for j in range(n)]
        if way in ("right", "down"):
            line.reverse()
        values = [grid[r][c] for r, c in line if grid[r][c]]
        at = k = 0
        while k < len(values):
            if k + 1 < len(values) and values[k] == values[k + 1]:
                cells.add(line[at])
                k += 1
            k += 1
            at += 1
    return cells


def tile_label(v):
    kind = CFG["g2_labels"]
    if not v:
        return ""
    k = v.bit_length() - 1
    if kind == "pow":
        return "2" + str(k).translate(str.maketrans("0123456789", "⁰¹²³⁴⁵⁶⁷⁸⁹"))
    if kind == "abc":
        return LABELS["abc"][k - 1]
    if kind in ("rank", "zoo"):
        return LABELS[kind][k - 1]
    return str(v)


def tile_art(v, bg, fg, W, H):
    look = CFG["g2_look"]
    out = []
    for i in range(H):
        text = center(tile_label(v) if i == H // 2 else "", W)
        if look == "frame" and H >= 3:
            edge = bg if v else mix(bg, (0, 0, 0), 0.3)
            if i == 0 or i == H - 1:
                line = ("┏" if i == 0 else "┗") + "━" * (W - 2) + ("┓" if i == 0 else "┛")
            else:
                line = "┃" + center(tile_label(v) if i == H // 2 else "", W - 2) + "┃"
            out.append(fgs(edge) + BOLD + line + NOBOLD + RESET)
        elif look == "round" and H >= 3 and (i == 0 or i == H - 1):
            out.append(fgs(bg) + (" ▄" if i == 0 else " ▀") + ("▄" if i == 0 else "▀") * (W - 4) + ("▄ " if i == 0 else "▀ ") + RESET)
        else:
            out.append(bgs(bg) + fgs(fg) + BOLD + text + NOBOLD + RESET)
    return out


def slide(row):
    """Сдвигает ряд влево: (новый ряд, очки)."""
    items = [v for v in row if v]
    out, score, i = [], 0, 0
    while i < len(items):
        if i + 1 < len(items) and items[i] == items[i + 1]:
            out.append(items[i] * 2)
            score += items[i] * 2
            i += 2
        else:
            out.append(items[i])
            i += 1
    return out + [0] * (len(row) - len(out)), score


def shift(grid, way):
    n = len(grid)
    if way in ("up", "down"):
        grid = [list(col) for col in zip(*grid)]
    if way in ("right", "down"):
        grid = [row[::-1] for row in grid]
    moved = [slide(row) for row in grid]
    grid, score = [m[0] for m in moved], sum(m[1] for m in moved)
    if way in ("right", "down"):
        grid = [row[::-1] for row in grid]
    if way in ("up", "down"):
        grid = [list(col) for col in zip(*grid)]
    assert len(grid) == n
    return grid, score


class Game2048:
    def __init__(self):
        self.n = CFG["g2_size"]
        self.grid = [[0] * self.n for _ in range(self.n)]
        self.score, self.undo_state = 0, None
        self.over = self.won = False
        self.new = None
        self.merged = set()
        self.spawn()
        self.spawn()

    def spawn(self):
        free = [(r, c) for r in range(self.n) for c in range(self.n) if not self.grid[r][c]]
        if free:
            r, c = random.choice(free)
            self.grid[r][c] = 4 if random.random() < 0.1 else 2
            self.new = (r, c)

    def move(self, way):
        if self.over:
            return
        grid, score = shift(self.grid, way)
        if grid == self.grid:
            return
        self.undo_state = ([row[:] for row in self.grid], self.score)
        self.grid, self.score = grid, self.score + score
        before = sorted(v for row in self.undo_state[0] for v in row if v)
        after = [v for row in grid for v in row if v]
        merges = len(before) - len(after)
        self.merged = set()
        if score:
            self.merged = merged_cells(self.undo_state[0], way)
            top = max(grid[r][c] for r, c in self.merged)
            SND.play(f"merge{min(11, max(1, (top or 4).bit_length() - 1))}")
            emit("g2_merge", merges)
            emit("g2_tile", max(after))
            emit("g2_score", self.score)
        else:
            SND.play("slide")
        self.spawn()
        best = DATA["g2048"]
        best[str(self.n)] = max(best.get(str(self.n), 0), self.score)
        self.over = all(shift(self.grid, w)[0] == self.grid for w in ("up", "down", "left", "right"))
        if not self.won and any(v >= CFG["g2_goal"] for row in self.grid for v in row):
            self.won = True
            SND.play("win", 4)
            celebrate(self.frame_text)
        elif self.over:
            SND.play("bjlose", 3)

    def undo(self):
        if self.undo_state:
            self.grid, self.score = self.undo_state
            self.undo_state, self.over, self.new = None, False, None
            SND.play("unflag")

    def frame_text(self):
        T = theme()
        cols, rows = term()
        palette = TILE_SETS[CFG["g2_colors"]]
        W, H = (10, 5) if self.n == 4 else (9, 3)
        if self.n * H + 10 > rows:
            H = 3 if self.n * 3 + 8 <= rows else 1
        body = []
        for r, row in enumerate(self.grid):
            tiles = []
            for c, v in enumerate(row):
                idx = min(11, v.bit_length() - 1) if v else 0
                bg = palette[idx]
                if (r, c) == self.new:
                    bg = mix(bg, (255, 255, 255), 0.25)
                if CFG["g2_flash"] and (r, c) in self.merged:
                    bg = mix(bg, (255, 255, 255), 0.4)
                fg = (40, 35, 30) if sum(bg) > 420 else (250, 248, 240)
                tiles.append(tile_art(v, bg, fg, W - 1, H))
            gap = " " if CFG["g2_gap"] else ""
            body += [" " + gap.join(t[i] for t in tiles) for i in range(H)]
            if H > 1 and r < self.n - 1 and CFG["g2_gap"]:
                body.append("")
        width = self.n * W + 1
        pad = " " * max(0, (cols - width - 2) // 2)
        lines = [center(tc(T["accent"], f"▦  2048  ·  цель {CFG['g2_goal']}  ▦", True), cols),
                 center(tc(T["dim"], "Очки ") + tc(T["text"], str(self.score), True) + tc(T["dim"], "   Рекорд ")
                        + tc(T["nums"][4], str(DATA["g2048"].get(str(self.n), 0)), True), cols)]
        lines += [pad + l for l in panel(body, width)]
        status = tc(T["wrong"], "Ходов больше нет! R — заново", True) if self.over else \
            tc(T["nums"][1], f"{CFG['g2_goal']} собрано! Можно играть дальше", True) if self.won else \
            tc(T["dim"], "Стрелки / WASD — сдвиг")
        lines.append(center(status, cols))
        row, regions = button_bar([("left", ""), ("up", ""), ("down", ""), ("right", "")], len(lines), cols)
        lines.append(row)
        row, more = button_bar([("u", "Отмена"), ("r", "Заново"), ("o", "Настройки"), ("m", "Выйти")],
                               len(lines), cols)
        lines.append(row)
        return present(lines, regions + more)

    def render(self):
        put(self.frame_text())


def g2_preview():
    palette = TILE_SETS[CFG["g2_colors"]]
    out = []
    for row in ((1, 2, 3), (6, 9, 11)):
        cells = []
        for i in row:
            bg = palette[i]
            fg = (40, 35, 30) if sum(bg) > 420 else (250, 248, 240)
            cells.append([bgs(bg) + fgs(fg) + BOLD + center(str(2 ** i) if j == 1 else "", 8) + NOBOLD + RESET
                          for j in range(3)])
        out += [" ".join(c[j] for c in cells) for j in range(3)] + [""]
    return out[:-1]


def play_2048():
    game = Game2048()
    clear()
    while True:
        k = next_event(game.render, 0)
        k = {"w": "up", "a": "left", "s": "down", "d": "right"}.get(k, k)
        if k in ("m", "q", "esc"):
            break
        if k in ("up", "down", "left", "right"):
            game.move(k)
        elif k == "u":
            game.undo()
        elif k == "r":
            game = Game2048()
            clear()
        elif k == "o":
            settings_screen("НАСТРОЙКИ 2048", G2_TABS, g2_preview)
            if game.n != CFG["g2_size"]:
                game = Game2048()
        game.render()
    save_data()
    clear()


# ═══════════════════ кастомизация v7: новые стили и звуки ═══════════════════

BORDERS = {"round": "╭╮╰╯─│", "single": "┌┐└┘─│", "double": "╔╗╚╝═║", "bold": "┏┓┗┛━┃",
           "dots": "····┄┊", "blocks": "▛▜▙▟▀▌"}
LOGO_PALETTES = {"theme": None,
                 "rainbow": [(255, 80, 80), (255, 170, 40), (255, 230, 60), (80, 230, 110), (70, 160, 255), (190, 100, 255)],
                 "fire": [(255, 240, 150), (255, 150, 30), (220, 40, 30), (255, 150, 30)],
                 "ocean": [(160, 240, 255), (40, 170, 230), (40, 80, 200), (40, 170, 230)],
                 "gold": [(255, 245, 190), (255, 205, 60), (180, 125, 20), (255, 205, 60)],
                 "candy": [(255, 130, 200), (140, 220, 255), (190, 255, 160), (255, 220, 120)],
                 "mono": [(250, 250, 250), (130, 130, 140)]}

UI_TAB = ("Меню", [
    {"key": "ui_border", "label": "Рамки окон", "opts": [("round", "круглые"), ("single", "тонкие"), ("double", "двойные"),
                                                        ("bold", "жирные"), ("dots", "пунктир"), ("blocks", "блоки")]},
    {"key": "ui_accent", "label": "Цвет акцента", "opts": COLOR_OPTS},
    {"key": "ui_select", "label": "Выделение строки", "opts": [("gradient", "градиент"), ("solid", "сплошное"),
                                                              ("line", "подчёркивание"), ("arrows", "стрелки")]},
    {"key": "ui_tabs", "label": "Вид вкладок", "opts": [("pills", "плашки"), ("brackets", "[скобки]"), ("line", "черта")]},
    {"key": "ui_width", "label": "Ширина окна", "opts": [(54, "узкое"), (60, "обычное"), (68, "широкое")]},
    {"key": "ui_space", "label": "Строки с отступом", "opts": ONOFF},
    {"key": "ui_preview", "label": "Предпросмотр", "opts": [("right", "справа"), ("left", "слева"), ("off", "скрыт")]},
    {"key": "ui_desc", "label": "Описания пунктов", "opts": ONOFF},
    {"key": "ui_icon", "label": "Значок заголовка", "opts": [(c, c) for c in ("⚙", "★", "♠", "♛", "✿", "☯", "⚡")]},
    {"key": "ui_logo", "label": "Цвета больших букв", "opts": [("theme", "из темы"), ("rainbow", "радуга"), ("fire", "огонь"),
                                                              ("ocean", "океан"), ("gold", "золото"), ("candy", "конфеты"), ("mono", "белые")]},
    {"key": "ui_anim", "label": "Переливы букв", "opts": ONOFF},
    TABS[0][1].pop(next(i for i, s in enumerate(TABS[0][1]) if s["key"] == "bg_fx")),
])


def _spec(tabs, key):
    return next(s for _, specs in tabs for s in specs if s["key"] == key)


def _new(tabs, tab, key, label, opts, default):
    DEFAULT_CFG[key] = default
    CFG.setdefault(key, default)
    tabs[tab][1].append({"key": key, "label": label, "opts": opts})


for _k, _v in {"ui_border": "round", "ui_accent": "theme", "ui_select": "gradient", "ui_tabs": "pills",
               "ui_width": 60, "ui_space": False, "ui_preview": "right", "ui_desc": True, "ui_icon": "⚙",
               "ui_logo": "theme", "ui_anim": True}.items():
    DEFAULT_CFG[_k] = _v
    CFG.setdefault(_k, _v)

# ── блэкджек ──
_spec(BJ_TABS, "bj_felt")["opts"] += [("brown", "кожаное"), ("pink", "розовое"), ("royal", "королевское ★"),
                                      ("galaxy", "галактика ★")]
_spec(BJ_TABS, "bj_face")["opts"] += [("mint", "мятное"), ("sky", "небесное"), ("pink", "розовое"), ("gold", "золотое ★")]
_spec(BJ_TABS, "bj_back")["opts"] += [("hearts", "сердца"), ("clubs", "трефы"), ("zigzag", "зигзаг"), ("grid", "клетка"),
                                      ("skull", "черепа ★"), ("crown", "корона ★")]
_new(BJ_TABS, 0, "bj_style", "Дизайн карт", [("classic", "классика"), ("big", "крупный знак"), ("minimal", "минимал"),
                                             ("framed", "с рамкой")], "classic")
_new(BJ_TABS, 0, "bj_suits", "Масти", [("full", "♠ ♥ ♦ ♣"), ("outline", "♤ ♡ ♢ ♧")], "full")
_new(BJ_TABS, 0, "bj_pattern", "Узор на сукне", [("none", "нет"), ("dots", "точки"), ("suits", "масти"), ("lines", "штрих")], "none")
_new(BJ_TABS, 1, "bj_dealer", "Крупье", [("max", "Максим"), ("anna", "Анна"), ("robot", "Робот 3000"),
                                         ("pirate", "Пират"), ("silent", "молчун")], "max")
_new(BJ_TABS, 2, "bj_snd", "Звук карт", [("paper", "бумага"), ("snap", "щелчок"), ("arcade", "аркада"), ("soft", "тихие")], "paper")
_new(BJ_TABS, 2, "bj_jingle", "Звук выигрыша", [("coins", "монеты"), ("fanfare", "фанфары"), ("slot", "автомат"),
                                                ("bells", "колокола")], "coins")
BJ_TABS[2] = ("Звук", [s for s in SOUND_TAB[1] if s["key"] in ("sfx", "pack", "volume", "snd_menu")] + BJ_TABS[2][1][len(SOUND_TAB[1]):])

# ── шашки ──
_spec(CK_TABS, "ck_board")["opts"] += [("mint", "мята"), ("sunset", "закат"), ("ice", "лёд"), ("lava", "лава ★"), ("goldb", "золото ★")]
_spec(CK_TABS, "ck_pieces")["opts"] += [("ocean", "морские"), ("forest", "лесные"), ("neon", "неоновые"), ("emerald", "изумруд ★"),
                                       ("galaxy", "галактика ★")]
_spec(CK_TABS, "ck_style")["opts"] += [("square", "квадраты"), ("flower", "цветы"), ("target", "мишени"), ("heart", "сердца")]
_new(CK_TABS, 0, "ck_hl", "Цвет подсветки", [("green", "зелёный"), ("blue", "синий"), ("yellow", "жёлтый"), ("pink", "розовый")], "green")
_new(CK_TABS, 0, "ck_capfx", "Эффект взятия", [("boom", "взрыв"), ("fade", "вспышка"), ("spark", "искры"), ("off", "нет")], "boom")
_new(CK_TABS, 0, "ck_speed", "Скорость ходов", [("slow", "медленно"), ("normal", "обычно"), ("fast", "быстро")], "normal")
_new(CK_TABS, 0, "ck_coords", "Буквы и цифры", ONOFF, True)
_new(CK_TABS, 0, "ck_panel", "Панель партии", ONOFF, True)
_new(CK_TABS, 2, "ck_snd", "Звук ходов", [("wood", "дерево"), ("stone", "камень"), ("glass", "стекло"), ("bit", "8-бит"),
                                          ("scifi", "фантастика")], "wood")
CK_TABS[2] = ("Звук", [s for s in SOUND_TAB[1] if s["key"] in ("sfx", "pack", "volume", "melody", "snd_menu")] + CK_TABS[2][1][len(SOUND_TAB[1]):])

# ── 2048 ──
_spec(G2_TABS, "g2_colors")["opts"] += [("pastel", "пастель"), ("forest", "лес"), ("sunset", "закат"), ("matrix", "матрица"),
                                        ("goldt", "золото ★"), ("galaxy", "галактика ★")]
_new(G2_TABS, 0, "g2_look", "Вид плиток", [("solid", "сплошные"), ("round", "скруглённые"), ("frame", "рамки")], "solid")
_new(G2_TABS, 0, "g2_labels", "Что на плитках", [("num", "числа"), ("pow", "степени 2ⁿ"), ("abc", "буквы"),
                                                 ("rank", "звания"), ("zoo", "зверюшки")], "num")
_new(G2_TABS, 0, "g2_gap", "Просветы", ONOFF, True)
_new(G2_TABS, 0, "g2_flash", "Вспышка при слиянии", ONOFF, True)
_new(G2_TABS, 1, "g2_goal", "Цель", [(n, str(n)) for n in (512, 1024, 2048, 4096)], 2048)
_new(G2_TABS, 2, "g2_snd", "Звук ходов", [("piano", "пианино"), ("classic", "классика"), ("bubble", "пузыри"),
                                          ("laser", "лазер"), ("drum", "барабан")], "piano")
G2_TABS[2] = ("Звук", [s for s in SOUND_TAB[1] if s["key"] in ("sfx", "pack", "volume", "melody", "snd_menu")] + G2_TABS[2][1][len(SOUND_TAB[1]):])

# новые темы
for _t in (
    make_theme("Золото ★", ((190, 150, 40), (176, 138, 34)), ((50, 38, 8), (44, 33, 6)), (255, 245, 200), (60, 40, 0),
               NEON_NUMS, (255, 90, 60), (255, 80, 40), (255, 235, 170), (160, 135, 70), (255, 205, 60), (170, 130, 30), (200, 60, 20)),
    make_theme("Космос ★", ((52, 40, 100), (44, 34, 90)), ((10, 8, 28), (7, 5, 22)), (120, 230, 255), (10, 10, 40),
               NEON_NUMS, (255, 120, 220), (255, 80, 140), (220, 225, 255), (110, 110, 160), (140, 160, 255), (90, 70, 190), (190, 30, 120)),
    make_theme("Арбуз", ((46, 140, 70), (40, 126, 62)), ((240, 90, 100), (228, 80, 92)), (255, 240, 120), (60, 40, 0),
               [(255, 255, 255), (255, 240, 150), (60, 20, 30), (90, 20, 100), (255, 255, 90), (170, 255, 255), (0, 0, 0), (70, 70, 70)],
               (255, 255, 255), (20, 20, 20), (230, 250, 225), (120, 160, 120), (110, 220, 130), (60, 150, 80), (140, 20, 40)),
):
    THEMES.append(_t)
    _spec(TABS, "theme")["opts"].insert(-1, (len(THEMES) - 1, _t["name"]))

FELTS.update(brown=(92, 56, 32), pink=(150, 52, 100), royal=(48, 20, 90), galaxy=(14, 14, 44))
FACES.update(mint=((214, 245, 228), (20, 50, 35)), sky=((214, 234, 255), (20, 35, 60)),
             pink=((255, 222, 232), (70, 20, 40)), gold=((255, 222, 110), (70, 45, 0)))
BACKS.update(hearts="♥", clubs="♣", zigzag="╱", grid="┼", skull="☠", crown="♚")
CK_BOARDS.update(mint=((220, 250, 235), (70, 160, 130)), sunset=((255, 214, 165), (170, 74, 90)),
                 ice=((235, 248, 255), (120, 170, 210)), lava=((255, 150, 40), (80, 16, 10)),
                 goldb=((255, 230, 140), (120, 86, 16)))
CK_PIECES.update(ocean=((190, 245, 255), (10, 40, 110)), forest=((210, 240, 150), (60, 35, 15)),
                 neon=((57, 255, 20), (255, 0, 170)), emerald=((120, 255, 190), (0, 90, 60)),
                 galaxy=((170, 190, 255), (60, 10, 110)))
TILE_SETS.update({
    "pastel": [(228, 224, 232), (255, 214, 224), (255, 224, 196), (255, 244, 188), (220, 245, 190), (190, 240, 214),
               (188, 232, 245), (196, 212, 255), (220, 204, 255), (246, 200, 250), (255, 190, 214), (255, 170, 190)],
    "forest": [(36, 48, 32)] + [mix((220, 240, 160), (20, 80, 40), i / 10) for i in range(11)],
    "sunset": [(50, 30, 50)] + [mix((255, 220, 130), (90, 20, 130), i / 10) for i in range(11)],
    "matrix": [(4, 18, 8)] + [mix((10, 70, 30), (140, 255, 160), i / 10) for i in range(11)],
    "goldt": [(52, 42, 18)] + [mix((255, 244, 190), (150, 100, 0), i / 10) for i in range(11)],
    "galaxy": [(14, 12, 34)] + [hsv(0.55 + i * 0.037) for i in range(11)],
})
LABELS = {"abc": "ABCDEFGHIJKLMNOPQ",
          "rank": ["рядов.", "ефрейт.", "сержант", "старш.", "лейтен.", "капитан", "майор", "полков.", "генерал",
                   "маршал", "ЛЕГЕНДА", "БОГ", "БОГ+", "БОГ++", "∞", "∞", "∞"],
          "zoo": ["мышь", "кот", "пёс", "лиса", "волк", "рысь", "тигр", "медведь", "слон", "кит", "ДРАКОН",
                  "ФЕНИКС", "ТИТАН", "∞", "∞", "∞", "∞"]}
DEALERS = {   # (имя, раздача, вы выиграли, вы проиграли, блэкджек)
    "max": ("Максим", "Делайте ходы!", "Красиво сыграно.", "Бывает, отыграетесь.", "Вот это раздача!"),
    "anna": ("Анна", "Удачи вам!", "Поздравляю!", "Ой, в этот раз не ваше.", "Вау, двадцать одно!"),
    "robot": ("Робот 3000", "КАРТЫ ВЫДАНЫ.", "ОШИБКА: ВЫ ПОБЕДИЛИ.", "РАСЧЁТ ВЕРЕН. БИП.", "ПЕРЕГРЕВ СХЕМ!"),
    "pirate": ("Пират", "Тяни, салага!", "Тысяча чертей!", "Дублоны мои!", "Клянусь якорем!"),
    "silent": ("Крупье", "", "", "", ""),
}


def build_extra(name, var):
    """Звуки со своими вариантами. Возвращает None, если имя не отсюда."""
    def n(f, d, shape="sine", decay=4, to=None, amp=0.7):
        return tone(f, d, shape, decay, to, amp)

    if name in ("card", "shuffle"):
        one = {"paper": lambda: seq((noise(0.07, 6, 0.35, 0.5), 0), (n(900, 0.03, "tri", 5, 400, 0.3), 0.01)),
               "snap": lambda: seq((noise(0.025, 6, 0.0, 0.8), 0), (n(2600, 0.02, "square", 5, amp=0.2), 0)),
               "arcade": lambda: seq((n(700, 0.04, "square", 2, amp=0.35), 0), (n(1050, 0.05, "square", 3, amp=0.3), 0.035)),
               "soft": lambda: noise(0.09, 5, 0.75, 0.35)}[var]()
        return one if name == "card" else seq(*[(one, i * 0.05) for i in range(9)])
    if name == "bjwin":
        if var == "coins":
            rng = random.Random(4)
            return seq(*[(n(rng.uniform(2000, 3600), 0.12, "bell", 6, amp=0.45), i * 0.055) for i in range(11)])
        if var == "fanfare":
            return seq(*[(n(NOTE[a], d, "square", 2, amp=0.5), at) for a, at, d in
                         (("C5", 0, .12), ("E5", .12, .12), ("G5", .24, .12), ("C6", .36, .5))])
        if var == "slot":
            return seq(*[(n(500 + i * 90, 0.06, "square", 2, amp=0.35), i * 0.045) for i in range(14)],
                       (n(1760, 0.4, "bell", 4), 0.66))
        return arp(["C5", "G4", "E5", "C5", "G5", "C6"], 0.13, 0.45, "bell", 4, amp=0.6)
    if name in ("piece", "capture", "king"):
        shape, low, grit = {"wood": ("wood", 230, 0.7), "stone": ("sine", 110, 0.9), "glass": ("bell", 1500, 0.1),
                            "bit": ("square", 330, 0.2), "scifi": ("saw", 600, 0.3)}[var]
        bend = low * (2.2 if var == "scifi" else 0.7)
        if name == "piece":
            return seq((noise(0.04, 7, grit, 0.5), 0), (n(low, 0.09, shape, 5, bend), 0))
        if name == "capture":
            return seq((noise(0.12, 5, grit, 0.8), 0), (n(low * 1.5, 0.12, shape, 4, low * 0.5), 0), (n(low * 2, 0.12, shape, 5), 0.09))
        return seq(*[(n(low * m, 0.28, shape, 4, amp=0.55), i * 0.08) for i, m in enumerate((2, 2.5, 3, 4))])
    if name == "slide" or name.startswith("merge"):
        level = int(name[5:] or 1) if name != "slide" else 0
        f = 196 * 2 ** (level * 2 / 12.0)           # чем больше плитка, тем выше
        if var == "piano":
            if name == "slide":
                return n(196, 0.05, "tri", 4, amp=0.25)
            return seq((n(f * 2, 0.3, "wood", 5), 0), (n(f * 3, 0.25, "wood", 6, amp=0.3), 0.02))
        if var == "classic":
            return n(240, 0.07, "sine", 3, 480, 0.4) if name == "slide" else seq((n(f * 2, 0.07), 0), (n(f * 3, 0.11), 0.05))
        if var == "bubble":
            return n(300 if name == "slide" else f, 0.1, "sine", 2, (300 if name == "slide" else f) * 2.6, 0.6)
        if var == "laser":
            return n(900 if name == "slide" else f * 5, 0.09, "pulse", 3, 200 if name == "slide" else f, 0.4)
        return noise(0.05, 6, 0.8, 0.5) if name == "slide" else seq((noise(0.1, 6, 0.6, 0.6), 0), (n(f / 2, 0.14, "sine", 4, f / 4, 0.9), 0))
    if name == "coin":
        return seq((n(1318, 0.08, "square", 2, amp=0.4), 0), (n(1976, 0.35, "square", 4, amp=0.4), 0.07))
    if name == "quest":
        return arp(["G4", "B4", "D5", "G5", "D5", "G5"], 0.09, 0.25, "bell", 4, amp=0.7)
    if name == "levelup":
        return seq((arp(["C4", "E4", "G4", "C5", "E5", "G5", "C6"], 0.07, 0.18, "square", 3, amp=0.35), 0),
                   (arp(["C5", "E5", "G5", "C6"], 0.0, 0.8, "bell", 3, amp=0.25), 0.5))
    if name == "wheel":
        return n(1500, 0.025, "tri", 5, 900, 0.5)
    return None


def variant(name):
    key = {"win": "melody", "boom": "boom_snd", "card": "bj_snd", "shuffle": "bj_snd", "bjwin": "bj_jingle",
           "piece": "ck_snd", "capture": "ck_snd", "king": "ck_snd", "slide": "g2_snd"}.get(name)
    if name.startswith("merge"):
        key = "g2_snd"
    return CFG[key] if key else ""


# ═════════════════════ квесты, уровни, магазин ══════════════════════════

# товар: (настройка, значение): (цена, название)
SHOP = {
    ("theme", len(THEMES) - 3): (1500, "Тема «Золото»"), ("theme", len(THEMES) - 2): (2000, "Тема «Космос»"),
    ("bj_felt", "royal"): (800, "Королевское сукно"), ("bj_felt", "galaxy"): (900, "Сукно «Галактика»"),
    ("bj_face", "gold"): (1200, "Золотые карты"), ("bj_back", "skull"): (600, "Рубашка с черепами"),
    ("bj_back", "crown"): (900, "Рубашка с короной"), ("ck_board", "lava"): (800, "Доска «Лава»"),
    ("ck_board", "goldb"): (1200, "Золотая доска"), ("ck_pieces", "emerald"): (900, "Изумрудные шашки"),
    ("ck_pieces", "galaxy"): (1100, "Шашки «Галактика»"), ("g2_colors", "goldt"): (700, "Золотые плитки"),
    ("g2_colors", "galaxy"): (900, "Плитки «Галактика»"), ("symbols", "dragon"): (700, "Флаг и мина «Дракон»"),
    ("symbols", "magic"): (700, "Флаг и мина «Магия»"), ("win_fx", "money"): (1000, "Эффект «Денежный дождь»"),
}
SYMS["dragon"] = {"flag": "🐉", "mine": "🌋", "wrong": "❌", "dw": 2}
SYMS["magic"] = {"flag": "🔮", "mine": "🧿", "wrong": "❌", "dw": 2}
_spec(TABS, "symbols")["opts"] += [("dragon", "🐉 🌋 ★"), ("magic", "🔮 🧿 ★")]
_spec(TABS, "win_fx")["opts"].insert(-2, ("money", "денежный дождь ★"))

SPEC = [s for group in (TABS, [UI_TAB], BJ_TABS, CK_TABS, G2_TABS) for _, specs in group for s in specs]
STYLE_KEYS += ("ui_border", "ui_select", "ui_tabs", "ui_logo", "bj_style", "bj_pattern", "ck_hl", "g2_look", "g2_labels")
DESCRIPTIONS.update({
    "ui_border": "Рамки всех окон: меню, настройки, квесты.", "ui_accent": "Заголовки и стрелки во всех меню.",
    "ui_logo": "Большие буквы в главном меню и квестах.", "g2_labels": "Можно играть не с числами, а со званиями или зверями.",
    "g2_goal": "На какой плитке засчитывается победа.", "bj_dealer": "У каждого крупье свои реплики.",
    "ck_capfx": "Видно, когда включена анимация ходов.", "theme": "★ — открывается в магазине или квестах.",
})


def profile():
    p = DATA.setdefault("profile", {})
    for key, value in (("xp", 0), ("owned", []), ("career", {}), ("claimed", []), ("day", ""), ("daily", {}),
                       ("taken", []), ("wheel", ""), ("bonus", "")):
        p.setdefault(key, value)
    if p["day"] != today():
        # забытые награды за вчерашние задания не пропадают
        for q in daily_list(p["day"]) if p["day"] else []:
            if p["daily"].get(q[0], 0) >= q[3] and q[0] not in p["taken"]:
                DATA["bj"]["bank"] += q[4]
                p["xp"] += q[5]
        p.update(day=today(), daily={}, taken=[])
    return p


def unlocked(key, value):
    return (key, value) not in SHOP or f"{key}:{value}" in profile()["owned"]


def rand_theme():
    return random.choice([i for i in range(len(THEMES)) if unlocked("theme", i)])


def unlock(key, value):
    tag = f"{key}:{value}"
    if tag not in profile()["owned"]:
        profile()["owned"].append(tag)


def level_of(xp):
    """(уровень, набрано на уровне, нужно на уровне)."""
    level, need = 1, 100
    while xp >= need:
        xp -= need
        level += 1
        need = 100 * level
    return level, xp, need


NOTICE = ["", 0.0]


def notify(text, secs=4.0):
    NOTICE[:] = [text, time.time() + secs]


def toast():
    if time.time() >= NOTICE[1]:
        return ""
    cols, _ = term()
    text = f"  {NOTICE[0]}  "
    return f"\033[1;{max(1, (cols - vlen(text)) // 2)}H" + bgs((255, 205, 60)) + tc((30, 20, 0), text, True) + RESET


def add_xp(amount):
    p = profile()
    before = level_of(p["xp"])[0]
    p["xp"] += amount
    after = level_of(p["xp"])[0]
    if after > before:
        gift = sum(100 * lv for lv in range(before + 1, after + 1))
        DATA["bj"]["bank"] += gift
        notify(f"▲ Уровень {after}! +{gift} фишек")
        SND.play("levelup", 4)


# (id, название, событие, цель, фишки, опыт[, подарок])
DAILY_POOL = [
    ("d_mwin", "Выиграть в сапёра", "mines_win", 1, 250, 60), ("d_cells", "Открыть 200 клеток", "cells", 200, 200, 50),
    ("d_combo", "Набрать комбо x10", "combo", 10, 200, 50), ("d_radar", "Применить радар", "radar", 1, 200, 40),
    ("d_mplay", "Сыграть 3 партии в сапёра", "mines_game", 3, 150, 40),
    ("d_hands", "Сыграть 10 раздач", "bj_hand", 10, 150, 40), ("d_bjwin", "Выиграть 4 раздачи", "bj_win", 4, 200, 50),
    ("d_double", "Выиграть с удвоением", "bj_double", 1, 250, 50),
    ("d_capt", "Побить 10 шашек", "ck_capture", 10, 200, 50), ("d_ckwin", "Выиграть в шашки", "ck_win", 1, 300, 80),
    ("d_king", "Провести дамку", "ck_king", 1, 200, 50),
    ("d_merge", "100 слияний в 2048", "g2_merge", 100, 200, 50), ("d_t256", "Собрать плитку 256", "g2_tile", 256, 200, 50),
    ("d_g2s", "Набрать 3000 очков в 2048", "g2_score", 3000, 200, 50),
]
CAREER = [
    ("c_m10", "10 побед в сапёре", "mines_win", 10, 1000, 300, ("symbols", "magic")),
    ("c_pro", "Победить на Профи", "mines_pro", 1, 2000, 500, ("theme", len(THEMES) - 3)),
    ("c_cells", "Открыть 5000 клеток", "cells", 5000, 800, 250), ("c_combo", "Комбо x25", "combo", 25, 700, 200),
    ("c_bj", "Выиграть 50 раздач", "bj_win", 50, 1000, 300, ("bj_back", "crown")),
    ("c_nat", "10 блэкджеков", "bj_natural", 10, 800, 250), ("c_ck", "5 побед в шашках", "ck_win", 5, 1200, 350, ("ck_pieces", "emerald")),
    ("c_capt", "Побить 150 шашек", "ck_capture", 150, 700, 200), ("c_t1024", "Плитка 1024", "g2_tile", 1024, 800, 250),
    ("c_t2048", "Плитка 2048", "g2_tile", 2048, 2000, 500, ("g2_colors", "galaxy")),
]
PEAKS = ("combo", "g2_tile", "g2_score")


def daily_list(day=None):
    return random.Random("quests-" + (day or today())).sample(DAILY_POOL, 4)


def emit(event, amount=1):
    """Игра сообщает о событии — двигаем прогресс квестов."""
    p = profile()
    for quests, store in ((daily_list(), p["daily"]), (CAREER, p["career"])):
        for q in quests:
            if q[2] != event:
                continue
            old = store.get(q[0], 0)
            new = max(old, amount) if event in PEAKS else old + amount
            store[q[0]] = min(new, q[3])
            if old < q[3] <= new:
                notify(f"✔ Квест выполнен: {q[1]} — забери награду (T)")
                SND.play("quest", 3)
                save_data()


def ready_rewards():
    p = profile()
    return sum(p["daily"].get(q[0], 0) >= q[3] and q[0] not in p["taken"] for q in daily_list()) \
        + sum(p["career"].get(q[0], 0) >= q[3] and q[0] not in p["claimed"] for q in CAREER)


def claim(q, daily):
    p = profile()
    store, done = (p["daily"], p["taken"]) if daily else (p["career"], p["claimed"])
    if q[0] in done:
        notify("Эта награда уже получена")
        return False
    if store.get(q[0], 0) < q[3]:
        notify("Квест ещё не выполнен")
        SND.play("deny")
        return False
    done.append(q[0])
    DATA["bj"]["bank"] += q[4]
    gift = ""
    if len(q) > 6:
        unlock(*q[6])
        gift = f" и {SHOP[q[6]][1]}"
    notify(f"+{q[4]} фишек, +{q[5]} опыта{gift}")
    SND.play("coin", 3)
    add_xp(q[5])
    save_data()
    return True


def bar(done, goal, width=8):
    n = int(width * min(1, done / goal))
    return "■" * n + "·" * (width - n)


def header_line():
    level, have, need = level_of(profile()["xp"])
    return f"уровень {level} {bar(have, need, 10)} {have}/{need}   фишки {DATA['bj']['bank']}"


QUEST_STORE = {}


def quests_screen():
    tab = [0]

    def build():
        p = profile()
        daily = tab[0] == 0
        quests = daily_list() if daily else CAREER
        store, done = (p["daily"], p["taken"]) if daily else (p["career"], p["claimed"])
        items = []
        for q in quests:
            got = store.get(q[0], 0)
            if q[0] in done:
                mark, right, glow = "✔", "получено", False
            elif got >= q[3]:
                mark, right, glow = "★", f"ЗАБРАТЬ +{q[4]}" + (" + подарок" if len(q) > 6 else ""), True
            else:
                mark, glow = "○", False
                right = f"{bar(got, q[3])} {got}/{q[3]}  +{q[4]}" + (" ♦" if len(q) > 6 else "")
            items.append({"id": q[0], "text": f"{mark} {q[1]}", "right": right, "glow": glow, "q": q})
        if daily:
            free = p["bonus"] != today()
            items.append({"id": "bonus", "text": "☀ Ежедневный подарок", "sep": True, "glow": free,
                          "right": "ЗАБРАТЬ +150" if free else "приходи завтра"})
        broke = DATA["bj"]["bank"] < BETS[0]
        items.append({"id": "work", "text": "⚒ Подработка (если фишки кончились)", "glow": broke,
                      "right": "ЗАБРАТЬ +100" if broke else "когда меньше 10", "sep": not daily})
        items.append({"id": "back", "text": "← Назад"})
        title = "▶ на сегодня ◀     за всё время" if daily else "на сегодня     ▶ за всё время ◀"
        return "КВЕСТЫ", title, items, [header_line(), "←→ вкладки · Enter — забрать награду · ♦ с подарком · Esc — назад"]

    while True:
        item, k = pick(build, QUEST_STORE, "q")
        if k in ("esc", "q", "m") or (k == "enter" and item == "back"):
            break
        if k in ("left", "right"):
            tab[0] ^= 1
            SND.menu()
            clear()
        elif k == "enter":
            p = profile()
            if item == "bonus":
                if p["bonus"] != today():
                    p["bonus"] = today()
                    DATA["bj"]["bank"] += 150
                    SND.play("coin", 3)
                    notify("+150 фишек")
            elif item == "work":
                if DATA["bj"]["bank"] < BETS[0]:
                    DATA["bj"]["bank"] += 100
                    SND.play("coin", 3)
                    notify("Помыл фишки в казино: +100")
            else:
                pool = daily_list() if tab[0] == 0 else CAREER
                if claim(next(q for q in pool if q[0] == item), tab[0] == 0):
                    celebrate(lambda: "\033[H\033[J" + toast(), 1.0)
            save_data()
    save_data()
    clear()


def shop_screen():
    def build():
        items = []
        for (key, value), (price, name) in SHOP.items():
            if unlocked(key, value):
                right = "✔ надето" if CFG[key] == value else "куплено · Enter надеть"
            else:
                right = f"{price} фишек"
            items.append({"id": (key, value), "text": f"♦ {name}", "right": right})
        items.append({"id": "back", "text": "← Назад", "sep": True})
        return "МАГАЗИН", "эксклюзивы за фишки из блэкджека и квестов", items, [header_line(), "Enter — купить / надеть · Esc — назад"]

    while True:
        item, k = pick(build, QUEST_STORE, "shop")
        if k in ("esc", "q", "m") or (k == "enter" and item == "back"):
            break
        if k != "enter":
            continue
        key, value = item
        price, name = SHOP[item]
        if unlocked(key, value):
            CFG[key] = value
            notify(f"Надето: {name}")
            SND.menu("select")
        elif DATA["bj"]["bank"] >= price:
            DATA["bj"]["bank"] -= price
            unlock(key, value)
            CFG[key] = value
            notify(f"Куплено: {name}")
            SND.play("coin", 3)
        else:
            notify(f"Не хватает {price - DATA['bj']['bank']} фишек")
            SND.play("deny")
        save_data()
    clear()


PRIZES = [("+50", 50, 0), ("+100", 100, 0), ("+30 XP", 0, 30), ("+200", 200, 0), ("+75", 75, 0),
          ("+100 XP", 0, 100), ("+500", 500, 0), ("ПОДАРОК", -1, 0), ("+150", 150, 0), ("+1000", 1000, 0)]
WEIGHTS = [18, 18, 14, 14, 14, 8, 6, 4, 8, 2]


def wheel_screen():
    def draw(pos, message):
        T = theme()
        cols, _ = term()
        cells = []
        for i in range(-3, 4):
            index = (pos + i) % len(PRIZES)
            color = hsv(index / len(PRIZES))
            if i == 0:
                bg, fg = color, (10, 10, 10)
            else:
                bg, fg = mix((15, 15, 20), color, 0.5 - abs(i) * 0.11), (230, 230, 235)
            cells.append([bgs(bg) + tc(fg, center(PRIZES[index][0] if r == 1 else "", 9), i == 0) + RESET for r in range(3)])
        strip = [" ".join(c[r] for c in cells) for r in range(3)]
        body = ["", center(tc(T["accent"], "▼", True), 69)] + strip + [center(tc(T["accent"], "▲", True), 69), "",
                center(tc(T["nums"][4], message, True), 69), ""]
        lines = [" " * max(0, (cols - vlen(l)) // 2) + l for l in big_text("КОЛЕСО", time.time() * 0.2)]
        pad = " " * max(0, (cols - 71) // 2)
        lines += [""] + [pad + l for l in panel(body, 69, "Колесо удачи")]
        lines.append(center(tc(T["dim"], header_line()), cols))
        row, regions = button_bar([("enter", "Крутить"), ("m", "Назад")], len(lines), cols)
        lines.append(row)
        put(present(lines, regions))

    pos, message = 0, "Одно бесплатное вращение в день"
    clear()
    while True:
        draw(pos, message)
        k = next_event(lambda: draw(pos, message), 0)
        if k in ("m", "q", "esc"):
            break
        if k not in ("enter", "space"):
            continue
        p = profile()
        if p["wheel"] == today():
            message = "Сегодня уже крутили — приходите завтра!"
            SND.play("deny")
            continue
        p["wheel"] = today()
        target = random.choices(range(len(PRIZES)), WEIGHTS)[0]
        steps = 3 * len(PRIZES) + (target - pos) % len(PRIZES)
        for i in range(steps):
            pos = (pos + 1) % len(PRIZES)
            SND.play("wheel")
            draw(pos, "Крутится…")
            time.sleep(0.025 + 0.28 * (i / steps) ** 4)
        label, chips, xp = PRIZES[pos]
        message = f"Выпало: {label}!"
        if chips < 0:
            locked = [item for item in SHOP if not unlocked(*item)]
            if locked:
                item = random.choice(locked)
                unlock(*item)
                message = f"ПОДАРОК: {SHOP[item][1]}!"
            else:
                chips = 700
                message = "Всё уже открыто — держите 700 фишек!"
        DATA["bj"]["bank"] += max(0, chips)
        if xp:
            add_xp(xp)
        save_data()
        SND.play("quest", 3)
        celebrate(lambda: (draw(pos, message), "")[1], 1.6)
        drain_keys()
    clear()


# ──────────────────────────────── зал игр ────────────────────────────────

ART = {
    "mines": ((255, 120, 110), ["■ ■ ■ 1 · · · ", "■ ☼ ■ 2 1 1 · ", "■ ■ ■ ■ ► 1 · ", "1 2 2 2 1 1 · ", "· 1 ► 1 · · · "]),
    "bj": ((255, 110, 110), ["╭─────╮╭─────╮", "│A    ││K    │", "│  ♠  ││  ♥  │", "│    A││    K│", "╰─────╯╰─────╯"]),
    "ck": ((230, 190, 130), ["██  ● ██  ●   ", "  ●   ██  ██ ●", "██  ██  ♛ ██  ", "  ○   ○   ○   ", "██  ○ ██  ○   "]),
    "g2": ((245, 150, 90), ["┌────┬────┐   ", "│ 2  │ 16 │   ", "├────┼────┤   ", "│ 128│2048│   ", "└────┴────┘   "]),
    "quests": ((255, 215, 80), ["      ★       ", "     ★★★      ", "  ★★★★★★★★★   ", "    ★★★★★     ", "   ★★   ★★    "]),
    "shop": ((120, 230, 170), ["   ▄▄▄▄▄▄▄    ", "  ▀▀▀▀▀▀▀▀▀   ", "  █ ♦ █ ♠ █   ", "  █   █   █   ", "  ▀▀▀▀▀▀▀▀▀   "]),
    "wheel": ((190, 130, 255), ["    ▄███▄     ", "  ▄█▀ │ ▀█▄   ", "  ██──●──██   ", "  ▀█▄ │ ▄█▀   ", "    ▀███▀     "]),
    "settings": ((130, 190, 255), ["  ━━●━━━━━━   ", "  ━━━━━●━━━   ", "  ━●━━━━━━━   ", "  ━━━━●━━━━   ", "  ━━━━━━●━━   "]),
    "quit": ((190, 190, 200), ["   ┏━━━━━━┓   ", "   ┃ ┌──┐ ┃   ", "   ┃ │  │●┃   ", "   ┃ └──┘ ┃   ", "   ┗━━━━━━┛   "]),
}
HUB = [("mines", "САПЁР"), ("bj", "БЛЭКДЖЕК"), ("ck", "ШАШКИ"), ("g2", "2048"), ("quests", "КВЕСТЫ"),
       ("shop", "МАГАЗИН"), ("wheel", "КОЛЕСО УДАЧИ"), ("settings", "НАСТРОЙКИ"), ("quit", "ВЫХОД")]
HUB_DESC = {
    "mines": "Сапёр: 3 уровня, свой размер, задача дня, режимы, комбо и радар",
    "bj": "Блэкджек против крупье: ставки, удвоение, разделение пар",
    "ck": "Шашки против компьютера или вдвоём: русские и английские правила",
    "g2": "2048: сдвигайте плитки и собирайте большие числа",
    "quests": "Ежедневные и долгие задания — за них фишки, опыт и подарки",
    "shop": "Магазин: тратьте фишки на эксклюзивные темы и стили",
    "wheel": "Одно бесплатное вращение в день — призы и подарки",
    "settings": "Вид, звук, игра: темы, цвета, звуки, размер поля",
    "quit": "Сохранить всё и закрыть игру",
}


def hub_note(key):
    p = profile()
    if key == "mines":
        st = DATA["stats"]
        return f"побед {st['won']} из {st['played']}"
    if key == "bj":
        return f"банк {DATA['bj']['bank']}"
    if key == "ck":
        return f"побед {DATA['ck']['wins']} из {DATA['ck']['wins'] + DATA['ck']['losses']}"
    if key == "g2":
        return f"рекорд {DATA['g2048'].get(str(CFG['g2_size']), 0)}"
    if key == "quests":
        ready = ready_rewards()
        return f"наград ждёт: {ready}" if ready else "задания и призы"
    if key == "shop":
        return f"открыто {sum(unlocked(*i) for i in SHOP)}/{len(SHOP)}"
    if key == "wheel":
        return "уже крутили" if p["wheel"] == today() else "БЕСПЛАТНО!"
    if key == "settings":
        return "вид · звук · игра"
    return "до встречи!"


def draw_main(sel):
    T = theme()
    cols, rows = term()
    now = time.time()
    compact = rows < 38
    if rows >= 26:
        logo = big_text("ИГРЫ", now * 0.2 if CFG["ui_anim"] else 0)
    else:
        logo = [tc(T["accent"], "И  Г  Р  Ы", True)]
    lines = [" " * max(0, (cols - vlen(l)) // 2) + l for l in logo]
    lines.append(center(tc(T["dim"], f"pysaper · v{VERSION} · выбери игру"), cols))
    lines.append(center(tc(T["nums"][4], header_line(), True), cols))
    gap = 2
    tw = max(16, min(24, (cols - 6 - 2 * gap) // 3 - 2))
    total = 3 * (tw + 2) + 2 * gap
    pad = max(0, (cols - total) // 2)
    regions = []
    for row in range(3):
        tiles = []
        for c in range(3):
            i = row * 3 + c
            key, name = HUB[i]
            on = i == sel
            color, art = ART[key]
            if on:
                border = BORDERS["double"]
                edge = mix(color, (255, 255, 255), 0.5 * (int(now * 4) % 2))
            else:
                border, edge, color = BORDERS[CFG["ui_border"]], T["border"], mix(color, (40, 40, 48), 0.45)
            b = fgs(edge)
            body = [] if compact else [center(tc(color, a, True), tw) for a in art]
            title = f"{i + 1}  " + (("▶ " + name + " ◀") if on else name)
            body.append(bgs(mix(T["open"][0], ART[key][0], 0.5)) + tc((255, 255, 255), center(title, tw), True) + RESET
                        if on else center(tc(T["text"], title, True), tw))
            body.append(center(tc(T["nums"][1] if on else T["dim"], hub_note(key)), tw))
            tile = [b + border[0] + border[4] * tw + border[1] + RESET]
            tile += [b + border[5] + RESET + l + RESET + b + border[5] + RESET for l in body]
            tile.append(b + border[2] + border[4] * tw + border[3] + RESET)
            tiles.append(tile)
        top = len(lines)
        for r in range(len(tiles[0])):
            lines.append(" " * pad + (" " * gap).join(t[r] for t in tiles))
        for c in range(3):
            x = pad + c * (tw + 2 + gap)
            regions += [(x, x + tw + 2, top + r, row * 3 + c) for r in range(len(tiles[0]))]
    lines.append(center(tc(T["nums"][4], HUB_DESC[HUB[sel][0]], True), cols))
    btn, more = button_bar([("h", "Как играть"), ("a", "Достижения"), ("t", "Квесты"), ("o", "Настройки")],
                           len(lines), cols)
    lines.append(btn)
    lines.append(center(tc(T["dim"], "стрелки / мышь — выбор · Enter или клик — открыть · 1–9 — быстрый вход · Esc — выход"), cols))
    put(present(lines, regions + more) + backdrop(pad, pad + total, cols, rows))


def main_menu():
    """Главное меню. Возвращает id пункта из HUB (или 'help' / 'ach')."""
    sel = MENU_STORE.get("hub", 0)
    clear()
    last, dirty, hover = None, True, None
    while True:
        if dirty:
            profile()
            draw_main(sel)
            dirty = False
        k = read_key()
        if k is None:
            time.sleep(0.02)
            sig = (term(), int(time.time() * 4))
            if sig != last:
                if last and sig[0] != last[0]:
                    clear()
                last = sig
                dirty = True
            continue
        if k == "mouse":
            kind, x, y, b = MOUSE
            hit = hit_test(x, y)
            if kind == "wheel":
                k = "left" if b > 0 else "right"
            elif kind == "move":
                if hit != hover:
                    hover, dirty = hit, True
                if isinstance(hit, int) and hit != sel:
                    sel, dirty = hit, True
                    SND.menu()
                continue
            elif kind == "click" and b == 1 and hit is not None:
                if isinstance(hit, int):
                    MENU_STORE["hub"] = hit
                    SND.menu("select")
                    return HUB[hit][0]
                k = hit
            else:
                continue
        dirty = True
        k = {"space": "enter"}.get(k, k)
        if k in ("left", "right"):
            sel = (sel + (1 if k == "right" else -1)) % 9
            SND.menu()
        elif k in ("up", "down"):
            sel = (sel + (3 if k == "down" else -3)) % 9
            SND.menu()
        elif k.isdigit() and 1 <= int(k) <= 9:
            MENU_STORE["hub"] = int(k) - 1
            SND.menu("select")
            return HUB[int(k) - 1][0]
        elif k == "enter":
            MENU_STORE["hub"] = sel
            SND.menu("select")
            return HUB[sel][0]
        elif k in ("q", "esc"):
            return "quit"
        elif k == "o":
            return "settings"
        elif k == "t":
            return "quests"
        elif k == "h":
            return "help"
        elif k == "a":
            return "ach"


def run_mines():
    """Сапёр: выбор уровня и сама игра. Выход — в главное меню."""
    while True:
        key = menu()
        if key is None:
            return
        while True:
            res = play(key)
            if res != "restart":
                break
        if res == "quit":
            return
        clear()


ACTIONS = {"mines": run_mines, "bj": play_blackjack, "ck": play_checkers, "g2": play_2048,
           "quests": quests_screen, "shop": shop_screen, "wheel": wheel_screen,
           "settings": lambda: settings_screen("ОБЩИЕ НАСТРОЙКИ"), "help": help_screen, "ach": ach_screen}


def main():
    load_data()
    sanitize()
    for key, value in list(SHOP):          # некупленное из магазина не надеваем
        if CFG[key] == value and not unlocked(key, value):
            CFG[key] = DEFAULT_CFG[key]
    if CFG["theme"] == -1:
        RANDOM_THEME[0] = rand_theme()
    INP.start()
    put("\033[?1049h\033[?25l")  # отдельный экран и скрытый курсор
    clear()
    try:
        while True:
            choice = main_menu()
            if choice == "quit":
                break
            clear()
            ACTIONS[choice]()
            clear()
    except KeyboardInterrupt:
        pass
    finally:
        save_data()
        SND.stop()
        INP.stop()
        put("\033[0m\033[?25h\033[?1049l")


if __name__ == "__main__":
    main()
