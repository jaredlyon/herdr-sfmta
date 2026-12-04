"""Draws every sprite sheet into assets/*.png and writes assets/sprites.json and assets/scene.json. Rerunnable.

    python tools/draw.py && python tools/build.py --preview docs/preview.png

This file is the source of the art, of the sheet manifest and of the scene placement: edit here, never the
JSON or PNG files. Our own pixels only: no agency logos or wordmarks, nothing traced from photos.
"""
import json, math, random
from pathlib import Path
from PIL import Image

ASSETS = Path(__file__).resolve().parent.parent / "assets"
SHEETS = {}

O = "#17131f"                                             # outline for vehicles and characters
WIN, DARKWIN = "#ffe9a6", "#3b4468"                       # building windows: WIN is glass blue by day (swap)
LAMP, BAYLIGHT = "#ffe9b0", "#fff3b0"                     # lamp globes and bridge lights, off by day (swap)
RED, GREEN, GOLD, BLUE = "#ff4b3e", "#4be07a", "#ffe36b", "#6fb6ff"   # glow colors: never tinted
LIT = {"win": "#ffeaa8", "hi": "#fff7d6", "head": GOLD, "tail": RED}
OFF = {"win": "#2a3956", "hi": "#2a3956", "head": "#7a6a3a", "tail": "#6b2a2a"}
DOOR, DOOR_HI = "#ffd27a", "#fff3c4"
GLASS, GLINT = "#1c2740", "#58c7f3"
MANIFEST = {
    "scale": 6,
    "phases": {
        "day":    {"mul": [1, 1, 1],          "tint": "#000000", "k": 0},
        "golden": {"mul": [1, 0.93, 0.82],    "tint": "#ffb060", "k": 0.12},
        "dusk":   {"mul": [0.72, 0.66, 0.86], "tint": "#3a2a66", "k": 0.25},
        "night":  {"mul": [0.42, 0.46, 0.68], "tint": "#0b1030", "k": 0.30},
        "dawn":   {"mul": [0.80, 0.74, 0.88], "tint": "#c98aa0", "k": 0.15},
    },
    "glow": [LIT["win"], LIT["hi"], GOLD, RED, GREEN, BLUE, DOOR, DOOR_HI],
    "swap": {
        WIN: {"day": "#5b7fa8", "golden": "#ffd08a"},
        LAMP: {"day": "#e8ecf2", "golden": "#e8ecf2"},
        BAYLIGHT: {"day": "#aab3c2", "golden": "#aab3c2"},
    },
}


def tone(h, f):
    return "#%02x%02x%02x" % tuple(max(0, min(255, round(int(h[i:i + 2], 16) * f))) for i in (1, 3, 5))


class Cv:
    """A tiny pixel canvas; colors are '#rrggbb' strings, None is transparent."""

    def __init__(s, w, h):
        s.w, s.h = w, h
        s.p = [[None] * w for _ in range(h)]

    def px(s, x, y, c, only=None):
        x, y = int(x), int(y)
        if 0 <= x < s.w and 0 <= y < s.h and (only is None or s.p[y][x] in only):
            s.p[y][x] = c

    def get(s, x, y):
        return s.p[y][x] if 0 <= x < s.w and 0 <= y < s.h else None

    def rect(s, x, y, w, h, c, only=None):
        for yy in range(y, y + h):
            for xx in range(x, x + w):
                s.px(xx, yy, c, only)

    def ell(s, cx, cy, rx, ry, c, only=None):
        for y in range(int(cy - ry) - 1, int(cy + ry) + 2):
            for x in range(int(cx - rx) - 1, int(cx + rx) + 2):
                if ((x + .5 - cx) / rx) ** 2 + ((y + .5 - cy) / ry) ** 2 <= 1:
                    s.px(x, y, c, only)

    def poly(s, pts, c, only=None):
        ys = [p[1] for p in pts]
        for y in range(int(min(ys)), int(max(ys)) + 1):
            yc, xs = y + .5, []
            for i in range(len(pts)):
                (x1, y1), (x2, y2) = pts[i], pts[(i + 1) % len(pts)]
                if (y1 <= yc < y2) or (y2 <= yc < y1):
                    xs.append(x1 + (yc - y1) * (x2 - x1) / (y2 - y1))
            xs.sort()
            for a, b in zip(xs[::2], xs[1::2]):
                for x in range(int(math.floor(a + .5)), int(math.floor(b + .5))):
                    s.px(x, y, c, only)

    def line(s, x0, y0, x1, y1, c):
        n = max(abs(x1 - x0), abs(y1 - y0), 1)
        for i in range(n + 1):
            s.px(round(x0 + (x1 - x0) * i / n), round(y0 + (y1 - y0) * i / n), c)

    def outline(s, c=O, skip=()):
        add = [(x, y) for y in range(s.h) for x in range(s.w) if s.p[y][x] is None and any(
            (n := s.get(x + dx, y + dy)) is not None and n not in skip for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)))]
        for x, y in add:
            s.p[y][x] = c
        return s

    def stamp(s, x0, y0, rows, pal):
        for j, r in enumerate(rows):
            for i, ch in enumerate(r):
                if ch in pal:
                    s.px(x0 + i, y0 + j, pal[ch])

    def blit(s, o, x0, y0):
        for y in range(o.h):
            for x in range(o.w):
                if o.p[y][x] is not None:
                    s.px(x0 + x, y0 + y, o.p[y][x])

    def top(s, x):
        return next((y for y in range(s.h) if s.p[y][x] is not None), None)

    def bottom(s, x):
        return next((y for y in range(s.h - 1, -1, -1) if s.p[y][x] is not None), None)


def save(name, art, phased=False, flip=False, trim=False):
    """art: a Cv, or [(frame name, Cv)] for a sheet. trim crops all frames to their shared bounding box."""
    frames = [n for n, _ in art] if isinstance(art, list) else None
    cvs = [c for _, c in art] if frames else [art]
    x0, y0, x1, y1 = 0, 0, cvs[0].w, cvs[0].h
    if trim:
        pts = [(x, y) for c in cvs for y in range(c.h) for x in range(c.w) if c.p[y][x]]
        x0, y0 = min(p[0] for p in pts), min(p[1] for p in pts)
        x1, y1 = max(p[0] for p in pts) + 1, max(p[1] for p in pts) + 1
    w, h = x1 - x0, y1 - y0
    im = Image.new("RGBA", (w * len(cvs), h), (0, 0, 0, 0))
    for i, c in enumerate(cvs):
        for y in range(h):
            for x in range(w):
                col = c.p[y0 + y][x0 + x]
                if col:
                    im.putpixel((i * w + x, y), tuple(int(col[k:k + 2], 16) for k in (1, 3, 5)) + (255,))
    im.save(ASSETS / f"{name}.png")
    SHEETS[name] = {"file": f"{name}.png", "w": w, "h": h, **({"frames": frames} if frames else {}),
                    **({"phased": True} if phased else {}), **({"flip": True} if flip else {})}


STATES = ("dark", "lit", "open")


# ---------------------------------------------------------------- trains (nose at the right edge)

def emu(body, stripe, state, nose, bellows=False, panto=False):
    """Two-car set: BART (slope = classic slant cab, mask = new black cab) and Muni LRV (flat, bellows, pantograph)."""
    L, (B, BH, BL), T = OFF if state == "dark" else LIT, body, 4
    c = Cv(112, 27)
    R = lambda x, y, w, h, col, only=None: c.rect(x, y + T, w, h, col, only)
    for x0, front in ((2, False), (57, True)):
        x1 = x0 + 51
        tip = {"slope": [(x1 - 13, 4), (x1 - 2, 11), (x1, 14)], "mask": [(x1 - 5, 4), (x1 - 1, 8), (x1, 12)],
               "flat": [(x1 - 2, 4), (x1, 6)]}[nose] if front else [(x1, 4)]
        c.poly([(x0, 4 + T)] + [(x, y + T) for x, y in tip] + [(x1, 17 + T), (x0, 17 + T)], B)
        slope = front and nose == "slope"
        R(x0 + 1, 4, 49, 1, BH, {B})
        R(x0, 15, 51, 2, BL, {B})
        for ax in ((5, 22) if slope else (6, 28)):
            R(x0 + ax, 2, 12, 2, "#9aa4b5")
            R(x0 + ax + 1, 2, 10, 1, "#c3cad6")
        wins = (4, 10, 16, 31) if slope else (4, 10, 16, 31, 37) if front else (4, 10, 16, 31, 37, 43)
        R(x0 + 3, 6, wins[-1] + 3, 6, GLASS)
        for wx in wins:
            R(x0 + wx, 7, 5, 4, L["win"])
            R(x0 + wx, 7, 5, 1, L["hi"])
        dx = x0 + 22
        if state == "open":
            R(dx, 6, 8, 10, DOOR)
            R(dx, 6, 8, 1, DOOR_HI)
            R(dx + 3, 10, 2, 6, "#a35b2a")
        else:
            R(dx, 6, 8, 10, B)
            R(dx + 1, 7, 3, 4, L["win"])
            R(dx + 5, 7, 2, 4, L["win"])
            R(dx + 4, 6, 1, 10, "#9aa4b5")
        R(x0, 13, 51, 1, stripe[0], {B})
        R(x0, 14, 51, 1, stripe[1], {B})
        if front:
            if nose == "slope":
                c.poly([(x1 - 13, 6 + T), (x1 - 11, 6 + T), (x1 - 6, 10 + T), (x1 - 6, 12 + T), (x1 - 13, 12 + T)], GLASS)
                R(x1 - 12, 7, 2, 1, GLINT)
            elif nose == "mask":
                R(x1 - 9, 4, 10, 9, "#1c2233", {B, BH})
                R(x1 - 7, 6, 4, 5, "#33415f")
                R(x1 - 6, 7, 2, 1, GLINT)
            else:
                R(x1 - 6, 6, 4, 6, GLASS)
                R(x1 - 5, 7, 2, 1, GLINT)
            R(x1 - 2, 13, 2, 2, L["head"])
        else:
            R(x0, 13, 1, 2, L["tail"])
        R(x0 + 2, 17, 47, 1, "#3a4258")
        for bx in (9, 15, 36, 42):
            c.ell(x0 + bx, 19.6 + T, 2.3, 2.3, "#59627c")
            c.px(x0 + bx - 1, 19 + T, "#aab3c7")
    if bellows:
        R(53, 5, 4, 12, "#3a4258")
        R(54, 5, 1, 12, "#59627c")
        R(56, 5, 1, 12, "#59627c")
    else:
        R(53, 13, 4, 1, "#3a4258")
    c.outline()
    if panto:                                                          # drawn after the outline: thin wire, not a blob
        c.line(68, 4, 73, 1, "#8e96aa")
        c.line(78, 4, 73, 1, "#8e96aa")
        c.rect(69, 0, 9, 1, "#c3cad6")
    return c


def cablecar(state):
    """Powell car: enclosed rear saloon, open front section with posts and benches, clerestory roof."""
    L = OFF if state == "dark" else LIT
    c, R = Cv(62, 23), None
    R = c.rect
    R(10, 1, 40, 2, "#d9c79c"); R(12, 1, 36, 1, "#f3e3c0")            # clerestory
    R(3, 3, 54, 3, "#7a5a33"); R(3, 3, 54, 1, "#a07a48")              # roof
    R(5, 6, 50, 6, "#f3e3c0"); R(5, 6, 50, 1, "#fff6dc")              # cream upper band
    R(5, 12, 50, 5, "#9c2b2e"); R(5, 12, 50, 1, "#c2413f"); R(5, 16, 50, 1, "#6f1d22")
    for wx in (12, 18, 24):                                            # saloon windows
        R(wx, 7, 4, 4, L["win"]); R(wx, 7, 4, 1, L["hi"])
    if state == "open":                                                # rear door
        R(6, 7, 4, 10, DOOR); R(6, 7, 4, 1, DOOR_HI)
    else:
        R(6, 7, 4, 10, "#8a2529"); R(7, 8, 2, 3, L["win"])
    R(31, 7, 23, 5, L["win"] if state != "dark" else "#33283a")        # open section
    R(31, 7, 23, 1, L["hi"] if state != "dark" else "#33283a")
    R(33, 10, 19, 2, "#7a5a33"); R(33, 10, 19, 1, "#a07a48")           # bench backs
    for post in (30, 36, 42, 48, 54):
        R(post, 6, 1, 11, "#6f1d22")
    R(4, 13, 52, 1, "#f2c14e")                                         # gold pinstripe
    R(2, 17, 56, 1, "#3a4258"); R(1, 18, 3, 1, "#3a4258"); R(56, 18, 3, 1, "#3a4258")
    for bx in (12, 18, 42, 48):
        c.ell(bx, 19.8, 2.1, 2.1, "#59627c"); c.px(bx - 1, 19, "#aab3c7")
    R(57, 9, 2, 2, L["head"]); R(29, 0, 3, 1, "#f2c14e")               # headlamp, roof bell
    return c.outline()


def pcc(state):
    """F-line PCC streamliner: green and cream, red belt rail, cream wing at the nose, trolley pole."""
    L = OFF if state == "dark" else LIT
    c = Cv(86, 26)
    G, GD, U, UD = "#2f8f5b", "#1f6a41", "#f6ecd0", "#d9cba6"
    c.ell(11.5, 13, 9, 7.5, U); c.ell(74.5, 13, 9.5, 7.5, U); c.rect(11, 6, 64, 14, U)
    c.ell(16, 6.5, 10, 3.2, "#9fb3a6"); c.ell(70, 6.5, 10, 3.2, "#9fb3a6"); c.rect(16, 3, 54, 4, "#9fb3a6"); c.rect(18, 3, 50, 1, "#c6d4c9")
    for y in range(13, 21):
        for x in range(86):
            if c.get(x, y) == U:
                c.px(x, y, G if y < 18 else GD)
    c.rect(4, 12, 78, 1, "#d9423a")
    c.poly([(60, 13), (84, 13), (84, 15), (74, 18), (66, 15)], U)
    c.rect(9, 7, 60, 5, "#22304a")
    for wx in list(range(10, 34, 6)) + list(range(44, 62, 6)):
        c.rect(wx, 8, 5, 4, L["win"]); c.rect(wx, 8, 5, 1, L["hi"])
    for dx in (35, 64):
        if state == "open":
            c.rect(dx, 7, 8, 12, DOOR); c.rect(dx, 7, 8, 1, DOOR_HI)
        else:
            c.rect(dx, 7, 8, 12, UD); c.rect(dx + 1, 8, 2, 5, L["win"]); c.rect(dx + 5, 8, 2, 5, L["win"])
            c.rect(dx + 4, 7, 1, 12, "#8d8468"); c.rect(dx, 13, 8, 6, GD)
    c.poly([(74, 8), (79, 8), (82, 12), (74, 12)], "#22304a"); c.rect(75, 9, 2, 1, "#7fd8f5")
    c.rect(3, 8, 3, 4, "#22304a")
    c.ell(83, 15.5, 1.5, 1.5, L["head"])
    c.rect(80, 19, 5, 1, "#c8d0de"); c.rect(1, 19, 4, 1, "#c8d0de")
    c.rect(8, 20, 68, 1, "#2a3040")
    for bx in (16, 23, 62, 69):
        c.ell(bx + .5, 21.5, 2.5, 2.5, "#4a5268"); c.px(bx, 21, "#aab3c7")
    c.line(34, 3, 8, 0, "#4a5268"); c.rect(6, 0, 3, 1, "#8e96aa"); c.rect(33, 2, 3, 1, "#4a5268")
    c.rect(44, 1, 8, 2, "#7d9186")
    return c.outline()


def trains():
    fleet = {
        "bart-classic": lambda s: emu(("#cdd3dd", "#eef1f6", "#a9b2c2"), ("#2f7de1", "#1f5fbf"), s, "slope"),
        "bart-new": lambda s: emu(("#f4f6fa", "#ffffff", "#cfd6e2"), ("#2f7de1", "#35c2a0"), s, "mask"),
        "cablecar": cablecar,
        "fline": pcc,
        "muni-red": lambda s: emu(("#c9ced8", "#e6e9ef", "#a2aaba"), ("#e2463f", "#b8332e"), s, "flat", True, True),
        "muni-orange": lambda s: emu(("#c9ced8", "#e6e9ef", "#a2aaba"), ("#f08a2e", "#c96a1c"), s, "flat", True, True),
    }
    for name, fn in fleet.items():
        save(name, [(s, fn(s)) for s in STATES], phased=True, flip=True, trim=True)


# ---------------------------------------------------------------- effects and characters

def balloons():
    a = Cv(13, 13)
    a.rect(2, 1, 9, 9, "#ffffff")
    for x, y in ((2, 1), (10, 1), (2, 9), (10, 9)):
        a.px(x, y, None)
    a.rect(6, 3, 1, 4, "#e2463f"); a.px(6, 8, "#e2463f")
    a.px(4, 10, "#ffffff"); a.px(5, 10, "#ffffff"); a.px(4, 11, "#ffffff")
    a.outline()
    p = Cv(13, 13)
    p.rect(3, 5, 7, 6, "#f2c14e"); p.rect(3, 5, 7, 1, "#fff3c4"); p.rect(3, 10, 7, 1, "#c9952f")
    p.rect(6, 5, 1, 6, "#b5392f"); p.rect(3, 7, 7, 1, "#b5392f")
    p.px(5, 4, "#b5392f"); p.px(7, 4, "#b5392f")
    p.outline()
    for x, y in ((1, 2), (11, 3), (6, 1), (0, 8), (12, 9)):
        p.px(x, y, "#fff7d6")
    save("balloon", [("alert", a), ("parcel", p)])


def signals():
    def sig(state):
        c = Cv(5, 21)
        if state == "glow":
            c.rect(1, 2, 3, 3, "#ff9a8a"); c.px(2, 3, "#ffe1dc"); c.px(1, 0, "#ff9a8a"); c.px(3, 0, "#ff9a8a")
            return c
        c.rect(2, 10, 1, 10, "#59627c"); c.rect(1, 20, 3, 1, "#3a4258")
        c.rect(0, 1, 5, 9, O)
        c.rect(1, 2, 3, 3, RED if state == "red" else "#5a2420")
        c.rect(1, 6, 3, 3, GREEN if state == "green" else "#2c5a3a")
        return c
    save("signal", [(s, sig(s)) for s in ("green", "red", "glow")])


COCO_PAL = {"k": "#22344a", "K": "#35506e", "y": "#f2c14e", "d": "#4a2f18", "b": "#a8743c", "l": "#c9965a",
            "w": "#f6efe2", "g": "#7bd05a", "n": O, "p": "#e79aa0", "r": "#e2463f", "R": "#b5392f", "s": "#8d8468"}
COCO_SIT = [
    "..d..KKKK..d..",
    ".dbdkkyykkdbd.",
    ".bbkkkkkkkkbb.",
    ".bbgnbbbbngbb.",
    ".lbbbwppwbbbl.",
    ".llbwwwwwwbll.",
    "..lwwwwwwwwl..",
    "..bwwwwwwwwb.d",
    "..bdbwwwwbdbdb",
    "..bbbwwwwbbbbd",
    "..bdbbwwbbdbd.",
    "..wwbbwwbbww..",
]
COCO_FLAG = [r + "....." for r in COCO_SIT]
for _y, _row in enumerate(["sRrrr", "srrrr", "srrrR", "s....", "s....", "s....", "w...."]):
    COCO_FLAG[_y] = COCO_FLAG[_y][:14] + _row
COCO_NAP = [
    "..............",
    "..............",
    "..............",
    "..............",
    "..d..KKKK..d..",
    ".dbdkkyykkdbd.",
    ".bbkkkkkkkkbb.",
    ".bnnbbbbbbnnb.",
    "lbbbbwppwbbbbd",
    "lbdbwwwwwwbdbb",
    "bbbdbbbbbbdbbd",
    ".bwwbbbbbbwwb.",
]


def coconut():
    def cat(rows):
        c = Cv(21, 14)
        c.stamp(1, 1, rows, COCO_PAL)
        return c.outline()
    save("coconut", [("nap", cat(COCO_NAP)), ("sit", cat(COCO_SIT)), ("flag", cat(COCO_FLAG))], trim=True)


def dispatcher():
    c = Cv(9, 8)
    c.stamp(0, 0, ["..hhhhh..", ".hhhhhhh.", ".hhhssss.", ".hsnssns.", "..sssss..", "...sss...", ".kkkkkkk.", "kkkukkkkk"],
            {"h": "#2a1f1a", "s": "#e8b890", "n": O, "k": "#1b1b22", "u": "#2f7de1"})
    save("dispatcher", c)


def clocks():
    def hand(i, length):
        c, a = Cv(13, 13), math.tau * i / 12
        c.line(6, 6, round(6 + length * math.sin(a)), round(6 - length * math.cos(a)), O)
        return c
    save("clock-h", [(str(i), hand(i, 3)) for i in range(12)])
    save("clock-m", [(str(i), hand(i, 5)) for i in range(12)])


def sky_bodies():
    s = Cv(15, 15)
    s.ell(7.5, 7.5, 7.5, 7.5, "#ffd95e"); s.ell(7.5, 7.5, 6, 6, "#fff1b8"); s.ell(6.5, 6.5, 3, 3, "#fffbe6")
    save("sun", s)

    def moon(k):
        c, th = Cv(11, 11), math.tau * k / 8
        for y in range(11):
            for x in range(11):
                u, v = (x + .5 - 5.5) / 5.5, (y + .5 - 5.5) / 5.5
                if u * u + v * v > 1:
                    continue
                edge = math.cos(th) * math.sqrt(1 - v * v)          # terminator; waxing lights the right side
                lit = k != 0 and (u > edge if k <= 4 else u < -edge)
                c.px(x, y, "#f4f1e0" if lit else "#2c3760")
        for x, y in ((6, 3), (4, 6), (7, 7)):
            c.px(x, y, "#d9d5c0", {"#f4f1e0"})
        return c
    save("moon", [(str(k), moon(k)) for k in range(8)])
    r, st = random.Random(2), Cv(256, 40)
    for _ in range(70):
        y = min(r.randrange(36), r.randrange(36))
        st.px(r.randrange(256), y, "#ffffff" if r.random() < .2 else "#cfd6ff" if r.random() < .6 else "#8f9bd0")
    save("stars", st)


def weather():
    def cloud(seed):
        r, c, x = random.Random(seed), Cv(46, 12), 7
        while x < 40:
            rx = r.randrange(5, 9)
            c.ell(x, 9 - r.randrange(0, 3), rx, r.randrange(4, 7), "#f4f7fb")
            x += rx
        c.rect(0, 10, 46, 2, None)
        for x in range(46):
            if c.bottom(x) is not None:
                c.px(x, c.bottom(x), "#cdd8e6")
        return c
    save("cloud", [(n, cloud(s)) for n, s in (("a", 4), ("b", 9), ("c", 21))], phased=True)

    W = 192
    r, f = random.Random(5), Cv(W, 32)
    f.rect(0, 11, W, 21, "#e3e9f1")
    x = 0
    while x < W:
        rx, ry, cy = r.randrange(7, 15), r.randrange(4, 9), 11 + r.randrange(-1, 3)
        for dx in (-W, 0, W):
            f.ell(x + dx, cy, rx, ry, "#e3e9f1")
        x += rx
    for x in range(W):
        f.px(x, f.top(x), "#f7f9fc"); f.px(x, f.top(x) + 1, "#f7f9fc")
    for _ in range(16):
        x, y = r.randrange(W), r.randrange(15, 31)
        for i in range(r.randrange(8, 24)):
            f.px((x + i) % W, y, "#d2dbe7")
    save("fog", f, phased=True)

    r, lc = random.Random(8), Cv(W, 14)
    lc.rect(0, 0, W, 6, "#c3cbd8")
    x = 0
    while x < W:
        rx = r.randrange(8, 16)
        for dx in (-W, 0, W):
            lc.ell(x + dx, 5 + r.randrange(0, 2), rx, r.randrange(3, 8), "#c3cbd8")
        x += rx
    for x in range(W):
        lc.px(x, lc.bottom(x), "#a3adbf"); lc.px(x, lc.bottom(x) - 1, "#b3bccb")
    save("lowcloud", lc, phased=True)

    def rain(sx, sy):
        r, c = random.Random(3), Cv(128, 64)
        for _ in range(80):
            x, y = r.randrange(128), r.randrange(64)
            for i in range(4):
                c.px((x - i // 2 + sx) % 128, (y + i + sy) % 64, "#b8cbe6")
        return c
    save("rain", [("a", rain(0, 0)), ("b", rain(-6, 13))])

    def firework(col, hi, big):
        c = Cv(31, 31)
        for k in range(12 if big else 8):
            a = math.tau * k / (12 if big else 8)
            for d in (range(5, 15) if big else range(1, 6)):
                if not big or d % 3 != 1:
                    c.px(round(15 + d * math.sin(a)), round(15 - d * math.cos(a)), hi if (d >= 12 if big else d < 3) else col)
            if big:
                b = a + math.tau / 24
                c.px(round(15 + 4 * math.sin(b)), round(15 - 4 * math.cos(b)), col)
                c.px(round(15 + 9 * math.sin(b)), round(15 - 9 * math.cos(b)), hi)
        if not big:
            c.rect(14, 14, 3, 3, hi)
        return c
    cols = (("red", RED, "#ffc9c2"), ("gold", GOLD, "#fff7d6"), ("blue", BLUE, "#dff1ff"))
    save("firework", [(f"{n}-{ab}", firework(c, h, ab == "b")) for n, c, h in cols for ab in "ab"])


# ---------------------------------------------------------------- far scenery (behind the elevated line)

WATER, WATER_HI = "#4477a8", "#6d9bc6"


def water(c, y, h, r):
    c.rect(0, y, c.w, h, WATER)
    for _ in range(c.w // 6):
        c.rect(r.randrange(c.w - 4), y + r.randrange(h), r.randrange(2, 5), 1, WATER_HI)


def skyline():
    r, c, x = random.Random(11), Cv(256, 28), 0
    while x < 256:
        w = r.randrange(10, 24)
        if 256 - x - w < 9:
            w = 256 - x
        h, wall = r.randrange(8, 25), r.choice(["#7f93b5", "#6f84a8", "#8ea1c0", "#64799d"])
        c.rect(x, 28 - h, w, h, wall); c.rect(x, 28 - h, 1, h, tone(wall, 1.12)); c.rect(x + w - 1, 28 - h, 1, h, tone(wall, .85))
        c.rect(x, 28 - h, w, 1, tone(wall, 1.12))
        for wy in range(28 - h + 2, 27, 3):
            for wx in range(x + 2, x + w - 2, 3):
                q = r.random()
                if q < .55:
                    c.px(wx, wy, WIN if q < .3 else tone(wall, .72))
        if r.random() < .35:
            c.rect(x + w // 2, 28 - h - 3, 1, 3, tone(wall, .8))
        elif r.random() < .4:
            c.rect(x + 2, 28 - h - 2, w - 4, 2, tone(wall, .92))
        x += w
    save("skyline-tile", c, phased=True)


def goldengate():
    r, c = random.Random(1), Cv(200, 36)
    RD, RH, RS = "#c5452f", "#e0624a", "#9c3324"
    water(c, 31, 5, r)
    c.poly([(0, 31), (0, 11), (8, 9), (20, 15), (30, 23), (40, 31)], "#5f7d58")
    c.poly([(0, 31), (0, 20), (10, 22), (22, 27), (30, 31)], "#4f6b4a")
    c.poly([(182, 31), (190, 26), (200, 24), (200, 31)], "#6b8560")
    t1, t2, mid = 56, 142, 100
    for x in range(12, 190):                                         # main cable, then suspenders down to the deck
        if x < t1:
            y = 2 + 22 * ((t1 + 1 - x) / (t1 - 11)) ** 1.25
        elif x > t2 + 3:
            y = 2 + 22 * ((x - t2 - 2) / (188 - t2 - 2)) ** 1.25
        else:
            y = 23 - 21 * ((x - mid - 1.5) / (mid - t1 - .5)) ** 2
        y = max(2, round(y))
        if x % 5 == 0 and y < 24:
            c.rect(x, y + 1, 1, 24 - y, "#d98a78")
        c.px(x, y, RD); c.px(x, min(y + 1, 24), RD)
    c.rect(10, 25, 180, 2, RS); c.rect(10, 25, 180, 1, RD)
    for tx in (t1, t2):
        c.rect(tx, 1, 4, 30, RD); c.rect(tx, 1, 1, 30, RH); c.rect(tx + 3, 1, 1, 30, RS)
        for by in (4, 10, 16, 21):
            c.rect(tx, by, 4, 1, RS)
        c.rect(tx - 1, 0, 6, 1, RH); c.rect(tx - 1, 30, 6, 1, "#8d8468")
    save("goldengate", c, phased=True)

    s = Cv(36, 10)
    water(s, 5, 5, r)
    s.rect(4, 4, 28, 2, "#8a6b4a"); s.rect(4, 4, 28, 1, "#a8875f")
    for px_ in (6, 17, 29):
        s.rect(px_, 6, 1, 3, "#5c4630")
    for x, up in ((7, 1), (15, 2), (23, 1)):
        s.rect(x, 2, 5, 2, "#6b4a35"); s.rect(x + 4, 2 - up, 2, up + 1, "#7d5a42"); s.px(x + 5, 2 - up, "#4a3224"); s.px(x - 1, 3, "#6b4a35")
    save("sealions", s, phased=True)


def baybridge():
    r, c = random.Random(6), Cv(200, 34)
    T, TH, TS = "#8b94a6", "#aab3c2", "#6d7488"
    water(c, 29, 5, r)
    c.poly([(176, 29), (182, 20), (192, 16), (200, 18), (200, 29)], "#5f7d58"); c.poly([(180, 29), (188, 23), (200, 22), (200, 29)], "#4f6b4a")
    c.rect(0, 22, 8, 7, "#9aa2b5"); c.rect(0, 22, 8, 1, "#c5cbd8")
    towers, anchor = (30, 74, 118, 162), 96
    pts = [(6, 22)] + [(t + 1, 3) for t in towers[:2]] + [(anchor, 21)] + [(t + 1, 3) for t in towers[2:]] + [(178, 22)]

    def cable(x):
        for (xa, ya), (xb, yb) in zip(pts, pts[1:]):
            if xa <= x <= xb:
                if ya == yb:                                         # tower to tower: parabola sagging to the deck
                    m, hw = (xa + xb) / 2, (xb - xa) / 2
                    return 20 - 17 * ((x - m) / hw) ** 2
                t = (x - xa) / (xb - xa)
                return ya + (yb - ya) * (t ** 1.3 if yb > ya else 1 - (1 - t) ** 1.3)
        return None
    for x in range(6, 179):
        y = round(cable(x))
        if x % 4 == 0 and y < 21:
            c.rect(x, y + 1, 1, 21 - y, BAYLIGHT)
        c.px(x, y, T)
    c.rect(4, 22, 176, 1, TH); c.rect(4, 23, 176, 1, TS); c.rect(4, 24, 176, 1, T)
    for tx in towers:
        c.rect(tx, 2, 3, 27, T); c.rect(tx, 2, 1, 27, TH)
        for by in range(5, 21, 4):
            c.px(tx + 1, by, TS)
    c.rect(anchor - 2, 19, 5, 10, "#9aa2b5"); c.rect(anchor - 2, 19, 1, 10, "#c5cbd8")
    save("baybridge", c, phased=True)


def towers():
    c, wall = Cv(23, 40), "#d7dbe2"                                   # Transamerica Pyramid
    c.rect(11, 0, 1, 6, "#aab2c0")
    for y in range(6, 40):
        hw = .5 + (y - 6) * 10 / 34
        x0, x1 = round(11.5 - hw), round(11.5 + hw)
        c.rect(x0, y, x1 - x0, 1, wall if y % 2 else "#a7b1c2")
        c.px(x1 - 1, y, "#8f9bb0")
        if 14 <= y <= 23:
            c.px(x0 - 1, y, "#c3c9d4"); c.px(x1, y, "#9aa6ba")
    for x, y in ((9, 21), (13, 27), (8, 31), (15, 33), (11, 35), (6, 37), (17, 37)):
        c.px(x, y, WIN)
    save("transamerica", c, phased=True)

    c, G, GH, GS = Cv(16, 41), "#8fb7d6", "#b9d8ec", "#6a94b8"        # Salesforce Tower
    for y, w in enumerate((4, 6, 8, 10, 10)):
        c.rect(8 - w // 2, y, w, 1, WIN if y < 4 else GH)
    c.rect(2, 5, 12, 36, G); c.rect(2, 5, 3, 36, GH); c.rect(11, 5, 3, 36, GS)
    for y in range(7, 41, 3):
        c.rect(2, y, 12, 1, "#7ea8c9")
    for x, y in ((6, 12), (9, 18), (5, 24), (8, 30), (10, 35)):
        c.px(x, y, WIN)
    save("salesforce", c, phased=True)

    r, c = random.Random(4), Cv(64, 32)                               # Coit Tower on Telegraph Hill
    c.poly([(0, 32), (6, 24), (20, 17), (33, 15), (46, 18), (58, 26), (64, 32)], "#5b7f52")
    for _ in range(9):
        x = r.randrange(6, 56)
        c.ell(x, c.top(x) + 4 + r.randrange(0, 4), 4, 2.5, "#466b45", {"#5b7f52"})
    for x in (10, 18, 44, 51, 25):
        y = c.top(x) + 3
        c.rect(x, y, 3, 2, "#ece6d6"); c.rect(x, y - 1, 3, 1, "#b5654a"); c.px(x + 1, y + 1, WIN)
    c.rect(30, 3, 6, 13, "#ece6d6"); c.rect(31, 3, 1, 13, "#f8f4ea"); c.rect(33, 4, 1, 12, "#d2cab6"); c.rect(35, 3, 1, 13, "#bdb6a2")
    c.rect(29, 2, 8, 1, "#f8f4ea"); c.rect(30, 4, 6, 2, "#ece6d6")
    for x in (31, 33):
        c.px(x, 5, "#8d8468")
    save("coit", c, phased=True)

    c = Cv(48, 40)                                                    # Sutro Tower on its hill
    c.poly([(0, 40), (8, 31), (20, 27), (32, 28), (42, 33), (48, 40)], "#6b7f5a"); c.poly([(0, 40), (12, 34), (30, 33), (48, 40)], "#586b4b")
    band = lambda y: "#d2553f" if (y // 3) % 2 == 0 else "#eef1f6"
    for (xa, ya, xb, yb) in ((18, 27, 22, 15), (30, 27, 26, 15), (22, 15, 20, 6), (26, 15, 28, 6)):
        n = abs(yb - ya)
        for i in range(n + 1):
            x, y = round(xa + (xb - xa) * i / n), round(ya + (yb - ya) * i / n)
            c.px(x, y, band(y)); c.px(x + 1, y, band(y))
    for x0, y, w in ((19, 6, 12), (21, 10, 8), (22, 15, 6), (20, 21, 10)):
        c.rect(x0, y, w, 1, "#eef1f6")
    for x, y0 in ((20, 2), (24, 0), (28, 2)):
        for y in range(y0, 6):
            c.px(x, y, band(y + 1))
    save("sutro", c, phased=True)

    c = Cv(46, 22)                                                    # six jets in a delta
    for x, y in ((36, 10), (28, 6), (28, 14), (20, 2), (20, 10), (20, 18)):
        c.rect(x - 12, y, 12, 1, "#e6ebf2"); c.rect(x - 16, y, 4, 1, "#c6d0de")
        c.rect(x, y, 5, 1, "#22407a"); c.px(x + 5, y, "#f2c14e"); c.px(x + 1, y - 1, "#22407a"); c.px(x + 1, y + 1, "#22407a"); c.px(x, y - 1, "#f2c14e")
    save("jets", c)


# ---------------------------------------------------------------- near scenery

def tiles():
    c = Cv(192, 44)                                                   # viaduct: rail, deck, two piers
    c.rect(0, 0, 192, 1, "#c9cfda"); c.rect(0, 1, 192, 1, "#dfe4ee"); c.rect(0, 2, 192, 2, "#b9bfcc"); c.rect(0, 4, 192, 1, "#6d7488")
    for x in range(0, 192, 8):
        c.px(x, 0, "#8e96aa")
    for x in (30, 126):
        c.rect(x, 5, 6, 39, "#9aa2b5"); c.rect(x, 5, 2, 39, "#c5cbd8"); c.rect(x + 5, 5, 1, 39, "#7d859a")
        c.rect(x - 5, 5, 16, 2, "#aab1c2"); c.rect(x - 3, 7, 12, 1, "#8e96aa"); c.rect(x - 1, 42, 8, 2, "#8e96aa")
    save("viaduct", c, phased=True)

    c = Cv(192, 3)                                                    # street with embedded rail
    c.rect(0, 0, 192, 1, "#9aa2b5"); c.rect(0, 1, 192, 2, "#3d4258")
    for x in range(0, 192, 12):
        c.rect(x, 1, 5, 1, "#f2c14e")
    save("street", c, phased=True)

    r, c = random.Random(9), Cv(192, 6)                               # ground cross-section
    c.rect(0, 0, 192, 6, "#5a4636"); c.rect(0, 0, 192, 1, "#7a6048")
    for _ in range(70):
        c.px(r.randrange(192), r.randrange(1, 6), r.choice(["#6f5845", "#463628", "#8a7058"]))
    c.rect(40, 3, 9, 1, "#8e96aa"); c.rect(131, 2, 5, 2, "#463628")    # a pipe, a rock
    save("ground", c, phased=True)

    c = Cv(192, 32)                                                   # subway tunnel (underground: not phased)
    c.rect(0, 0, 192, 32, "#171925")
    for x in range(0, 192, 24):
        c.rect(x, 0, 1, 29, "#22263a")
    c.rect(0, 4, 192, 1, "#2c3150")
    for x in (36, 132):
        c.rect(x, 2, 4, 2, LIT["win"]); c.rect(x - 1, 4, 6, 1, "#55506a")
    c.rect(0, 29, 192, 1, "#8e96aa"); c.rect(0, 30, 192, 2, "#2a2d40")
    for x in range(0, 192, 6):
        c.px(x, 30, "#4a4f6a")
    save("tunnel", c)


TRIM = "#f6efe2"


def window(c, x, y, w, h, r):
    c.rect(x, y, w, h, WIN if r.random() < .6 else DARKWIN)


def backdrop(c, r):
    """The city further back, seen over the roofs under the viaduct."""
    c.rect(0, 0, c.w, c.h, "#7384a8")
    x = 0
    while x < c.w:
        w, h, col = r.randrange(6, 13), r.randrange(4, 15), r.choice(["#7f90b3", "#6a7ba0", "#8798ba"])
        c.rect(x, 19 - h, w, h + 20, col)
        for _ in range(w * h // 12):
            c.px(x + r.randrange(1, max(2, w - 1)), 19 - h + r.randrange(1, h), WIN if r.random() < .45 else "#5d6d92")
        x += w


def gable(c, x, w, h, wall, door, r, B=39):
    """Painted Lady: gabled roof, two-story bay window over a garage, door up a stoop."""
    top, hi, lo = B - h, tone(wall, 1.12), tone(wall, .8)
    c.rect(x, top, w, h, wall); c.rect(x, top, 1, h, hi); c.rect(x + w - 1, top, 1, h, lo)
    c.poly([(x - 1, top), (x + w / 2, top - 7), (x + w + 1, top)], "#6b5a7a")
    c.poly([(x + 2, top), (x + w / 2, top - 4), (x + w - 2, top)], hi)
    c.rect(x + w // 2 - 1, top - 2, 2, 2, DARKWIN)
    c.rect(x, top, w, 1, TRIM)
    c.rect(x + 1, top + 3, 9, h - 12, hi); c.rect(x + 1, top + 2, 9, 1, TRIM); c.rect(x + 1, top + 10, 9, 1, TRIM)
    for wy in (top + 4, top + 12):
        window(c, x + 2, wy, 7, 5, r); c.rect(x + 5, wy, 1, 5, TRIM)
        window(c, x + w - 7, wy, 4, 5, r); c.rect(x + w - 8, wy - 1, 6, 1, TRIM)
    c.rect(x + 1, B - 9, 9, 9, lo); c.rect(x + 2, B - 8, 7, 8, tone(wall, .58))
    for gy in (B - 6, B - 3):
        c.rect(x + 2, gy, 7, 1, tone(wall, .46))
    c.rect(x + w - 7, B - 11, 4, 9, door); c.px(x + w - 6, B - 10, WIN); c.px(x + w - 5, B - 10, WIN)
    c.rect(x + w - 8, B - 2, 6, 2, "#b9b2a2"); c.rect(x + w - 8, B - 2, 6, 1, "#d8d2c4")


def flat(c, x, w, h, wall, door, r, B=39):
    """Italianate flat-front: bracketed cornice, tall hooded windows."""
    top, hi, lo = B - h, tone(wall, 1.12), tone(wall, .8)
    c.rect(x, top, w, h, wall); c.rect(x, top, 1, h, hi); c.rect(x + w - 1, top, 1, h, lo)
    c.rect(x - 1, top, w + 2, 2, TRIM); c.rect(x, top + 2, w, 1, lo)
    for bx in range(x + 1, x + w - 1, 3):
        c.px(bx, top + 2, TRIM)
    for wy in range(top + 5, B - 16, 8):
        for wx in (x + 3, x + w // 2 - 1, x + w - 6):
            c.rect(wx - 1, wy - 1, 5, 1, TRIM); window(c, wx, wy, 3, 5, r); c.rect(wx - 1, wy + 5, 5, 1, lo)
    c.rect(x + 3, B - 10, 4, 10, door); c.rect(x + 2, B - 11, 6, 1, TRIM); c.px(x + 4, B - 9, WIN); c.px(x + 5, B - 9, WIN)
    window(c, x + w - 10, B - 9, 7, 5, r); c.rect(x + w - 11, B - 4, 9, 1, TRIM); c.rect(x + w - 7, B - 9, 1, 5, TRIM)
    c.rect(x, B - 1, w, 1, lo)


def shop(c, h, wall, awning, sign, door, r, bakery=False, B=39):
    """Corner shop, a whole 40 px lot: flats upstairs, striped awning over the shopfront."""
    w, top, lo = 40, B - h, tone(wall, .8)
    c.rect(0, top, w, h, wall); c.rect(0, top, 1, h, tone(wall, 1.12)); c.rect(w - 1, top, 1, h, lo)
    c.rect(0, top, w, 2, TRIM); c.rect(0, top + 2, w, 1, lo)
    for wx in (4, 13, 23, 32):
        c.rect(wx - 1, top + 5, 6, 1, TRIM); window(c, wx, top + 6, 4, 6, r); c.rect(wx - 1, top + 12, 6, 1, lo)
    c.rect(1, B - 17, 38, 3, sign[0])
    for x in range(4, 36, 2 if not bakery else 3):
        if not 17 <= x <= 22:
            c.px(x, B - 16, sign[1])
    c.rect(2, B - 10, 24, 8, WIN); c.rect(2, B - 2, 24, 2, lo); c.rect(13, B - 10, 1, 8, TRIM)
    c.rect(29, B - 11, 7, 11, door); c.rect(30, B - 10, 5, 5, WIN)
    for i in range(38):
        col = awning[(i // 3) % 2]
        for j in range(4):
            if j < 3 or i % 3 != 2:
                c.px(1 + i, B - 14 + j, tone(col, 1 - .08 * j))
    if bakery:
        c.rect(18, B - 18, 4, 5, sign[0]); c.rect(18, B - 17, 4, 3, "#d9a25a"); c.px(19, B - 16, "#a8743c"); c.px(21, B - 16, "#a8743c")
        c.rect(3, B - 5, 22, 1, "#8d8468")                             # shelf of loaves
        for x in (4, 9, 15, 20):
            c.rect(x, B - 7, 4, 2, "#d9a25a"); c.px(x + 1, B - 7, "#f1cf8e"); c.px(x + 3, B - 6, "#a8743c")
        c.rect(34, top - 4, 3, 4, "#8a4b3c"); c.px(35, top - 6, "#e6ebf2"); c.px(36, top - 8, "#e6ebf2")   # oven chimney
    else:
        for x in (4, 8, 16, 21):
            c.rect(x, B - 6, 3, 4, r.choice(["#e2463f", "#35c2a0", "#f2c14e", "#b9a6e0"]))


def lots():
    def lot(seed, fn):
        r, c = random.Random(seed), Cv(40, 39)
        backdrop(c, r)
        fn(c, r)
        return c
    plan = [
        lambda c, r: (gable(c, 0, 20, 30, "#e8a0a8", "#7a3a48", r), gable(c, 20, 20, 27, "#f2d08a", "#35506e", r)),
        lambda c, r: (flat(c, 0, 20, 34, "#9fd3c7", "#7a3a48", r), flat(c, 20, 20, 30, "#b9a6e0", "#3b2a2a", r)),
        lambda c, r: shop(c, 28, "#e6e0c8", ("#2f7de1", "#f6efe2"), ("#22344a", "#f2c14e"), "#35506e", r),
        lambda c, r: (gable(c, 0, 20, 28, "#a8c8f0", "#b5392f", r), gable(c, 20, 20, 31, "#f4b183", "#2f5d4a", r)),
        lambda c, r: (flat(c, 0, 22, 34, "#e9c7a0", "#2f5d4a", r), gable(c, 22, 18, 26, "#c9d8a0", "#7a3a48", r)),
    ]
    t = Cv(200, 39)
    for i, fn in enumerate(plan):
        t.blit(lot(30 + i, fn), i * 40, 0)
    save("rowhouses", t, phased=True)
    save("bakery", lot(40, lambda c, r: shop(c, 28, "#f1dcc0", ("#d9423a", "#f6efe2"), ("#f6efe2", "#7a5a33"), "#7a3a48", r, bakery=True)), phased=True)


def street_props():
    def tree(parrots):
        c = Cv(18, 20)
        c.rect(8, 11, 2, 9, "#5a3a22"); c.px(8, 11, "#7a5236")
        c.ell(9, 7, 7, 6.5, "#2f8a52"); c.ell(7, 5, 3.5, 3, "#4fb873"); c.ell(11.5, 10, 4, 2.5, "#226b3f", {"#2f8a52"})
        if parrots:
            for x, y in ((4, 7), (9, 3), (12, 8), (15, 1)):
                c.px(x, y, "#b7f06a"); c.px(x + 1, y, "#b7f06a"); c.px(x + 2, y - 1 if x == 15 else y, "#e2463f")
        return c
    save("tree", [("plain", tree(False)), ("parrots", tree(True))], phased=True)

    c = Cv(5, 17)
    c.rect(2, 3, 1, 13, "#3a4258"); c.rect(1, 15, 3, 2, "#3a4258"); c.rect(0, 0, 5, 1, "#3a4258"); c.rect(1, 1, 3, 2, LAMP); c.px(2, 3, "#59627c")
    save("lamp", c, phased=True)

    c = Cv(28, 13)                                                    # parked Waymo
    c.rect(2, 6, 24, 5, "#f1f3f6"); c.rect(2, 9, 24, 2, "#cdd3dd")
    c.poly([(6, 6), (9, 2), (19, 2), (23, 6)], "#f1f3f6"); c.poly([(8, 6), (10, 3), (18, 3), (21, 6)], "#22304a"); c.rect(14, 3, 1, 3, "#f1f3f6")
    c.rect(11, 0, 5, 2, "#3a4258"); c.rect(12, 0, 3, 1, "#59627c"); c.px(13, 0, GLINT)
    c.px(25, 6, "#3a4258"); c.px(2, 6, "#3a4258"); c.px(25, 8, "#dff1ff"); c.px(2, 8, "#e2463f")
    for wx in (8, 21):
        c.ell(wx, 10.5, 2.2, 2.2, "#2a2d40"); c.px(wx - 1, 10, "#8e96aa")
    save("waymo", c.outline(), phased=True, trim=True)


def ferry():
    S, SH, SD, DK = "#d9d2c0", "#efe9d9", "#b9b29d", "#8d8468"
    c = Cv(128, 39)                                                   # arcade wing; x=0 is the outer end
    c.rect(0, 0, 128, 39, S); c.rect(0, 0, 128, 1, SH); c.rect(0, 2, 128, 1, SD)
    for k in range(8):
        x = 16 * k
        c.rect(x, 3, 2, 33, SH); c.rect(x + 2, 3, 1, 33, SD); c.rect(x + 14, 3, 2, 33, SH)
        c.ell(x + 8.5, 24, 4.5, 4.5, WIN); c.rect(x + 4, 24, 9, 12, WIN)
        c.rect(x + 8, 20, 1, 16, DK); c.rect(x + 4, 24, 9, 1, DK); c.rect(x + 4, 30, 9, 1, DK); c.px(x + 8, 18, SH)
        if k >= 4:
            c.rect(x + 5, 6, 7, 8, DK); c.rect(x + 6, 7, 5, 6, WIN); c.rect(x + 8, 7, 1, 6, DK)
    c.rect(0, 16, 128, 1, SD); c.rect(0, 36, 128, 3, SD); c.rect(0, 36, 128, 1, SH)
    c.rect(1, 0, 62, 16, "#3a3f52"); c.rect(2, 0, 60, 15, "#0d0f14")   # departure board frame; the mod draws the rows
    save("ferry-wing", c, phased=True, flip=True)

    S = "#e6e0d0"
    c = Cv(17, 84)                                                    # clock tower; rises through the elevated level
    c.rect(8, 0, 1, 2, DK); c.rect(7, 2, 3, 1, SH); c.rect(6, 3, 5, 2, S); c.rect(8, 3, 1, 2, DK)
    c.rect(4, 5, 9, 2, S)
    for x in (5, 7, 9, 11):
        c.rect(x, 5, 1, 2, DK)
    c.rect(2, 7, 13, 1, SH); c.rect(0, 8, 17, 14, S); c.rect(0, 8, 1, 14, SH); c.rect(16, 8, 1, 14, SD)
    c.ell(8.5, 14.5, 7, 7, DK); c.ell(8.5, 14.5, 6, 6, LIT["hi"])
    for x, y in ((8, 9), (13, 14), (8, 19), (3, 14)):
        c.px(x, y, DK)
    c.rect(0, 22, 17, 1, SH); c.rect(0, 23, 17, 1, SD)
    c.rect(1, 24, 15, 21, S); c.rect(1, 24, 1, 21, SH); c.rect(15, 24, 1, 21, SD)
    for x in (4, 8, 12):
        c.rect(x, 32, 1, 8, DK)
    c.rect(0, 45, 17, 39, S); c.rect(0, 45, 17, 1, SH); c.rect(0, 45, 1, 39, SH); c.rect(16, 45, 1, 39, SD)
    c.rect(0, 56, 17, 1, SD)
    c.ell(8.5, 65, 5.5, 5.5, "#3b2a2a"); c.rect(3, 65, 11, 19, "#3b2a2a")
    c.rect(4, 67, 4, 17, WIN); c.rect(9, 67, 4, 17, WIN); c.rect(4, 72, 9, 1, "#3b2a2a")
    save("ferry-tower", c, phased=True)

    c = Cv(128, 26)                                                   # elevated platform canopy over a slab
    c.rect(0, 0, 128, 3, "#35506e"); c.rect(0, 0, 128, 1, "#5f86ad"); c.rect(2, 3, 126, 1, "#22344a")
    for x in (12, 42, 72, 102):
        c.rect(x, 4, 2, 18, "#35506e"); c.px(x, 4, "#5f86ad"); c.rect(x, 5, 1, 17, "#5f86ad")
        c.rect(x + 14, 4, 2, 1, LAMP)
    c.rect(50, 19, 10, 1, "#a07a48"); c.rect(51, 20, 1, 2, "#7a5a33"); c.rect(58, 20, 1, 2, "#7a5a33")
    c.rect(0, 22, 128, 4, "#d8c9a8"); c.rect(0, 22, 128, 1, "#f3e7c8"); c.rect(0, 23, 128, 1, "#f2c14e"); c.rect(0, 25, 128, 1, "#b9ad90")
    save("canopy", c, phased=True, flip=True)

    T, TL, TV = "#e9e2cf", "#cfc7b0", "#dcd4bd"
    c = Cv(136, 29)                                                   # tiled subway station (underground: not phased)
    c.rect(0, 0, 136, 29, T)
    for y in range(3, 24, 4):
        c.rect(0, y, 136, 1, TL)
    for x in range(0, 136, 6):
        c.rect(x, 2, 1, 22, TV)
    c.rect(0, 0, 136, 2, "#3a3f58")
    for x in range(10, 136, 24):
        c.rect(x, 1, 6, 1, LIT["win"])
    c.rect(0, 8, 136, 3, "#2f7de1"); c.rect(0, 8, 136, 1, "#5a9bf0")
    for x in (22, 58, 94, 130):
        c.rect(x, 2, 3, 22, "#b9bfcc"); c.rect(x, 2, 1, 22, "#dfe4ee")
    c.rect(34, 12, 9, 8, "#f6efe2"); c.rect(34, 12, 9, 1, "#3a3f58")   # system map
    c.rect(35, 15, 7, 1, "#e2463f"); c.rect(35, 17, 7, 1, "#2f7de1"); c.px(38, 14, "#f08a2e"); c.px(38, 16, "#f08a2e"); c.px(38, 18, "#f08a2e")
    c.rect(68, 20, 12, 1, "#a07a48"); c.rect(69, 21, 1, 3, "#59627c"); c.rect(78, 21, 1, 3, "#59627c")
    c.rect(2, 3, 8, 3, "#1f7a3f"); c.px(4, 4, "#ffffff"); c.px(5, 4, "#ffffff"); c.px(7, 4, "#ffffff")       # exit sign
    c.rect(0, 24, 136, 5, "#b9bfcc"); c.rect(0, 24, 136, 1, "#dfe4ee"); c.rect(0, 25, 136, 1, "#f2c14e"); c.rect(0, 28, 136, 1, "#8e96aa")
    c.rect(0, 0, 2, 29, "#3a3f58")
    save("subway-wing", c, flip=True)


def yards():
    c = Cv(120, 26)                                                   # elevated tail-track shed
    c.rect(0, 0, 120, 3, "#59627c"); c.rect(0, 0, 120, 1, "#8e96aa")
    for x in range(2, 120, 4):
        c.rect(x, 1, 1, 2, "#4a5268")
    for x in (4, 58, 112):
        c.rect(x, 3, 2, 23, "#59627c"); c.rect(x, 3, 1, 23, "#8e96aa")
    c.rect(0, 15, 3, 11, "#e2463f"); c.rect(0, 18, 3, 2, "#f6efe2"); c.rect(0, 15, 3, 1, "#ff8a7a")
    save("shed", c, phased=True, flip=True)

    c = Cv(22, 24)                                                    # signal cabin (the dispatcher sits in the window)
    c.rect(0, 2, 22, 2, "#8f3b3b"); c.rect(2, 0, 18, 2, "#a8493f"); c.rect(2, 0, 18, 1, "#c96a5a")
    c.rect(1, 4, 20, 10, "#e6dcc0"); c.rect(1, 4, 1, 10, "#f6efe2"); c.rect(20, 4, 1, 10, "#b9ad90")
    c.rect(3, 5, 16, 8, "#8d8468"); c.rect(4, 5, 14, 8, WIN); c.rect(4, 13, 14, 1, "#f6efe2")
    c.rect(2, 14, 18, 10, "#8a4b3c")
    for y in range(15, 24, 2):
        for x in range(2 + (y // 2 % 2) * 2, 20, 4):
            c.px(x, y, "#a05a48")
    c.rect(9, 16, 4, 8, "#3b2a2a"); c.px(12, 20, "#f2c14e")
    save("cabin", c, phased=True)

    BR, BH, BD = "#8a4b3c", "#b06a55", "#6b382c"
    c = Cv(126, 39)                                                   # cable car barn (west street yard)
    c.rect(0, 0, 126, 39, BR)
    for y in range(4, 36, 2):
        for x in range((y // 2 % 2) * 3, 126, 6):
            c.px(x, y, "#a05a48")
    c.rect(0, 0, 126, 1, BH); c.rect(0, 1, 126, 1, BR); c.rect(0, 2, 126, 1, BD)
    for x in range(1, 126, 4):
        c.px(x, 3, BD)
    c.rect(2, 12, 70, 27, BH); c.rect(4, 10, 66, 2, BH)                 # door surround, then the dark hall
    c.rect(4, 14, 66, 25, "#2a2030"); c.rect(6, 12, 62, 2, "#2a2030"); c.rect(4, 14, 66, 3, "#231a28")
    for x in (20, 52):
        c.rect(x, 12, 1, 4, "#4a4058"); c.rect(x - 1, 16, 3, 1, LAMP)
    c.rect(4, 38, 66, 1, "#3d3346")
    for x in (80, 96):
        c.ell(x + 4, 13, 4, 4, WIN); c.rect(x, 13, 8, 10, WIN); c.rect(x + 3, 9, 1, 14, BD); c.rect(x, 16, 8, 1, BD); c.rect(x - 1, 23, 10, 1, BH)
    c.ell(115, 14, 6.5, 6.5, "#3a3f52"); c.ell(115, 14, 5, 5, BR); c.ell(115, 14, 1.5, 1.5, "#3a3f52")   # winding wheel
    for dx, dy in ((1, 0), (0, 1), (1, 1), (1, -1)):
        for k in range(-4, 5):
            c.px(115 + dx * k, 14 + dy * k, "#3a3f52")
    c.rect(109, 26, 8, 13, "#2f5d4a"); c.rect(110, 27, 6, 4, WIN); c.rect(108, 25, 10, 1, BH)
    c.rect(72, 36, 54, 3, BD); c.rect(72, 36, 54, 1, BR)
    save("barn-cable", c, phased=True)

    CR, CH, CD, GR = "#e8dfc8", "#f6f0e0", "#bdb59e", "#2f8f5b"
    c = Cv(126, 39)                                                   # streetcar barn (east street yard); doors at the right
    c.rect(0, 0, 126, 39, CR); c.rect(0, 0, 126, 2, GR); c.rect(0, 0, 126, 1, "#4fb873"); c.rect(0, 2, 126, 1, CD)
    for x0, w in ((34, 43), (81, 43)):
        c.rect(x0 - 2, 7, w + 4, 32, CH); c.rect(x0, 9, w, 30, "#22283a"); c.rect(x0, 9, w, 5, GR)
        for y in (10, 12):
            c.rect(x0, y, w, 1, "#1f6a41")
        c.rect(x0 + w // 2, 14, 1, 3, "#4a4f6a"); c.rect(x0 + w // 2 - 1, 17, 3, 1, LAMP)
    c.rect(0, 5, 126, 1, "#59627c")                                     # overhead wire
    c.rect(5, 11, 12, 9, CD); c.rect(6, 12, 10, 7, WIN); c.rect(10, 12, 1, 7, CD); c.rect(4, 20, 14, 1, CH)
    c.rect(20, 24, 7, 15, GR); c.rect(21, 25, 5, 5, WIN); c.rect(19, 23, 9, 1, CH)
    c.rect(0, 36, 32, 3, CD); c.rect(0, 36, 32, 1, CR)
    save("barn-streetcar", c, phased=True)

    c = Cv(6, 29)                                                     # subway tail bulkhead
    c.rect(0, 0, 4, 29, "#3a3f58"); c.rect(3, 0, 1, 29, "#4a4f6a")
    for y in range(10, 22):
        c.rect(4, y, 2, 1, "#f2c14e" if (y // 2) % 2 else O)
    c.rect(4, 6, 2, 2, RED)
    save("bulkhead", c, flip=True)


GLYPHS = {"H": "101101111101101", "A": "010101111101101", "P": "110101110100100", "Y": "101101010010010",
          "N": "101111111111101", "E": "111100110100111", "W": "101101111111101", "R": "110101110101101"}


def seasons():
    def sag(x, period, depth):
        t = (x % period) / period
        return round(depth * 4 * t * (1 - t))

    c = Cv(192, 9)                                                    # lunar new year: lantern string
    for x in range(192):
        c.px(x, sag(x, 32, 3), "#5a2420")
    for x in range(8, 192, 16):
        y = sag(x, 32, 3) + 1
        c.px(x, y, "#f2c14e"); c.rect(x - 1, y + 1, 3, 3, RED); c.px(x - 1, y + 1, "#ff9a8a"); c.px(x, y + 4, "#f2c14e"); c.px(x, y + 5, "#f2c14e")
    save("lunar", c, phased=True)

    c = Cv(192, 6)                                                    # winter: string lights along the viaduct
    for x in range(192):
        c.px(x, sag(x, 32, 3), "#3a3f52")
    for i, x in enumerate(range(4, 192, 8)):
        c.px(x, sag(x, 32, 3) + 1, (RED, GREEN, GOLD, BLUE)[i % 4])
    save("stringlights", c, phased=True)

    c = Cv(13, 21)                                                    # winter: lit tree by the Ferry Building
    c.rect(6, 18, 1, 3, "#5a3a22")
    for top, half in ((2, 3), (7, 5), (12, 6)):
        c.poly([(6.5, top), (6.5 + half + .5, top + 7), (6.5 - half - .5, top + 7)], "#1f6a41")
        c.poly([(6.5, top), (6.5, top + 7), (6.5 - half - .5, top + 7)], "#2f8a52")
    for i, (x, y) in enumerate(((6, 5), (4, 8), (8, 10), (5, 12), (9, 14), (3, 16), (7, 17), (10, 17))):
        c.px(x, y, (RED, GOLD, BLUE, GOLD)[i % 4])
    c.px(6, 1, GOLD); c.px(6, 0, GOLD); c.px(5, 1, GOLD); c.px(7, 1, GOLD)
    save("xmas-tree", c, phased=True)

    c = Cv(7, 6)                                                      # pride: flag on a lamp post
    for y, col in enumerate(("#e2463f", "#f08a2e", "#f2c14e", "#35c26a", "#2f7de1", "#8a5cf0")):
        c.rect(0, y, 7, 1, col)
    save("pride-flag", c, phased=True)

    c = Cv(19, 7)                                                     # halloween: pumpkins
    for x, lit in ((3, False), (9, True), (15, False)):
        c.ell(x + .5, 4, 3, 2.6, "#f08a2e"); c.px(x - 2, 4, "#c96a1c"); c.px(x + 2, 5, "#c96a1c"); c.px(x, 0, "#2f8a52"); c.px(x - 1, 2, "#ffb060")
        if lit:
            c.px(x - 1, 3, GOLD); c.px(x + 1, 3, GOLD); c.rect(x - 1, 5, 3, 1, GOLD)
    save("pumpkins", c, phased=True)

    text = "HAPPY NEW YEAR"
    c = Cv(len(text) * 4 + 5, 9)                                      # new year banner
    c.rect(0, 1, c.w, 7, "#b5392f"); c.rect(0, 1, c.w, 1, "#f2c14e"); c.rect(0, 7, c.w, 1, "#f2c14e"); c.px(0, 0, "#3a3f52"); c.px(c.w - 1, 0, "#3a3f52")
    for i, ch in enumerate(text):
        for k, bit in enumerate(GLYPHS.get(ch, "")):
            if bit == "1":
                c.px(3 + i * 4 + k % 3, 2 + k // 3, GOLD)                # glow: readable at night
    save("banner-newyear", c, phased=True)


# ---------------------------------------------------------------- scene placement (art px; see README for the fields)

RAIL = [40, 84, 122]                                                 # first row below the wheels, per line
HORIZON = 41


def scene():
    h = lambda key: SHEETS[key]["h"]
    w = lambda key: SHEETS[key]["w"]
    it = lambda sprite, anchor, x, y, stage, **kw: {"sprite": sprite, "anchor": anchor, "x": x, "y": y, "stage": stage, **kw}
    on = lambda sprite, line: RAIL[line] - h(sprite)                 # y that stands a sprite on a line's rail
    far, back, fore = [], [], []

    clouds = (("a", "left", 180, 4), ("b", "right", 230, 7), ("c", "center", -270, 2),
              ("a", "center", 150, 9), ("b", "left", 430, 1), ("c", "right", 60, 3))
    far += [it(f"cloud.{f}", a, x, y, "far", show=f"cloud:{n + 1}") for n, (f, a, x, y) in enumerate(clouds)]
    far += [it("jets", "center", 170, 1, "far", show="season:fleetweek")]
    far += [it("skyline-tile", "tile", 0, HORIZON - h("skyline-tile"), "far")]
    far += [it("goldengate", "left", 126, HORIZON - h("goldengate"), "far", tip="Golden Gate Bridge", minW=900),
            it("sealions", "left", 322, HORIZON - h("sealions"), "far", tip="ARF! ARF!", minW=900),
            it("baybridge", "right", 126, HORIZON - h("baybridge"), "far", tip="Bay Bridge", minW=900),
            it("sutro", "left", 368, HORIZON - h("sutro"), "far", tip="Sutro Tower", minW=1100),
            it("coit", "right", 322, HORIZON - h("coit"), "far", tip="Coit Tower", minW=1100),
            it("transamerica", "center", -168, HORIZON - h("transamerica"), "far", tip="Transamerica Pyramid"),
            it("salesforce", "center", 142, HORIZON - h("salesforce"), "far", tip="Salesforce Tower")]
    for color, x, y in (("red", -112, -3), ("gold", 48, 3), ("blue", 186, -6)):
        far += [{"frames": [f"firework.{color}-a", f"firework.{color}-b"], "anchor": "center", "x": x, "y": y, "stage": "far",
                 "show": "party", "frameMs": 450}]

    under = RAIL[0] + 5                                              # first row below the viaduct deck
    back += [it("rowhouses", "tile", 0, under, "back"),
             it("bakery", "left", 200, under, "back", tip="Sourdough, fresh daily"),
             it("lunar", "tile", 0, under, "back", show="season:lunar"),
             it("stringlights", "tile", 0, under, "back", show="season:winter"),
             it("banner-newyear", "left", 250, under + 2, "back", show="season:newyear"),
             it("banner-newyear", "right", 250, under + 2, "back", show="season:newyear"),
             it("viaduct", "tile", 0, RAIL[0], "back"),
             it("street", "tile", 0, RAIL[1], "back"),
             it("ground", "tile", 0, RAIL[1] + 3, "back"),
             it("tunnel", "tile", 0, RAIL[2] - 29, "back")]
    back += [it("tree.plain", "left", 146, on("tree.plain", 1), "back"),
             it("tree.parrots", "left", 278, on("tree.parrots", 1), "back", tip="The wild parrots of Telegraph Hill"),
             it("tree.plain", "right", 150, on("tree.plain", 1), "back"),
             it("tree.plain", "right", 262, on("tree.plain", 1), "back"),
             it("waymo", "left", 244, on("waymo", 1), "back", tip="Waymo")]
    back += [it("barn-cable", "left", 0, under, "back"),
             it("barn-streetcar", "right", 0, under, "back"),
             it("shed", "left", 2, on("shed", 0), "back"),
             it("shed", "right", 2, on("shed", 0), "back", flip=True),
             it("cabin", "left", 126, on("cabin", 0), "back"),
             it("dispatcher", "left", 131, on("cabin", 0) + 5, "back", tip="Dispatcher Jared"),
             it("bulkhead", "left", 0, RAIL[2] - h("bulkhead"), "back"),
             it("bulkhead", "right", 0, RAIL[2] - h("bulkhead"), "back", flip=True)]
    wing = -8 - w("ferry-wing")                                      # wings butt against the 17 px tower
    back += [it("ferry-wing", "center", wing, under, "back", tip="Ferry Building"),
             it("ferry-wing", "center", 9, under, "back", flip=True, tip="Ferry Building"),
             it("canopy", "center", wing, on("canopy", 0), "back"),
             it("canopy", "center", 9, on("canopy", 0), "back", flip=True),
             it("ferry-tower", "center", -8, 0, "back", tip="Ferry Building"),
             it("subway-wing", "center", -w("subway-wing"), RAIL[2] - h("subway-wing"), "back"),
             it("subway-wing", "center", 0, RAIL[2] - h("subway-wing"), "back", flip=True)]
    back += [it("pumpkins", "center", -90, RAIL[0] - 4 - h("pumpkins"), "back", show="season:halloween"),
             it("pumpkins", "center", 60, RAIL[0] - 4 - h("pumpkins"), "back", show="season:halloween"),
             it("pumpkins", "center", -60, RAIL[2] - 5 - h("pumpkins"), "back", show="season:halloween"),
             it("xmas-tree", "center", -22, on("xmas-tree", 1), "back", show="season:winter")]
    for anchor in ("left", "right"):
        for x in (136, 338):
            fore += [it("lamp", anchor, x, on("lamp", 1), "fore"),
                     it("pride-flag", anchor, x + (3 if anchor == "left" else -5), on("lamp", 1) + 3, "fore", show="season:pride")]

    return {
        "h": 125,
        "lines": [{"railY": y} for y in RAIL],
        "trains": [["bart-classic", "bart-new"], ["cablecar", "fline"], ["muni-red", "muni-orange"]],
        "center": {
            "tower": 8,
            "clock": {"x": -6, "y": 8},
            "coconut": {"x": 6, "y": on("coconut.sit", 1)},
            "boards": [{"x": wing + 2, "y": under, "w": 60, "h": 15}, {"x": 9 + w("ferry-wing") - 62, "y": under, "w": 60, "h": 15}],
            "signs": [{"x": -30, "y": 24}, {"x": -30, "y": 47}, {"x": -30, "y": 102}],
        },
        "sky": {
            "horizon": HORIZON, "sunArc": 30, "fogY": 12, "lowY": 0, "rainBottom": 87,
            "bands": {
                "night":  ["#0b1026", "#101a3a", "#16224a", "#1c2a5a", "#243466", "#2c3d70"],
                "dawn":   ["#2a2f5e", "#4a3f78", "#8a5a8a", "#d07f7a", "#f2a56c", "#f9d28a"],
                "day":    ["#3f8fd8", "#56a3e4", "#6fb6ec", "#8cc8f2", "#a9d8f6", "#c6e6f9"],
                "golden": ["#4f7fc0", "#7f8fc8", "#c79aa8", "#f0a070", "#f7b860", "#fbd98a"],
                "dusk":   ["#1b1f3b", "#2a2a55", "#4a3468", "#84466f", "#c9645f", "#f0955a"],
            },
        },
        "items": far + back + fore,
    }


def main():
    ASSETS.mkdir(exist_ok=True)
    for f in ASSETS.glob("*.png"):
        f.unlink()
    for draw in (trains, balloons, signals, coconut, dispatcher, clocks, sky_bodies, weather, skyline, goldengate,
                 baybridge, towers, tiles, lots, street_props, ferry, yards, seasons):
        draw()
    # frame-qualified lookups for scene(): "sheet.frame" -> the sheet's size
    for name, s in list(SHEETS.items()):
        for f in s.get("frames", []):
            SHEETS[f"{name}.{f}"] = s
    sc = scene()
    sheets = {k: v for k, v in SHEETS.items() if "file" in v and k + ".png" == v["file"]}
    dump = lambda p, d: p.write_text(json.dumps(d, indent=2) + "\n", encoding="utf-8", newline="\n")
    dump(ASSETS / "sprites.json", {**MANIFEST, "sheets": sheets})
    dump(ASSETS / "scene.json", sc)
    print(f"{len(sheets)} sheets, {len(sc['items'])} scene items")


if __name__ == "__main__":
    main()
