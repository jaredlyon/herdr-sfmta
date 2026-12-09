"""Draws every sprite sheet into assets/*.png and writes assets/sprites.json and assets/scene.json. Rerunnable.

    python tools/draw.py && python tools/build.py --preview /tmp/preview.png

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
GGLAMP = "#ffd9a0"                                        # Golden Gate deck lamps: deck red by day (swap)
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
        GGLAMP: {"day": "#c5452f", "golden": "#c5452f"},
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

    def roomy(s):
        """The same art one row taller: a body bobbed up to the top row keeps the outline above it."""
        out = Cv(s.w, s.h + 1)
        out.blit(s, 0, 1)
        return out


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


def lights_out(c, seed, share=1 / 8, color=WIN, off=DARKWIN, whole=True, biggest=40):
    """Two overlays for a lit sheet, each painting a different `share` of its lights in `off`. A light is a
    connected patch of `color` (`whole`) or a single pixel; patches over `biggest` px (shopfronts) stay lit."""
    seen, groups = set(), []
    for y in range(c.h):
        for x in range(c.w):
            if c.p[y][x] != color or (x, y) in seen:
                continue
            todo, g = [(x, y)], []
            seen.add((x, y))
            while todo:
                px, py = todo.pop()
                g.append((px, py))
                for q in ((px + 1, py), (px - 1, py), (px, py + 1), (px, py - 1)) if whole else ():
                    if q not in seen and c.get(*q) == color:
                        seen.add(q); todo.append(q)
            if len(g) <= biggest:
                groups.append(g)
    random.Random(seed).shuffle(groups)
    n = max(1, round(len(groups) * share))
    out = []
    for part in (groups[:n], groups[n:2 * n]):
        o = Cv(c.w, c.h)
        for g in part:
            for x, y in g:
                o.px(x, y, off)
        out.append(o)
    return out


def save_dim(name, c, seed, **kw):
    """`name`-dim.a / .b: the overlays that switch some of a sheet's lights off (shown only while the lights are on)."""
    save(f"{name}-dim", list(zip("ab", lights_out(c, seed, **kw))), phased=True)


STATES = ("dark", "lit", "open")                                     # standing frames; roll-a / roll-b are drawn lit


# ---------------------------------------------------------------- trains (nose at the right edge)
# `lift` raises a car body (not its wheels or underframe) by that many px: the two rolling frames bob the body.
# `spin` moves the wheel highlight to the opposite corner so the wheels look like they turn.

def emu(body, stripe, state, nose, bellows=False, panto=False, lift=(0, 0), spin=False, mid=False):
    """Two-car set: BART (slope = classic slant cab, mask = new black cab) and Muni LRV (flat, bellows, pantograph).
    `mid` draws the rear car alone with the coupling on its right: the extra car a helper adds to the train."""
    L, (B, BH, BL), T = OFF if state == "dark" else LIT, body, 4
    c = Cv(112, 27)
    for i, (x0, front) in enumerate(((2, False),) if mid else ((2, False), (57, True))):
        x1, Tc = x0 + 51, T - lift[i]
        R = lambda x, y, w, h, col, only=None: c.rect(x, y + Tc, w, h, col, only)
        tip = {"slope": [(x1 - 13, 4), (x1 - 2, 11), (x1, 14)], "mask": [(x1 - 5, 4), (x1 - 1, 8), (x1, 12)],
               "flat": [(x1 - 2, 4), (x1, 6)]}[nose] if front else [(x1, 4)]
        c.poly([(x0, 4 + Tc)] + [(x, y + Tc) for x, y in tip] + [(x1, 17 + Tc), (x0, 17 + Tc)], B)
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
                c.poly([(x1 - 13, 6 + Tc), (x1 - 11, 6 + Tc), (x1 - 6, 10 + Tc), (x1 - 6, 12 + Tc), (x1 - 13, 12 + Tc)], GLASS)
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
        c.rect(x0 + 2, 17 + T, 47, 1, "#3a4258")
        for bx in (9, 15, 36, 42):
            c.ell(x0 + bx, 19.6 + T, 2.3, 2.3, "#59627c")
            c.px(*((x0 + bx, 20 + T) if spin else (x0 + bx - 1, 19 + T)), "#aab3c7")
    if bellows:
        c.rect(53, 5 + T, 4, 12, "#3a4258")
        c.rect(54, 5 + T, 1, 12, "#59627c")
        c.rect(56, 5 + T, 1, 12, "#59627c")
    else:
        c.rect(53, 13 + T, 4, 1, "#3a4258")
    c.outline()                                                        # also darkens the gap under a lifted body
    if mid:                                                            # the coupling butts against the next car's own outline
        for y in range(c.h):
            c.p[y][57] = None
    if panto and not mid:                                              # drawn after the outline: thin wire, not a blob
        c.line(64, 4 - lift[1], 69, 1, "#8e96aa")                      # the head stays on the wire; the arms flex
        c.line(74, 4 - lift[1], 69, 1, "#8e96aa")                      # both feet stand on the front roof box
        c.rect(65, 0, 9, 1, "#c3cad6")
    return c


def cable(body, roof, **kw):
    """A cable car paint: body panels and roof. Optional: upper (the band the windows sit in), sash (window frames),
    deck (clerestory), rocker (the strip along the bottom), post (the open section's posts), front (the dash at the
    grip end, for the 'White Front' cars), line (the pinstripe; None for none)."""
    return {"body": body, "roof": roof, "upper": body, "sash": "#c9a45a", "deck": "#d9c79c", "rocker": tone(body, .72),
            "post": tone(body, .72), "front": None, "line": "#f2c14e", **kw}


GREEN_CC, TAN, GREY_CC = "#1f4d36", "#b08a48", "#c3c8cf"
# Every paint the Powell cars wear, and the two California Street paints, by what each recalls. No lettering.
CABLE = {
    "powell": cable("#8a2529", TAN, rocker="#cfe0ee"),                                      # today's standard maroon
    "powell-1888": cable("#74202a", TAN, rocker="#f3ead0", deck="#c9a45a", post="#c9a45a"),  # car 1
    "powell-green": cable(GREEN_CC, TAN, rocker="#f3ead0", line="#f2c14e"),                  # car 3, Muni 1960 to 1982
    "municipal": cable(GREEN_CC, GREY_CC, rocker="#f3ead0", deck="#aab0ba", line=None),      # cars 8 and 26
    "white-front": cable(GREEN_CC, GREY_CC, upper="#f4f1e6", sash="#c4262b", deck="#aab0ba", front="#f4f6fa", line=None),   # car 9
    "sacramento-clay": cable("#a8232a", "#e3d2a8", upper="#f3ead0", rocker="#f3ead0", deck="#c9b48a"),   # car 11
    "white-front-late": cable(GREEN_CC, GREY_CC, sash=GREEN_CC, deck=GREEN_CC, front="#f4f6fa"),         # car 12
    "united-green": cable(GREEN_CC, "#c4262b", sash="#c4262b", deck="#a8232a"),              # car 13
    "powell-mason": cable("#ffd91f", "#c4262b", rocker="#f3ead0", deck="#ffd91f", post="#c9a21a", line="#c4262b"),   # car 15
    "powell-blue": cable("#1d4f9c", TAN, upper="#ffd95a", sash="#ffd95a", post="#ffd95a", line="#ffd95a"),          # car 16
    "market-street": cable(GREEN_CC, GREY_CC, sash="#c4262b", deck="#8e96a2"),               # car 18
    "united-red": cable("#d8362b", GREY_CC, rocker="#f3ead0", deck="#b3262b"),               # car 25
    "california": cable("#8a2529", TAN, rocker="#cfe0ee"),                                  # California Street cars
    "california-green": cable(GREEN_CC, GREY_CC, upper="#f3ead0", rocker="#f3ead0", deck="#aab0ba", line=None),   # car 55
}


def _cable_body(c, R, L, p, x0, w, state):
    """Roofless body from x0, w wide: upper band, body panel, rocker and pinstripe."""
    R(x0, 6, w, 6, p["upper"]); R(x0, 6, w, 1, tone(p["upper"], 1.12))
    R(x0, 12, w, 5, p["body"]); R(x0, 12, w, 1, tone(p["body"], 1.25)); R(x0, 16, w, 1, p["rocker"])


def _cable_open(R, L, p, x0, n, state):
    """An open section from x0: n bays of 6 px with benches, lit from inside when the car is lit."""
    glow = state != "dark"
    R(x0 + 1, 7, n * 6 - 1, 5, L["win"] if glow else "#33283a"); R(x0 + 1, 7, n * 6 - 1, 1, L["hi"] if glow else "#33283a")
    R(x0 + 3, 10, n * 6 - 5, 2, "#7a5a33"); R(x0 + 3, 10, n * 6 - 5, 1, "#a07a48")
    for k in range(n + 1):
        R(x0 + k * 6, 6, 1, 11, p["post"])


def _cable_wheels(c, xs, x0, x1, spin):
    c.rect(x0, 18, x1 - x0, 1, "#3a4258")
    for bx in xs:
        c.ell(bx, 20.8, 2.1, 2.1, "#59627c"); c.px(*((bx, 21) if spin else (bx - 1, 20)), "#aab3c7")


def cablecar(state, lift=0, spin=False, pal=None):
    """Powell car, kept stumpy beside the other trains: a two-window rear saloon, a three-bay open front section
    with posts and benches, clerestory roof."""
    L, p = OFF if state == "dark" else LIT, pal or CABLE["powell"]
    c = Cv(50, 24)
    R = lambda x, y, w, h, col: c.rect(x, y + 1 - lift, w, h, col)
    R(9, 1, 30, 2, p["deck"]); R(11, 1, 26, 1, tone(p["deck"], 1.12))  # clerestory
    R(3, 3, 42, 3, p["roof"]); R(3, 3, 42, 1, tone(p["roof"], 1.22))
    _cable_body(c, R, L, p, 5, 38, state)
    R(11, 7, 12, 4, p["sash"])
    for wx in (12, 18):                                                # saloon windows
        R(wx, 7, 4, 4, L["win"]); R(wx, 7, 4, 1, L["hi"])
    if state == "open":                                                # rear door
        R(6, 7, 4, 10, DOOR); R(6, 7, 4, 1, DOOR_HI)
    else:
        R(6, 7, 4, 10, tone(p["body"], .88)); R(7, 8, 2, 3, L["win"])
    _cable_open(R, L, p, 24, 3, state)
    if p["front"]:
        R(37, 12, 6, 4, p["front"])
    if p["line"]:
        R(4, 13, 40, 1, p["line"])
    R(45, 9, 2, 2, L["head"]); R(23, 0, 3, 1, "#f2c14e")               # headlamp, roof bell
    c.rect(1, 19, 3, 1, "#3a4258"); c.rect(44, 19, 3, 1, "#3a4258")
    _cable_wheels(c, (11, 17, 31, 37), 2, 46, spin)
    return c.roomy().outline()


def calcar(state, lift=0, spin=False, pal=None):
    """California Street car: a little longer and double-ended, an enclosed saloon between two open sections."""
    L, p = OFF if state == "dark" else LIT, pal or CABLE["california"]
    c = Cv(60, 24)
    R = lambda x, y, w, h, col: c.rect(x, y + 1 - lift, w, h, col)
    R(12, 1, 34, 2, p["deck"]); R(14, 1, 30, 1, tone(p["deck"], 1.12))
    R(3, 3, 52, 3, p["roof"]); R(3, 3, 52, 1, tone(p["roof"], 1.22))
    _cable_body(c, R, L, p, 5, 48, state)
    R(20, 7, 19, 4, p["sash"])
    for wx in (21, 27, 33):
        R(wx, 7, 4, 4, L["win"]); R(wx, 7, 4, 1, L["hi"])
    _cable_open(R, L, p, 6, 2, state); _cable_open(R, L, p, 40, 2, state)
    if state == "open":
        R(21, 7, 4, 10, DOOR); R(21, 7, 4, 1, DOOR_HI)
    if p["line"]:
        R(4, 13, 50, 1, p["line"])
    R(55, 9, 2, 2, L["head"]); R(28, 0, 3, 1, "#f2c14e")
    c.rect(1, 19, 3, 1, "#3a4258"); c.rect(54, 19, 3, 1, "#3a4258")
    _cable_wheels(c, (12, 18, 40, 46), 2, 56, spin)
    return c.roomy().outline()


def trailer(state, lift=0, spin=False, pal=None):
    """Cable-car trailer: the small enclosed four-wheel passenger car a grip car ('dummy') towed, 1873 to 1929."""
    L, p = OFF if state == "dark" else LIT, pal or CABLE["powell"]
    c = Cv(38, 24)
    R = lambda x, y, w, h, col: c.rect(x, y + 1 - lift, w, h, col)
    R(8, 1, 18, 2, p["deck"]); R(10, 1, 14, 1, tone(p["deck"], 1.12))  # clerestory
    R(2, 3, 30, 3, p["roof"]); R(2, 3, 30, 1, tone(p["roof"], 1.22))
    _cable_body(c, R, L, p, 4, 26, state)
    R(10, 7, 14, 4, p["sash"])
    for wx in (10, 15, 20):
        R(wx, 7, 4, 4, L["win"]); R(wx, 7, 4, 1, L["hi"])
    for dx in (5, 25):                                                 # a door on each end platform; the rear one opens
        if state == "open" and dx == 5:
            R(dx, 7, 4, 10, DOOR); R(dx, 7, 4, 1, DOOR_HI)
        else:
            R(dx, 7, 4, 10, tone(p["body"], .88)); R(dx + 1, 8, 2, 3, L["win"])
    if p["line"]:
        R(3, 13, 28, 1, p["line"])
    c.rect(1, 19, 2, 1, "#3a4258")
    c.rect(32, 19, 5, 1, "#3a4258")                                    # drawbar to the car in front
    _cable_wheels(c, (10, 24), 2, 32, spin)
    return c.roomy().outline()


def paint(lo, up, belt, roof, **kw):
    """A PCC paint scheme: lower body, upper body (it shows at both ends), the belt rail under the windows, roof.
    Optional: skirt (the bottom rows), door, dlow (a door's lower panel), wing (a colour, or (colour, points)), frame
    (the window band; glass by default), top (the letterboard row above the windows), stripes ((colour, row,
    height), ...) across the lower body, wheel."""
    p = {"lo": lo, "up": up, "belt": belt, "roof": roof, "skirt": tone(lo, .78), "door": tone(up, .88), "wing": None,
         "frame": "#22304a", "top": up, "stripes": (), "wheel": "#4a5268", "roof_hi": tone(roof, 1.12), "vent": tone(roof, .8), **kw}
    p.setdefault("dlow", p["skirt"])
    return p


CREAM, SILVER = "#f6ecd0", "#d5d9de"
NOSE = [(60, 13), (84, 13), (84, 15), (74, 18), (66, 15)]              # the feathered wing at the nose
# Every PCC paint scheme of the F-line fleet, by the city or company it recalls. Colours by eye; no lettering.
PCC = {
    "muni": paint("#2f8f5b", CREAM, "#d9423a", "#9fb3a6", skirt="#1f6a41", door="#d9cba6", wing=CREAM, top=None,
                  roof_hi="#c6d4c9", vent="#7d9186"),                                      # Muni "Wings" (1006, 1008, 1040)
    "red-arrow": paint("#8a1c1f", CREAM, "#6e1418", "#4d4f57", top="#8a1c1f", wing=(CREAM, [(76, 13), (84, 13), (84, 16), (79, 18)])),   # 1007
    "dallas": paint("#e0352c", CREAM, CREAM, "#c9cdd3", skirt=CREAM, dlow="#b8302a",
                    wing=(CREAM, [(56, 13), (84, 13), (84, 15), (72, 15), (72, 17), (62, 17), (62, 15), (56, 15)])),      # 1009
    "muni-blue": paint("#1d4f9c", "#ffd95a", "#ffd95a", "#f0d060", skirt="#143a78", door="#e0b940", roof_hi="#fbe89a", vent="#c9a93e"),  # 1010
    "zip-stripe": paint("#1f5238", "#f4f1e6", "#1f5238", "#f5c228", frame="#1f5238", top="#1f5238", door="#2a6a4a",
                        wing=("#f4f1e6", [(30, 19), (58, 15), (84, 13), (84, 15), (60, 17), (30, 20)])),                  # 1011
    "illinois": paint("#1f7a48", CREAM, CREAM, "#d5d9de", top="#1f7a48"),                  # 1015
    "st-louis": paint("#c4262b", CREAM, "#9c1c22", "#e6e9ee", top="#c4262b"),              # 1050
    "muni-simple": paint("#1f5a3a", CREAM, "#1f5a3a", "#1f5a3a", frame="#1f5a3a", top=CREAM, door="#2a6a4a",
                         stripes=(("#f6ecd0", 14, 2),), roof_hi="#2f7450", vent="#17452c"),  # 1051
    "los-angeles": paint("#f29a1f", "#ffd84a", "#9aa0aa", "#ffd84a", door="#e6bd36", stripes=(("#9aa0aa", 17, 1),)),      # 1052
    "brooklyn": paint("#4f8f8c", "#b5bec8", "#c9d1d9", "#aeb8c2", frame="#3d7471", top="#b5bec8", door="#447f7c"),        # 1053
    "philadelphia": paint("#17613c", CREAM, "#d9423a", "#f0e6c8"),                         # 1055
    "kansas-city": paint(CREAM, CREAM, "#2a2a2e", "#2a2a2e", skirt="#e3d7b6", roof_hi="#f6ecd0", vent="#4a4a50",
                         wing=("#2a2a2e", [(44, 16), (62, 14), (84, 14), (84, 15), (74, 18), (44, 19)])),                 # 1056
    "cincinnati": paint("#ffd23f", "#ffdc5c", "#2f6b3f", "#e6e9ee", skirt="#e0ae2c", door="#e6bd36", stripes=(("#2f6b3f", 16, 1),)),  # 1057
    "chicago": paint("#74c2a8", CREAM, "#f28c28", "#f0e6c8"),                              # 1058 "Green Hornet"
    "boston": paint("#f28c28", "#fbf0c8", "#7a2a2e", "#d8dbe0", skirt="#c96a1c", door="#e0d3a8"),                         # 1059
    "philadelphia-silver": paint("#b9c0c9", CREAM, "#1f5fbf", "#b9c0c9", stripes=(("#1f5fbf", 17, 1),), roof_hi="#1f5fbf"),  # 1060
    "pacific-electric": paint("#d8362b", "#e04a3a", "#f28c28", "#c9cdd3", skirt="#f28c28", door="#b8302a", dlow="#a82620",
                              frame="#a82620", top="#d8362b", wing="#f28c28"),              # 1061
    "pittsburgh": paint("#c4262b", CREAM, "#f6ecd0", "#f0e6c8", top="#c4262b", skirt="#8e96a2", dlow="#9c1c22"),          # 1062
    "baltimore": paint("#16808a", CREAM, "#f28c28", "#e8e2cc"),                            # 1063
    "newark": paint("#a9b0ba", "#f4f6fa", "#1f3f7a", "#a9b0ba", wheel="#b3262b"),          # 1070
    "twin-cities": paint("#ffe021", "#ffe021", "#e0c010", "#1f5a3a", skirt="#1f5a3a", door="#e6c81c", dlow="#e0c010",
                         roof_hi="#2f7450"),                                              # 1071
    "mexico-city": paint("#f3ead0", CREAM, "#f3ead0", "#f4f6fa", skirt="#1f5a3a", dlow="#d9cba6", stripes=(("#e2533a", 16, 1),)),  # 1072
    "el-paso": paint("#cfe0d2", "#cfe0d2", "#d9423a", "#f4f6fa", door="#b8ccbc", stripes=(("#d9423a", 17, 1),)),          # 1073
    "toronto": paint("#8c1414", CREAM, CREAM, "#f0e6c8", top="#8c1414"),                   # 1074
    "cleveland": paint("#c9a878", CREAM, "#7a4a2a", "#f0e6c8", skirt="#e8822a", dlow="#a88a5e", top="#e8822a"),           # 1075
    "washington": paint("#bfe3e0", "#bfe3e0", "#e2533a", "#f4f6fa", skirt="#1f9aa5", door="#a5cfcb", dlow="#1f9aa5",
                        wing=("#1f9aa5", [(30, 16), (56, 16), (56, 14), (84, 14), (84, 20), (30, 20)])),                  # 1076
    "birmingham": paint("#0f3f4a", CREAM, "#e0244a", "#f0e6c8", stripes=(("#e0244a", 13, 2),)),                           # 1077
    "san-diego": paint("#c9d8a8", CREAM, "#3f6a3a", "#a8875a", door="#b5c492"),            # 1078
    "detroit": paint("#f3e6c4", CREAM, "#d9532a", "#f4f6fa", skirt="#d9532a", dlow="#d9cba6"),                            # 1079
    "la-transit": paint("#f29a1f", "#7a9a80", "#9aa0aa", "#e6e9ee", frame="#5f7f66", top="#7a9a80", door="#6a8a70", dlow="#c97a14"),  # 1080
}


def pcc(state, lift=0, spin=False, pal=None):
    """F-line PCC streamliner in one of the PCC paints (Muni green and cream by default), trolley pole up."""
    L, p = OFF if state == "dark" else LIT, pal or PCC["muni"]
    c = Cv(86, 26)                                                    # the body; wheels are added below
    G, GD, U, BODY = p["lo"], p["skirt"], p["up"], "#010203"
    # a rounded box, as the real car is in profile: blunt nose with a raked windscreen, upright rounded tail, domed roof
    c.poly([(5, 6), (77, 6), (81, 8), (83, 11), (84, 14), (84, 18), (82, 20), (4, 20), (2, 18), (2, 10), (3, 7)], BODY)
    c.poly([(6, 7), (9, 5), (14, 4), (22, 3), (64, 3), (72, 4), (77, 6), (78, 7)], p["roof"]); c.rect(22, 3, 42, 1, p["roof_hi"])
    for y in range(26):
        for x in range(86):
            if c.get(x, y) == BODY:
                c.px(x, y, U if y < 13 else G if y < 18 else GD)
    for col, y, h in p["stripes"]:
        c.rect(4, y, 78, h, col, {G, GD})
    c.rect(4, 12, 78, 1, p["belt"])
    if p["wing"]:
        col, pts = p["wing"] if isinstance(p["wing"], tuple) else (p["wing"], NOSE)
        c.poly(pts, col, {G, GD, *(s[0] for s in p["stripes"])})
    c.rect(9, 7, 60, 5, p["frame"])
    if p["top"]:
        c.rect(9, 7, 60, 1, p["top"])
    for wx in list(range(10, 34, 6)) + list(range(44, 62, 6)):
        c.rect(wx, 8, 5, 4, L["win"]); c.rect(wx, 8, 5, 1, L["hi"])
    for dx in (35, 64):
        if state == "open":
            c.rect(dx, 7, 8, 12, DOOR); c.rect(dx, 7, 8, 1, DOOR_HI)
        else:
            c.rect(dx, 7, 8, 12, p["door"]); c.rect(dx + 1, 8, 2, 5, L["win"]); c.rect(dx + 5, 8, 2, 5, L["win"])
            c.rect(dx + 4, 7, 1, 12, "#8d8468"); c.rect(dx, 13, 8, 6, p["dlow"])
    c.poly([(75, 8), (79, 8), (83, 12), (75, 12)], "#22304a"); c.rect(76, 9, 2, 1, "#7fd8f5")
    c.rect(3, 8, 4, 4, "#22304a")
    c.rect(84, 15, 1, 2, L["head"])
    c.rect(80, 19, 5, 1, "#c8d0de"); c.rect(1, 19, 4, 1, "#c8d0de")
    c.line(34, 3, 8, 0, "#4a5268"); c.rect(6, 0, 3, 1, "#8e96aa"); c.rect(33, 2, 3, 1, "#4a5268")
    c.rect(46, 1, 18, 2, p["vent"]); c.rect(47, 1, 16, 1, tone(p["vent"], 1.15))   # the roof monitor
    car = Cv(86, 27)
    car.blit(c, 0, 1 - lift)
    car.rect(8, 21, 68, 1, "#2a3040")
    for bx in (16, 23, 62, 69):
        car.ell(bx + .5, 22.5, 2.5, 2.5, p["wheel"]); car.px(*((bx + 1, 23) if spin else (bx, 22)), "#aab3c7")
    return car.roomy().outline()


# ---- one-off cars of the F-line fleet: rarer than the PCCs. Same wheel line, their own shapes and lengths.

def _car(body, lift, spin, x0, x1, wheels):
    """Sets a 26-row body on its underframe and wheels (the body bobs by `lift`, the wheels do not)."""
    car = Cv(body.w, 27)
    car.blit(body, 0, 1 - lift)
    car.rect(x0, 21, x1 - x0, 1, "#2a3040")
    for bx in wheels:
        car.ell(bx + .5, 22.5, 2.5, 2.5, "#4a5268"); car.px(*((bx + 1, 23) if spin else (bx, 22)), "#aab3c7")
    return car.roomy().outline()


def _pole(c, x, y, tip):
    c.line(x, y, tip, 0, "#4a5268"); c.rect(tip - 2, 0, 3, 1, "#8e96aa")


MILAN = {"orange": ("#f28c1f", "#f28c1f"), "green": ("#63a552", "#2f6b3f"), "yellow": ("#f7c52b", "#f4f1e6")}


def milan(state, lift=0, spin=False, pal=MILAN["orange"]):
    """Milan 'Peter Witt' tram of 1928: tall and straight-sided, wood-framed windows, three sets of doors."""
    L, (lo, up), WOOD = OFF if state == "dark" else LIT, pal, "#7a4a2a"
    c = Cv(82, 26)
    c.rect(6, 3, 70, 1, "#aab0ba"); c.rect(4, 4, 74, 2, "#8e96a2")
    c.rect(3, 6, 76, 7, up); c.rect(3, 13, 76, 7, lo); c.rect(3, 12, 76, 1, tone(lo, .82)); c.rect(3, 19, 76, 1, tone(lo, .75))
    for x0, n in ((14, 4), (49, 3)):
        c.rect(x0 - 1, 7, n * 6 + 1, 5, WOOD)
        for k in range(n):
            c.rect(x0 + k * 6, 8, 5, 4, L["win"]); c.rect(x0 + k * 6, 8, 5, 1, L["hi"])
    for dx, w in ((5, 7), (39, 8), (68, 8)):
        if state == "open" and dx == 39:
            c.rect(dx, 7, w, 12, DOOR); c.rect(dx, 7, w, 1, DOOR_HI)
        else:
            c.rect(dx, 7, w, 12, WOOD)
            for px in (dx + 1, dx + w - 3):
                c.rect(px, 8, 2, 9, L["win"])
    c.rect(79, 14, 1, 2, L["head"]); c.rect(79, 19, 3, 1, "#c8d0de"); c.rect(0, 19, 3, 1, "#c8d0de")
    _pole(c, 42, 3, 14)
    return _car(c, lift, spin, 8, 74, (13, 20, 60, 67))


def orleans(state, lift=0, spin=False):
    """New Orleans 952: long olive-green car, arched cream roof, a row of narrow red-sashed windows, end doors."""
    L, OLIVE, SASH, ROOF = OFF if state == "dark" else LIT, "#5d6e3c", "#8a3a2a", "#e8e2cc"
    c = Cv(86, 26)
    c.ell(43, 6.8, 39, 3.9, ROOF); c.rect(12, 3, 62, 1, "#f4f0e0")
    c.rect(4, 6, 78, 14, OLIVE); c.rect(4, 12, 78, 1, tone(OLIVE, 1.25)); c.rect(4, 19, 78, 1, tone(OLIVE, .72))
    c.rect(12, 7, 62, 5, SASH)
    for wx in range(13, 73, 4):
        c.rect(wx, 8, 3, 4, L["win"]); c.rect(wx, 8, 3, 1, L["hi"])
    for dx in (5, 75):
        if state == "open" and dx == 75:
            c.rect(dx, 7, 6, 12, DOOR); c.rect(dx, 7, 6, 1, DOOR_HI)
        else:
            c.rect(dx, 7, 6, 12, SASH); c.rect(dx + 1, 8, 2, 6, L["win"]); c.rect(dx + 3, 8, 2, 6, L["win"])
    c.rect(82, 10, 2, 2, L["head"]); c.rect(82, 19, 3, 1, "#c8d0de"); c.rect(1, 19, 3, 1, "#c8d0de")
    _pole(c, 44, 3, 16)
    return _car(c, lift, spin, 8, 78, (13, 20, 64, 71))


def melbourne(state, lift=0, spin=False):
    """Melbourne W2: two green and cream saloons either side of a low, open centre section."""
    L, GREEN, CR, ROOF, WOOD = OFF if state == "dark" else LIT, "#1f7a48", "#f3ead0", "#c9b48a", "#6b4a2e"
    c = Cv(86, 26)
    c.rect(5, 3, 76, 1, tone(ROOF, 1.12)); c.rect(3, 4, 80, 2, ROOF); c.rect(3, 6, 80, 1, GREEN)
    for x0 in (4, 55):
        c.rect(x0, 7, 27, 6, CR); c.rect(x0, 13, 27, 7, GREEN); c.rect(x0, 13, 27, 1, "#f2c14e"); c.rect(x0, 19, 27, 1, tone(GREEN, .75))
        for wx in range(x0 + 2, x0 + 24, 6):
            c.rect(wx, 8, 5, 4, L["win"]); c.rect(wx, 8, 5, 1, L["hi"])
    glow = state != "dark"
    c.rect(31, 7, 24, 9, L["win"] if glow else "#2c2a33"); c.rect(31, 7, 24, 1, L["hi"] if glow else "#2c2a33")
    c.rect(33, 12, 20, 2, WOOD); c.rect(33, 12, 20, 1, tone(WOOD, 1.3))           # bench backs
    c.rect(31, 16, 24, 5, tone(GREEN, .88)); c.rect(31, 20, 24, 1, tone(GREEN, .7))  # the drop centre's low side
    for post in (31, 37, 43, 49, 54):
        c.rect(post, 7, 1, 9, CR)
    if state == "open":
        c.rect(38, 13, 5, 8, DOOR); c.rect(38, 13, 5, 1, DOOR_HI)
    c.rect(83, 14, 1, 2, L["head"]); c.rect(83, 19, 3, 1, "#c8d0de"); c.rect(0, 19, 3, 1, "#c8d0de")
    _pole(c, 44, 3, 16)
    return _car(c, lift, spin, 8, 78, (12, 19, 66, 73))


def car1(state, lift=0, spin=False):
    """Muni Car 1 of 1912: grey, red roof and window sash, enclosed centre with an open, gated section at each end."""
    L, GREY, RED1, SASH = OFF if state == "dark" else LIT, "#aeb2b8", "#c4262b", "#a8232a"
    c = Cv(86, 26)
    c.rect(16, 2, 54, 2, tone(RED1, .82)); c.rect(18, 2, 50, 1, RED1)
    c.rect(4, 4, 78, 2, RED1); c.rect(6, 4, 74, 1, tone(RED1, 1.18))
    c.rect(5, 6, 76, 14, GREY); c.rect(5, 19, 76, 1, tone(GREY, .75))
    c.rect(22, 7, 42, 6, SASH)
    for wx in range(23, 62, 5):
        c.rect(wx, 8, 4, 4, L["win"]); c.rect(wx, 8, 4, 1, L["hi"])
    c.rect(22, 13, 42, 1, "#f2c14e")
    glow = state != "dark"
    for x0 in (6, 64):                                                 # open ends: posts above, lattice gates below
        c.rect(x0, 7, 16, 6, L["win"] if glow else "#33303a"); c.rect(x0, 7, 16, 1, L["hi"] if glow else "#33303a")
        for post in range(x0, x0 + 17, 5):
            c.rect(post, 7, 1, 6, GREY)
        for y in range(13, 19):
            for x in range(x0, x0 + 16):
                if (x + y) % 2:
                    c.px(x, y, "#6f747c")
    if state == "open":
        c.rect(69, 7, 5, 12, DOOR); c.rect(69, 7, 5, 1, DOOR_HI)
    c.rect(81, 10, 2, 2, L["head"]); c.rect(81, 19, 4, 1, "#c8d0de"); c.rect(1, 19, 4, 1, "#c8d0de")
    _pole(c, 44, 2, 18)
    return _car(c, lift, spin, 8, 78, (13, 20, 64, 71))


def boat(state, lift=0, spin=False, trim="#1f7a48"):
    """Blackpool 'boat' tram of 1934: an open cream hull with swept-up ends, no roof, a central arch carrying the
    trolley pole, and strings of coloured bulbs to bow and stern (glow colours, so they stay bright at night)."""
    L, HULL = OFF if state == "dark" else LIT, "#f3ead0"
    c = Cv(78, 26)
    c.poly([(2, 10), (8, 13), (70, 13), (76, 10), (76, 14), (73, 20), (5, 20), (2, 14)], HULL)
    c.poly([(2, 10), (8, 13), (70, 13), (76, 10), (76, 12), (70, 15), (8, 15), (2, 12)], trim)   # the rim
    c.rect(6, 18, 67, 1, trim); c.rect(6, 19, 67, 1, tone(HULL, .8))
    c.rect(11, 11, 56, 1, "#c9cdd3")                                   # hand rail on its posts
    for post in range(11, 68, 7):
        c.rect(post, 11, 1, 2, "#8e96a2")
    c.rect(33, 3, 12, 11, trim); c.rect(35, 2, 8, 1, trim)             # the arch
    for y in range(6, 13):
        for x in range(36, 42):
            c.p[y][x] = None
    if state == "open":
        c.rect(47, 13, 5, 7, DOOR); c.rect(47, 13, 5, 1, DOOR_HI)
    c.rect(76, 15, 1, 2, L["head"])
    car = _car(c, lift, spin, 10, 68, (14, 21, 56, 63))
    dy, bulbs = 2 - lift, (GOLD, RED, GREEN, BLUE)                     # drawn after the outline: thin wires, not blobs
    car.line(39, 1 + dy, 18, 1, "#4a5268"); car.rect(16, 1, 3, 1, "#8e96aa")
    for side in (-1, 1):                                               # festoons sag from the arch to each end
        for i in range(1, 30):
            x, y = 39 + side * (6 + i), round(2 + 7 * (i / 29) ** 1.5) + dy
            car.px(x, y, (bulbs[(i // 4 + (side > 0)) % 4] if state != "dark" else "#6b7280") if i % 4 == 2 else "#4a5268")
    return car


ONEOFF = {                                                             # pin name: (generator, weight)
    "milan-orange": (lambda s, lift=0, spin=False: milan(s, lift, spin, MILAN["orange"]), 80),
    "milan-green": (lambda s, lift=0, spin=False: milan(s, lift, spin, MILAN["green"]), 80),
    "milan-yellow": (lambda s, lift=0, spin=False: milan(s, lift, spin, MILAN["yellow"]), 80),
    "new-orleans": (orleans, 120), "melbourne": (melbourne, 120), "car-1": (car1, 120),
    "boat": (boat, 30), "boat-red": (lambda s, lift=0, spin=False: boat(s, lift, spin, "#b3262b"), 30),
}
RECALLS = {                                                            # pin name: what the paint recalls (appendix sheet)
    "muni": "San Francisco Muni 'Wings', 1948", "red-arrow": "Philadelphia Suburban 'Red Arrow', 1949",
    "dallas": "Dallas Railway & Terminal, 1945", "muni-blue": "San Francisco Muni blue and gold, 1939",
    "zip-stripe": "Market Street Railway 'zip stripe', 1930s", "illinois": "Illinois Terminal Railroad, 1949",
    "st-louis": "St. Louis Public Service, 1940s", "muni-simple": "San Francisco Muni simplified, 1963",
    "los-angeles": "Los Angeles Railway, 1937", "brooklyn": "Brooklyn, 1946", "philadelphia": "Philadelphia Transportation, 1955",
    "kansas-city": "Kansas City Public Service, 1941", "cincinnati": "Cincinnati Street Railway, 1939",
    "chicago": "Chicago 'Green Hornet', 1940s", "boston": "Boston Elevated Railway, 1937",
    "philadelphia-silver": "Philadelphia Rapid Transit, 1938", "pacific-electric": "Pacific Electric, Los Angeles, 1940",
    "pittsburgh": "Pittsburgh Railways", "baltimore": "Baltimore Transit, 1930s", "newark": "Newark, Public Service, 1953",
    "twin-cities": "Minneapolis-St. Paul, 1940s", "mexico-city": "Mexico City, 1947", "el-paso": "El Paso-Juarez, 1960s",
    "toronto": "Toronto Transit Commission, 1938", "cleveland": "Cleveland Transit System, 1946",
    "washington": "Washington, D.C. Transit, 1956", "birmingham": "Birmingham Electric, 1947",
    "san-diego": "San Diego Electric Railway, 1937", "detroit": "Detroit Street Railways, 1947",
    "la-transit": "Los Angeles Transit Lines, 1948",
    "milan-orange": "Milan tram, orange, 1970s on", "milan-green": "Milan tram, two-tone green, 1930s",
    "milan-yellow": "Milan tram, yellow and white, 1928", "new-orleans": "New Orleans car 952, 1923",
    "melbourne": "Melbourne W2 tram, 1928", "car-1": "Muni Car 1, 1912", "boat": "Blackpool boat tram, green trim, 1934",
    "boat-red": "Blackpool boat tram, red trim",
    "powell": "Powell cars today, 1984 on", "powell-1888": "Powell Street Railway, 1888", "powell-green": "Muni green and cream, 1960",
    "municipal": "Municipal Railway, 1946", "white-front": "Market Street Railway 'White Front', 1927",
    "sacramento-clay": "Sacramento-Clay line red, 1893", "white-front-late": "Later 'White Front', 1937",
    "united-green": "United Railroads green, 1907", "powell-mason": "Powell-Mason line yellow, 1893",
    "powell-blue": "Muni blue and gold, 1944", "market-street": "Market Street Railway, 1921",
    "united-red": "United Railroads red, 1903", "california": "California Street cars today",
    "california-green": "California Street green and cream, 1956",
    "bart-new": "BART's new cars, 2018", "barty": "BART's BARTy wrap, 2026",
}
fline_sheet = lambda name: "fline" if name == "muni" else f"fline-{name}"
cable_sheet = lambda name: "cablecar" if name == "powell" else f"cable-{name}"
trailer_sheet = lambda name: "cable-trailer" if name == "powell" else f"cable-trailer-{name}"


def trains():
    used = {v for p in (*PCC.values(), *CABLE.values()) for v in p.values() if isinstance(v, str)} | {c for pal in MILAN.values() for c in pal}
    clash = used & {*MANIFEST["glow"], *MANIFEST["swap"]}
    assert not clash, f"paint colours that the build treats as lights: {clash}"
    bart = lambda body, stripe, nose, **kw: lambda s, lift=(0, 0), spin=False, **m: emu(body, stripe, s, nose, lift=lift, spin=spin, **kw, **m)
    fleet = {                                                          # sheet: (generator, cars)
        "bart-classic": (bart(("#cdd3dd", "#eef1f6", "#a9b2c2"), ("#2f7de1", "#1f5fbf"), "slope"), 2),
        "bart-new": (bart(("#f4f6fa", "#ffffff", "#cfd6e2"), ("#2f7de1", "#35c2a0"), "mask"), 2),
        "bart-barty": (bart(("#1c92d7", "#4fb0e8", "#1676b3"), ("#1c92d7", "#1c92d7"), "mask"), 2),   # mascots left off: no drawing on vehicles
        "muni-red": (bart(("#c9ced8", "#e6e9ef", "#a2aaba"), ("#e2463f", "#b8332e"), "flat", bellows=True, panto=True), 2),
        "muni-orange": (bart(("#f4f2ea", "#ffffff", "#f2b13c"), ("#f2b13c", "#e0632b"), "flat", bellows=True, panto=True), 2),  # Muni 'Sunset', 1975
    }
    for name, p in PCC.items():
        fleet[fline_sheet(name)] = (lambda s, lift=0, spin=False, pal=p: pcc(s, lift, spin, pal), 1)
    for name, (fn, _) in ONEOFF.items():
        fleet[fline_sheet(name)] = (fn, 1)
    for name, p in CABLE.items():
        lead = calcar if name.startswith("california") else cablecar
        fleet[cable_sheet(name)] = (lambda s, lift=0, spin=False, pal=p, fn=lead: fn(s, lift, spin, pal), 1)
        fleet[trailer_sheet(name)] = (lambda s, lift=0, spin=False, pal=p: trailer(s, lift, spin, pal), 1)
    five = lambda fn, a, b, **m: [(s, fn(s, **m)) for s in STATES] + [("roll-a", fn("lit", a, False, **m)), ("roll-b", fn("lit", b, True, **m))]
    for name, (fn, cars) in fleet.items():                             # the cars of a two-car set bob out of step
        a, b = ((1, 0), (0, 1)) if cars == 2 else (1, 0)
        phased = not name.startswith("muni")                           # the subway's lighting never changes, so its trains keep daytime colours
        save(name, five(fn, a, b), phased=phased, trim=True)
        if cars == 2:                                                  # the extra car: bobs out of step with the car in front of it
            save(f"{name}-car", five(fn, (0,), (1,), mid=True), phased=phased, trim=True)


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


# Coconut: a black and grey Maine Coon. Black ears, paws, tail and forehead stripes; warm grey ruff and sides with
# black bands; pale muzzle; small white chest patch; yellow-green eyes; red stationmaster cap with a gold band.
COCO_PAL = {"k": "#241f24", "K": "#40363c", "b": "#7a7068", "l": "#aa9f93", "m": "#ecdcc2", "w": "#f8f3e8", "g": "#c9d94a",
            "n": O, "p": "#d98a8a", "r": "#d9423a", "y": "#f2c14e", "s": "#8d8468", "f": "#e2463f", "F": "#b5392f"}
COCO_SIT = [
    ".k...rrrrrr...k.",
    ".kk.rrrrrrrr.kk.",
    ".kbkyyyyyyyykbk.",
    ".kbknnnnnnnnkbk.",
    ".kbbkbkbbkbkbbk.",
    ".bbggbbbbbbggbb.",
    ".lbbbbmppmbbbbl.",
    ".llbbmmmmmmbbll.",
    "..lllbmmmmblll..",
    "..kllllwwllllk..",
    ".kbklllwwlllkbk.",
    ".kkbllllllllbkk.",
    ".kbkbllllllbkbkk",
    ".kkkkbllllbkkkKk",
    "..kkkkkbbkkkkKkk",
    "...kkk....kkkkk.",
]
COCO_FLAG = [r + f for r, f in zip(COCO_SIT, ["sFfff", "sffff", "sfffF"] + ["s...."] * 8 + ["....."] * 5)]
COCO_NAP = [""] * 6 + [
    "..k..rrrrrr..k....",
    "..kkrrrrrrrrkk....",
    "..kbyyyyyyyybk.kk.",
    ".kbknnnnnnnnkbkkkk",
    ".kbbkbkbbkbkbbkbkk",
    ".bbnnbbbbbbnnbbkbk",
    ".lbbbbmppmbbbblkkk",
    "kkllbmmmmmmblkKkkk",
    "kKkkkkkllkkkkkkkk.",
    ".kkkkkkkkkkkkkk...",
]


def coconut():
    def cat(rows):
        c = Cv(23, 18)
        c.stamp(1, 1, rows, COCO_PAL)
        return c.outline()
    save("coconut", [("nap", cat(COCO_NAP)), ("sit", cat(COCO_SIT)), ("flag", cat(COCO_FLAG))], trim=True)

    def zzz(rows):                                                     # sleep letters: a small low z, then a bigger higher Z
        c = Cv(10, 10)
        c.stamp(1, 1, rows, {"z": "#ffffff"})
        return c.outline()
    save("zzz", [("a", zzz(["", "", "", "", "zzzz", "..z.", ".z..", "zzzz"])),
                 ("b", zzz(["...zzzzz", "......z.", ".....z..", "....z...", "...zzzzz"]))])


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
    # Uniform density makes the field repeat vertically without the old top-heavy belts. A third twinkle.
    width, height = 256, 128
    r, steady, tw = random.Random(2), Cv(width, height), [Cv(width, height), Cv(width, height)]
    for i, point in enumerate(r.sample(range(width * height), round(100 * height / 52))):
        y, x = divmod(point, width)
        st = tw[i % 2] if i % 3 == 0 else steady
        st.px(x, y, "#ffffff" if r.random() < .2 else "#cfd6ff" if r.random() < .6 else "#8f9bd0")
    save("stars", steady)
    save("stars-tw", list(zip("ab", tw)))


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
    r, f = random.Random(5), Cv(W, 50)                                # Karl: a bank on the horizon, behind the hills
    f.rect(0, 11, W, 39, "#e3e9f1")
    x = 0
    while x < W:
        rx, ry, cy = r.randrange(7, 15), r.randrange(4, 9), 11 + r.randrange(-1, 3)
        for dx in (-W, 0, W):
            f.ell(x + dx, cy, rx, ry, "#e3e9f1")
        x += rx
    for x in range(W):
        f.px(x, f.top(x), "#f7f9fc"); f.px(x, f.top(x) + 1, "#f7f9fc")
    for _ in range(26):
        x, y = r.randrange(W), r.randrange(15, 49)
        for i in range(r.randrange(8, 24)):
            f.px((x + i) % W, y, "#d2dbe7")
    save("fog", f, phased=True)

    r, ff = random.Random(12), Cv(W, 74)                              # wisps in front of both street levels, gaps between
    for _ in range(26):
        cx, cy, rx, ry = r.randrange(W), r.randrange(4, 70), r.randrange(14, 38), r.randrange(2, 5)
        for dx in (-W, 0, W):
            ff.ell(cx + dx, cy, rx, ry, "#e3e9f1")
            ff.ell(cx + dx + r.randrange(-6, 7), cy - 1, rx * .6, max(1, ry - 1.5), "#f7f9fc", {"#e3e9f1"})
    save("fogfront", ff, phased=True)

    r, lc = random.Random(8), Cv(W, 30)                               # low ceiling: hangs over the elevated line
    lc.rect(0, 0, W, 17, "#c3cbd8")
    x = 0
    while x < W:
        rx = r.randrange(8, 16)
        for dx in (-W, 0, W):
            lc.ell(x + dx, 16 + r.randrange(0, 5), rx, r.randrange(4, 10), "#c3cbd8")
        x += rx
    for _ in range(20):
        x, y = r.randrange(W), r.randrange(2, 16)
        for i in range(r.randrange(8, 24)):
            lc.px((x + i) % W, y, "#b3bccb")
    for x in range(W):
        lc.px(x, lc.bottom(x), "#a3adbf"); lc.px(x, lc.bottom(x) - 1, "#b3bccb")
    save("lowcloud", lc, phased=True)
    cap = Cv(W, 16)                                                   # ceiling texture without the scalloped underside
    cap.blit(lc, 0, 0)
    save("lowcloud-cap", cap, phased=True)

    def rain(sx, sy):
        r, c = random.Random(3), Cv(128, 64)
        for _ in range(80):
            x, y = r.randrange(128), r.randrange(64)
            for i in range(4):
                c.px((x - i // 2 + sx) % 128, (y + i + sy) % 64, "#b8cbe6")
        return c
    save("rain", [("a", rain(0, 0)), ("b", rain(-6, 13))])

    def splash(seed):                                                  # raindrops bouncing off the deck and the street
        r, c = random.Random(seed), Cv(96, 3)
        for x in range(3, 96, 8):
            x += r.randrange(-2, 3)
            c.px(x, 2, "#dfe9f7"); c.px(x - 1, 1, "#dfe9f7"); c.px(x + 1, 1, "#dfe9f7")
            if r.random() < .5:
                c.px(x + r.choice((-2, 2)), 0, "#b8cbe6")
        return c
    save("splash", [("a", splash(1)), ("b", splash(2))])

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


# ---------------------------------------------------------------- far scenery: one view behind both street levels
# The sky runs down to HORIZON, where the bay meets the far shore; the hills stand in front of it, the rowhouses in
# front of the hills. BASE[sprite] is the sprite row that sits on the horizon; TOP[sprite] is a hill's scene row.

RAIL = [40, 84, 122]                                                 # first row below the wheels, per line
HORIZON = 50                                                         # the first row below the viaduct's girder
HILL_BOTTOM = 60                                                     # the rowhouses hide everything from this row down
BASE, TOP = {}, {}
SPOT = {}                                                            # sprite -> [(x, y)] where its red warning lights go
CROWN = [(2, 2), (1, 4), (1, 4), (0, 6), (0, 6)]                     # Salesforce crown rows: (first cell, cells), cells 2 px wide
WATER, WATER_HI = "#4477a8", "#6d9bc6"


def skyline():
    H = 36                                                            # tops show above the viaduct, feet on the far shore
    r, c, x = random.Random(11), Cv(256, H), 0
    while x < 256:
        w = r.randrange(10, 24)
        if 256 - x - w < 9:
            w = 256 - x
        h, wall = r.randrange(17, 34), r.choice(["#7f93b5", "#6f84a8", "#8ea1c0", "#64799d"])
        c.rect(x, H - h, w, h, wall); c.rect(x, H - h, 1, h, tone(wall, 1.12)); c.rect(x + w - 1, H - h, 1, h, tone(wall, .85))
        c.rect(x, H - h, w, 1, tone(wall, 1.12))
        for wy in range(H - h + 2, H - 1, 3):
            for wx in range(x + 2, x + w - 2, 3):
                q = r.random()
                if q < .55:
                    c.px(wx, wy, WIN if q < .3 else tone(wall, .72))
        if r.random() < .35:
            c.rect(x + w // 2, H - h - 3, 1, 3, tone(wall, .8))
        elif r.random() < .4:
            c.rect(x + 2, H - h - 2, w - 4, 2, tone(wall, .92))
        x += w
    save("skyline-tile", c, phased=True)
    save_dim("skyline-tile", c, 41)
    BASE["skyline-tile"] = H

    # 945 Market Street: a low wide block with a glass front in a blue frame, drawn between two taller neighbours
    # so it is never the tallest on its stretch of skyline.
    r, c, H = random.Random(45), Cv(44, 30), 30
    for x0, w, h, wall in ((0, 10, 30, "#6f84a8"), (34, 10, 27, "#8ea1c0")):
        c.rect(x0, H - h, w, h, wall); c.rect(x0, H - h, 1, h, tone(wall, 1.12)); c.rect(x0 + w - 1, H - h, 1, h, tone(wall, .85))
        c.rect(x0, H - h, w, 1, tone(wall, 1.12))
        for wy in range(H - h + 2, H - 1, 3):
            for wx in range(x0 + 2, x0 + w - 2, 3):
                q = r.random()
                if q < .55:
                    c.px(wx, wy, WIN if q < .3 else tone(wall, .72))
    STONE, FRAME = "#cfd3da", "#1b5fae"
    c.rect(10, 7, 24, 23, STONE); c.rect(10, 7, 24, 1, tone(STONE, 1.08)); c.rect(33, 7, 1, 23, tone(STONE, .85))
    c.rect(12, 7, 20, 23, FRAME); c.rect(12, 7, 20, 1, tone(FRAME, 1.25))
    c.rect(14, 8, 7, 2, GOLD)                                          # the sign: a yellow bar, no letters
    c.rect(13, 11, 17, 19, "#2a4a78")                                  # mullions, then the panes
    for py in range(11, 30, 4):
        for px_ in (13, 19, 25):
            c.rect(px_, py, 5, 3, WIN if r.random() < .85 else DARKWIN)
    save("office945", c, phased=True)
    BASE["office945"] = H

    r, c = random.Random(3), Cv(192, 8)                               # the bay, along the horizon
    c.rect(0, 0, 192, 8, WATER); c.rect(0, 0, 192, 1, tone(WATER, .88))
    for _ in range(40):
        c.rect(r.randrange(188), r.randrange(1, 8), r.randrange(2, 5), 1, WATER_HI)
    save("bay", c, phased=True)
    BASE["bay"] = 0


def sag(x, x_top, x_end, y_top, y_end):
    """A side-span cable: steep at the tower top, flattening into the deck, so it hangs below the straight line."""
    t = (x - x_top) / (x_end - x_top)
    return y_end - (y_end - y_top) * (1 - t) ** 2


def goldengate():
    WY = HORIZON - 5                                                  # waterline row; the deck stays above the viaduct
    c = Cv(200, WY + 3)
    RD, RH, RS = "#c5452f", "#e0624a", "#9c3324"
    c.poly([(0, WY + 3), (0, 11), (8, 9), (20, 15), (30, 23), (40, 31), (50, 42), (58, WY + 3)], "#5f7d58")
    c.poly([(0, WY + 3), (0, 20), (10, 22), (22, 27), (30, 33), (40, 44), (46, WY + 3)], "#4f6b4a")
    c.poly([(164, WY + 3), (174, 40), (182, 31), (190, 26), (200, 24), (200, WY + 3)], "#6b8560")
    c.poly([(176, WY + 3), (184, 39), (192, 32), (200, 30), (200, WY + 3)], "#57704f")
    t1, t2, side, top, deck = 62, 148, 24, 2, 24                      # towers 4 wide; side spans a quarter of the main
    mid, half = (t1 + 4 + t2) / 2, (t2 - t1 - 4) / 2
    for x in range(t1 - side, t2 + 4 + side):                         # cable, then suspenders down to the deck
        if x < t1:
            y = sag(x + .5, t1, t1 - side, top, deck)
        elif x >= t2 + 4:
            y = sag(x + .5, t2 + 4, t2 + 4 + side, top, deck)
        else:                                                         # main span: parabola down to just above the deck
            y = deck - 1 - (deck - 1 - top) * ((x + .5 - mid) / half) ** 2
        y = max(top, round(y))
        if x % 5 == 0 and y < deck:
            c.rect(x, y + 1, 1, deck - y, "#d98a78")
        c.px(x, y, RD); c.px(x, min(y + 1, deck), RD)
    c.rect(10, deck + 1, 180, 2, RS); c.rect(10, deck + 1, 180, 1, RD)
    for x in range(14, 190, 8):                                        # deck lamps, lit from dusk
        c.px(x, deck + 1, GGLAMP)
    for tx in (t1, t2):
        c.rect(tx, 1, 4, WY, RD); c.rect(tx, 1, 1, WY, RH); c.rect(tx + 3, 1, 1, WY, RS)
        for by in (4, 10, 16, 21, 32, 39):
            c.rect(tx, by, 4, 1, RS)
        c.rect(tx - 1, 0, 6, 1, RH)
        c.rect(tx - 2, WY - 2, 8, 5, "#8d8468"); c.rect(tx - 2, WY - 2, 8, 1, "#b9b2a2")
    save("goldengate", c, phased=True)
    BASE["goldengate"] = WY
    SPOT["goldengate"] = [(t1 + 1, -1), (t2 + 1, -1)]

    s = Cv(36, 9)                                                     # sea lions on a small pier
    s.rect(4, 4, 28, 2, "#8a6b4a"); s.rect(4, 4, 28, 1, "#a8875f")
    for px_ in (6, 17, 29):
        s.rect(px_, 6, 1, 3, "#5c4630")
    for x, up in ((7, 1), (15, 2), (23, 1)):
        s.rect(x, 2, 5, 2, "#6b4a35"); s.rect(x + 4, 2 - up, 2, up + 1, "#7d5a42"); s.px(x + 5, 2 - up, "#4a3224"); s.px(x - 1, 3, "#6b4a35")
    save("sealions", s, phased=True)
    BASE["sealions"] = 0                                              # lions just under the girder, pier out on the water


def baybridge():
    WY = HORIZON - 7
    c = Cv(200, WY + 3)
    T, TH, TS = "#8b94a6", "#aab3c2", "#6d7488"
    c.poly([(164, WY + 3), (170, 40), (176, 29), (182, 20), (192, 16), (200, 18), (200, WY + 3)], "#5f7d58")
    c.poly([(172, WY + 3), (180, 30), (188, 23), (200, 22), (200, WY + 3)], "#4f6b4a")
    c.rect(0, 22, 8, WY - 19, "#9aa2b5"); c.rect(0, 22, 8, 1, "#c5cbd8"); c.rect(7, 23, 1, WY - 20, "#7d859a")
    towers, anchor = (30, 74, 118, 162), 96
    pts = [(6, 22)] + [(t + 1, 3) for t in towers[:2]] + [(anchor, 21)] + [(t + 1, 3) for t in towers[2:]] + [(178, 22)]

    def cable(x):
        for (xa, ya), (xb, yb) in zip(pts, pts[1:]):
            if xa <= x <= xb:
                if ya == yb:                                         # tower to tower: parabola sagging to the deck
                    m, hw = (xa + xb) / 2, (xb - xa) / 2
                    return 20 - 17 * ((x - m) / hw) ** 2
                return sag(x, xa, xb, ya, yb) if ya < yb else sag(x, xb, xa, yb, ya)
        return None
    for x in range(6, 179):
        y = round(cable(x))
        if x % 4 == 0 and y < 21:
            c.rect(x, y + 1, 1, 21 - y, BAYLIGHT)
        c.px(x, y, T)
    c.rect(4, 22, 176, 1, TH); c.rect(4, 23, 176, 1, TS); c.rect(4, 24, 176, 1, T)
    for tx in towers:
        c.rect(tx, 2, 3, WY - 1, T); c.rect(tx, 2, 1, WY - 1, TH)
        for by in range(5, WY - 3, 4):
            c.px(tx + 1, by, TS)
        c.rect(tx - 1, WY - 2, 5, 5, "#9aa2b5"); c.rect(tx - 1, WY - 2, 5, 1, "#c5cbd8")
    c.rect(anchor - 2, 19, 5, WY - 16, "#9aa2b5"); c.rect(anchor - 2, 19, 1, WY - 16, "#c5cbd8")
    save("baybridge", c, phased=True)
    save_dim("baybridge", c, 21, share=.35, color=BAYLIGHT, off=T, whole=False)   # the Bay Lights shimmer
    BASE["baybridge"] = WY
    SPOT["baybridge"] = [(t + 1, 1) for t in towers]


def towers():
    H = HORIZON - 1
    c, wall = Cv(27, H), "#d7dbe2"                                    # Transamerica Pyramid
    c.rect(13, 0, 1, 6, "#aab2c0")
    for y in range(6, H):
        hw = .5 + (y - 6) * 12.5 / (H - 6)
        x0, x1 = round(13.5 - hw), round(13.5 + hw)
        c.rect(x0, y, x1 - x0, 1, wall if y % 2 else "#a7b1c2")
        c.px(x1 - 1, y, "#8f9bb0")
        if 16 <= y <= 27:
            c.px(x0 - 1, y, "#c3c9d4"); c.px(x1, y, "#9aa6ba")
    for x, y in ((11, 21), (15, 27), (10, 31), (17, 33), (13, 35), (8, 39), (19, 41), (12, 45), (16, 49)):
        c.px(x, y, WIN)
    save("transamerica", c, phased=True)
    BASE["transamerica"] = H
    SPOT["transamerica"] = [(13, 0)]

    c, G, GH, GS = Cv(16, H + 1), "#8fb7d6", "#b9d8ec", "#6a94b8"     # Salesforce Tower; the mod lights its crown
    for y, (left, wide) in enumerate(CROWN):
        c.rect(2 + 2 * left, y, 2 * wide, 1, WIN if y < 4 else GH)
    c.rect(2, 5, 12, H - 4, G); c.rect(2, 5, 3, H - 4, GH); c.rect(11, 5, 3, H - 4, GS)
    for y in range(7, H + 1, 3):
        c.rect(2, y, 12, 1, "#7ea8c9")
    for x, y in ((6, 12), (9, 18), (5, 24), (8, 30), (10, 35), (6, 41), (9, 47)):
        c.px(x, y, WIN)
    save("salesforce", c, phased=True)
    BASE["salesforce"] = H + 1

    c = Cv(46, 22)                                                    # six jets in a delta
    for x, y in ((36, 10), (28, 6), (28, 14), (20, 2), (20, 10), (20, 18)):
        c.rect(x - 12, y, 12, 1, "#e6ebf2"); c.rect(x - 16, y, 4, 1, "#c6d0de")
        c.rect(x, y, 5, 1, "#22407a"); c.px(x + 5, y, "#f2c14e"); c.px(x + 1, y - 1, "#22407a"); c.px(x + 1, y + 1, "#22407a"); c.px(x, y - 1, "#f2c14e")
    save("jets", c)


# ---------------------------------------------------------------- hills (behind the rowhouses, in front of the bay)

GRASS, GRASS_LO, GRASS_HI, PATH = "#5b7f52", "#466b45", "#7a9c62", "#b9b79c"
HOUSE = ["#e8a0a8", "#f2d08a", "#9fd3c7", "#b9a6e0", "#a8c8f0", "#f4b183", "#e9c7a0", "#c9d8a0", "#f6efe2"]
ROOF = ["#6b5a7a", "#8a4b3c", "#59627c", "#7a5a33"]


def hillside(w, top, prof, seed, wild=0):
    """A hill of stacked little houses, trees and stairways. `top` is the scene row of the sprite's first row and
    prof(x) the ground's scene row; ground above scene row `wild` stays green. -> (canvas, ground row per column)"""
    r, c = random.Random(seed), Cv(w, HILL_BOTTOM - top)
    g = [min(c.h, max(0, round(prof(x) - top))) for x in range(w)]
    for x in range(w):
        c.rect(x, g[x], 1, c.h - g[x], GRASS)
        c.px(x, g[x], GRASS_HI)
    for _ in range(w // 6):
        x = r.randrange(w)
        c.ell(x, g[x] + r.randrange(3, 16), r.randrange(3, 8), r.randrange(1, 3), GRASS_LO, {GRASS})

    def tree(x, yb):
        if r.random() < .4:                                            # cypress
            c.rect(x + 1, yb - 5, 1, 5, "#2a6b45"); c.rect(x, yb - 3, 1, 3, "#226b3f"); c.px(x + 2, yb - 2, "#226b3f")
        else:
            c.ell(x + 2, yb - 2.5, 2.4, 2.2, "#2f8a52"); c.px(x + 1, yb - 4, "#4fb873"); c.px(x + 2, yb - 1, "#226b3f")

    for yb in range(c.h - 1 - seed % 3, 3, -5):                        # terraces, lowest first
        x = r.randrange(0, 5)
        while x < w - 7:
            hw, hh = r.randrange(4, 7), r.randrange(3, 5)
            on_hill = all(g[xx] <= yb - 1 for xx in range(x, x + hw))
            crest = min(g[x:x + hw]) > yb - hh - 4                     # only sky above: keep the skyline calm
            q = r.random()
            if not on_hill:
                pass
            elif yb + top < wild or q > .78 or (crest and q > .45):
                tree(x, yb)
            elif q < .66:
                wall, roof = r.choice(HOUSE), r.choice(ROOF)
                c.rect(x, yb - hh, hw, hh, wall); c.rect(x + hw - 1, yb - hh, 1, hh, tone(wall, .82))
                c.rect(x, yb - hh - 1, hw, 1, roof)
                if hw % 2 and r.random() < .6:
                    c.rect(x + 1, yb - hh - 2, hw - 2, 1, roof)
                win = WIN if r.random() < .5 else DARKWIN              # same glass in both windows and a door at
                c.px(x + 1, yb - hh + 1, win)                          # one side, or the house reads as a face
                if hw > 4:
                    c.px(x + 3, yb - hh + 1, win)
                c.px(x + hw - 2, yb - 1, tone(wall, .55))
            else:                                                      # a stairway up to the next terrace
                for i in range(5):
                    c.px(x + i, yb - i, PATH); c.px(x + i + 1, yb - i, PATH)
            x += hw + r.randrange(1, 4)
    return c, g


def hills():
    def put(name, c, top):
        save(name, c, phased=True)
        save_dim(name, c, 60 + len(TOP))
        TOP[name] = top

    def low(x):                                                       # a rolling hillside, tileable; its valleys show the bay
        u = math.tau * x / 256
        return 51.5 + 6.5 * math.cos(u - math.tau * 230 / 256) + 2 * math.sin(3 * u + 1)
    put("hill-low", hillside(256, 42, low, 7)[0], 42)

    w, cx = 176, 88                                                   # Sutro Tower's hill: crests above the viaduct
    c, g = hillside(w, 2, lambda x: 62 - 32 * math.sin(math.pi * x / w) ** 1.15 + 1.2 * math.sin(x / 7), 5, wild=37)
    band = lambda y: "#d2553f" if (y // 3) % 2 == 0 else "#eef1f6"
    ox, oy = cx - 24, g[cx] - 26                                      # the tower's feet stand on the crest
    SPOT["sutro"] = [(ox + 24, oy - 1)]
    for (xa, ya, xb, yb) in ((18, 27, 22, 15), (30, 27, 26, 15), (22, 15, 20, 6), (26, 15, 28, 6)):
        n = abs(yb - ya)
        for i in range(n + 1):
            x, y = round(xa + (xb - xa) * i / n), round(ya + (yb - ya) * i / n)
            c.px(ox + x, oy + y, band(y)); c.px(ox + x + 1, oy + y, band(y))
    for x0, y, bw in ((19, 6, 12), (21, 10, 8), (22, 15, 6), (20, 21, 10)):
        c.rect(ox + x0, oy + y, bw, 1, "#eef1f6")
    for x, y0 in ((20, 2), (24, 0), (28, 2)):
        for y in range(y0, 6):
            c.px(ox + x, oy + y, band(y + 1))
    put("sutro", c, 2)

    w, cx = 150, 84                                                   # Telegraph Hill with Coit Tower: steep on the bay side
    prof = lambda x: 62 - 31 * math.sin(math.pi * (x / w) ** 1.25) ** 1.1 + 1.1 * math.sin(x / 5)
    c, g = hillside(w, 14, prof, 4, wild=36)
    ox, oy = cx - 33, g[cx] - 15
    R = lambda x, y, rw, rh, col: c.rect(ox + x, oy + y, rw, rh, col)
    R(30, 3, 6, 13, "#ece6d6"); R(31, 3, 1, 13, "#f8f4ea"); R(33, 4, 1, 12, "#d2cab6"); R(35, 3, 1, 13, "#bdb6a2")
    R(29, 2, 8, 1, "#f8f4ea"); R(30, 4, 6, 2, "#ece6d6")
    for x in (31, 33):
        c.px(ox + x, oy + 5, "#8d8468")
    put("coit", c, 14)


# ---------------------------------------------------------------- near scenery

def tiles():
    c = Cv(192, 44)                                                   # viaduct: rail, deck, braced steel girder, two piers
    ST, STH, STL = "#56607a", "#7d87a0", "#3f4860"
    c.rect(0, 0, 192, 1, "#c9cfda"); c.rect(0, 1, 192, 1, "#dfe4ee"); c.rect(0, 2, 192, 2, "#b9bfcc")
    for x in range(0, 192, 8):
        c.px(x, 0, "#8e96aa")
    c.rect(0, 4, 192, 1, STL); c.rect(0, 5, 192, 4, ST); c.rect(0, 9, 192, 1, STL)
    for x in range(0, 192, 6):                                         # per 6 px panel: a stiffener, then an X brace
        c.rect(x, 5, 1, 4, STL)
        for i in range(4):
            c.px(x + 1 + i, 5 + i, STH); c.px(x + 4 - i, 5 + i, STH)
    for x in (30, 126):
        c.rect(x, 10, 6, 34, "#9aa2b5"); c.rect(x, 10, 2, 34, "#c5cbd8"); c.rect(x + 5, 10, 1, 34, "#7d859a")
        for i, reach in enumerate((9, 6, 4, 3, 2)):                    # arched brackets up to the girder
            c.rect(x - reach, 10 + i, reach, 1, ST); c.rect(x + 6, 10 + i, reach, 1, ST)
            c.px(x - reach, 10 + i, STL); c.px(x + 5 + reach, 10 + i, STL)
        c.rect(x - 1, 42, 8, 2, "#8e96aa")
    save("viaduct", c, phased=True)

    c = Cv(192, 3)                                                    # street with embedded rail
    c.rect(0, 0, 192, 1, "#9aa2b5"); c.rect(0, 1, 192, 2, "#3d4258")
    for x in range(0, 192, 12):
        c.rect(x, 1, 5, 1, "#f2c14e")
    save("street", c, phased=True)

    r, c = random.Random(14), Cv(192, 3)                              # wet shine on the street while it rains
    for _ in range(30):
        x, y = r.randrange(192), r.randrange(1, 3)
        for i in range(r.randrange(3, 9)):
            c.px((x + i) % 192, y, "#7c8db5")
    for _ in range(12):
        c.px(r.randrange(192), r.randrange(0, 2), "#c9d6ee")
    save("wet-street", c, phased=True)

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

    c = Cv(128, 5)                                                    # platform edges, drawn in front of the wheels
    c.rect(0, 0, 128, 5, "#d8c9a8"); c.rect(0, 0, 128, 1, "#f3e7c8"); c.rect(0, 1, 128, 1, "#f2c14e"); c.rect(0, 4, 128, 1, "#b9ad90")
    save("platform-el", c, phased=True)
    c = Cv(137, 4)                                                    # a low boarding island on the street
    c.rect(0, 0, 137, 4, "#a9b0c0"); c.rect(0, 0, 137, 1, "#d5dae4"); c.rect(0, 1, 137, 1, "#f2c14e"); c.rect(0, 3, 137, 1, "#7d859a")
    save("platform-street", c, phased=True)
    c = Cv(136, 5)                                                    # the subway's (underground: not phased)
    c.rect(0, 0, 136, 5, "#b9bfcc"); c.rect(0, 0, 136, 1, "#dfe4ee"); c.rect(0, 1, 136, 1, "#f2c14e"); c.rect(0, 4, 136, 1, "#8e96aa")
    save("platform-sub", c)

    # one lamp going dim for a moment: laid over a street lamp's globe, a canopy lamp, a tunnel lamp
    for name, w, h, col, phased in (("dip-lamp", 3, 2, "#8e8a78", True), ("dip-canopy", 2, 1, "#8e8a78", True), ("dip-tunnel", 4, 2, "#6a6272", False)):
        c = Cv(w, h)
        c.rect(0, 0, w, h, col)
        save(name, c, phased=phased)
    c = Cv(1, 1)
    c.px(0, 0, RED)
    save("beacon", c)                                                 # aircraft warning light


TRIM = "#f6efe2"


def window(c, x, y, w, h, r):
    c.rect(x, y, w, h, WIN if r.random() < .6 else DARKWIN)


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
    def lot(seed, fn):                                                # transparent above the roofs: the hills show there
        r, c = random.Random(seed), Cv(40, 39)
        fn(c, r)
        return c
    plan = [
        lambda c, r: (gable(c, 0, 20, 28, "#e8a0a8", "#7a3a48", r), gable(c, 20, 20, 26, "#f2d08a", "#35506e", r)),
        lambda c, r: (flat(c, 0, 20, 31, "#9fd3c7", "#7a3a48", r), flat(c, 20, 20, 28, "#b9a6e0", "#3b2a2a", r)),
        lambda c, r: shop(c, 28, "#e6e0c8", ("#2f7de1", "#f6efe2"), ("#22344a", "#f2c14e"), "#35506e", r),
        lambda c, r: (gable(c, 0, 20, 26, "#a8c8f0", "#b5392f", r), gable(c, 20, 20, 29, "#f4b183", "#2f5d4a", r)),
        lambda c, r: (flat(c, 0, 22, 31, "#e9c7a0", "#2f5d4a", r), gable(c, 22, 18, 26, "#c9d8a0", "#7a3a48", r)),
        lambda c, r: shop(c, 28, "#f1dcc0", ("#d9423a", "#f6efe2"), ("#f6efe2", "#7a5a33"), "#7a3a48", r, bakery=True),
    ]
    t = Cv(240, 39)                                                   # six lots; the last is the sourdough bakery
    for i, fn in enumerate(plan):
        t.blit(lot(30 + i, fn), i * 40, 0)
    save("rowhouses", t, phased=True)
    save_dim("rowhouses", t, 77)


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

    c = Cv(34, 20)                                                    # parked Waymo Jaguar I-Pace: roof sensor dome, fender pod
    c.stamp(1, 1, WAYMO, WAYMO_PAL)
    save("waymo", c.outline(), phased=True, trim=True)


WAYMO_PAL = {"W": "#f1f3f6", "w": "#cdd3dd", "v": "#e2e6ec", "K": "#1c2233", "k": "#2a2d40", "c": "#3d4458", "s": "#3a4a6a",
             "G": "#22304a", "B": "#35a0f0", "r": "#e2463f", "h": "#dff1ff", "t": "#262a3a", "n": "#8e96aa"}
WAYMO = [                                                             # faces right; lidar cap, blue-banded dome, saucer
    "..............vWWv..............",
    "..............KssK..............",
    "............KKsKKsKK............",
    "...........BBBBBBBBBB...........",
    "......vWWWWWWWWWWWWWWWKsKsKv....",
    ".......wwwwwwwwwwwwwwwwKKKw.....",
    ".......vWWWWWWWWWWWWWWv.........",
    "......vWWGGGGGKGGGGGGGGv........",
    ".....vWWGGGGGGKGGGGGGGGGv.......",
    "....vWWWGGGGGGKGGGGGGGGGGv.vWK..",
    "...WWWWWWWWWWWWWWWWWWWWWWWWWWWv.",
    "..rWWWWWWWWWWWWWWWWWWWWWWWWWWWWh",
    "..KWWWWWWWWWWWWWWWWWWWWWWWWWWWWW",
    "..KWWWWtttWWWWWWWWWWWWWtttWWWWWK",
    "...wKKtkkktKKKKKKKKKKKtkkktKKwK.",
    "......tknkt...........tknkt.....",
    "......tkkkt...........tkkkt.....",
    ".......ttt.............ttt......",
]


BOARD_H = 18                                                         # three rows of 6: room under the bottom row's text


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
    c.rect(1, 0, 62, BOARD_H + 1, "#3a3f52"); c.rect(2, 0, 60, BOARD_H, "#0d0f14")   # departure board frame; the mod draws the rows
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

    def bulkhead(k):                                                  # subway tail bulkhead: a red stop light over
        c = Cv(6, 29)                                                 # amber markers that flash in turn
        c.rect(0, 0, 4, 29, "#3a3f58"); c.rect(3, 0, 1, 29, "#4a4f6a")
        for y in range(10, 22):
            c.rect(4, y, 2, 1, "#f2c14e" if (y // 2) % 2 == k else O)
        c.rect(4, 6, 2, 2, RED)
        return c
    save("bulkhead", [("a", bulkhead(1)), ("b", bulkhead(0))], flip=True)


GLYPHS = {"H": "101101111101101", "A": "010101111101101", "P": "110101110100100", "Y": "101101010010010",
          "N": "101111111111101", "E": "111100110100111", "W": "101101111111101", "R": "110101110101101"}


def seasons():
    def sag(x, period, depth):
        t = (x % period) / period
        return round(depth * 4 * t * (1 - t))

    def lanterns(k):                                                  # lunar new year: lantern string, glowing in turn
        c = Cv(192, 9)
        for x in range(192):
            c.px(x, sag(x, 32, 3), "#5a2420")
        for i, x in enumerate(range(8, 192, 16)):
            y, on = sag(x, 32, 3) + 1, i % 2 == k
            c.px(x, y, "#f2c14e"); c.rect(x - 1, y + 1, 3, 3, RED if on else "#b5392f"); c.px(x, y + 4, "#f2c14e"); c.px(x, y + 5, "#f2c14e")
            if on:
                c.px(x - 1, y + 1, "#ff9a8a")
        return c
    save("lunar", [("a", lanterns(0)), ("b", lanterns(1))], phased=True)

    def string(k):                                                    # winter: string lights along the viaduct, colours stepping along
        c = Cv(192, 6)
        for x in range(192):
            c.px(x, sag(x, 32, 3), "#3a3f52")
        for i, x in enumerate(range(4, 192, 8)):
            c.px(x, sag(x, 32, 3) + 1, (RED, GREEN, GOLD, BLUE)[(i + k) % 4])
        return c
    save("stringlights", [("a", string(0)), ("b", string(1))], phased=True)

    def tree(k):                                                      # winter: lit tree by the Ferry Building, twinkling
        c = Cv(13, 21)
        c.rect(6, 18, 1, 3, "#5a3a22")
        for top, half in ((2, 3), (7, 5), (12, 6)):
            c.poly([(6.5, top), (6.5 + half + .5, top + 7), (6.5 - half - .5, top + 7)], "#1f6a41")
            c.poly([(6.5, top), (6.5, top + 7), (6.5 - half - .5, top + 7)], "#2f8a52")
        for i, (x, y) in enumerate(((6, 5), (4, 8), (8, 10), (5, 12), (9, 14), (3, 16), (7, 17), (10, 17))):
            c.px(x, y, (RED, GOLD, BLUE, GOLD)[(i + k) % 4])
        star = LIT["hi"] if k else GOLD
        c.px(6, 1, star); c.px(6, 0, star); c.px(5, 1, GOLD); c.px(7, 1, GOLD)
        return c
    save("xmas-tree", [("a", tree(0)), ("b", tree(1))], phased=True)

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

def scene():
    h = lambda key: SHEETS[key]["h"]
    w = lambda key: SHEETS[key]["w"]
    it = lambda sprite, anchor, x, y, stage, **kw: {"sprite": sprite, "anchor": anchor, "x": x, "y": y, "stage": stage, **kw}
    on = lambda sprite, line: RAIL[line] - h(sprite)                 # y that stands a sprite on a line's rail
    shore = lambda sprite, anchor, x, **kw: it(sprite, anchor, x, HORIZON - BASE[sprite], "far", **kw)
    hill = lambda sprite, anchor, x, **kw: it(sprite, anchor, x, TOP[sprite], "back", **kw)
    far, back, plat, fore = [], [], [], []

    def frames(sheet, anchor, x, y, stage, ms, **kw):                # frames a and b shown in turn, `ms` each
        return {"frames": [f"{sheet}.a", f"{sheet}.b"], "frameMs": ms, "anchor": anchor, "x": x, "y": y, "stage": stage, **kw}

    def lights(base, ms):                                            # the item, then the overlays that switch some of its lights off
        keep = {k: v for k, v in base.items() if k != "sprite"}
        return [base, {**keep, "frames": [f"{base['sprite']}-dim.a", f"{base['sprite']}-dim.b"], "frameMs": ms, "show": "lit"}]

    def beacons(base, periods):                                      # red warning lights on an item's SPOTs
        return [{**base, "sprite": "beacon", "y": base["y"] + sy, "show": "lit", "pulse": period,
                 "x": base["x"] + (w(base["sprite"]) - 1 - sx if base["anchor"] == "right" else sx)}
                for (sx, sy), period in zip(SPOT[base["sprite"]], periods)]

    clouds = (("a", "left", 180, 4), ("b", "right", 230, 7), ("c", "center", -270, 2),
              ("a", "center", 150, 12), ("b", "left", 430, 1), ("c", "right", 60, 15))
    far += [it(f"cloud.{f}", a, x, y, "far", show=f"cloud:{n + 1}") for n, (f, a, x, y) in enumerate(clouds)]
    far += [it("jets", "center", 170, 1, "far", show="season:fleetweek")]
    gg, bb = shore("goldengate", "left", 126, minW=900), shore("baybridge", "right", 126, minW=900)
    pyramid = shore("transamerica", "center", -170)
    far += [*lights(shore("skyline-tile", "tile", 0), [5200, 6900]),  # two periods: the patterns drift against each other
            shore("office945", "center", 160), shore("bay", "tile", 0),
            gg, *beacons(gg, (2900, 3300)),
            shore("sealions", "left", 200, minW=900),
            *lights(bb, 450), *beacons(bb, (3100, 2700, 3400, 3000)),
            pyramid, *beacons(pyramid, (3200,)),
            shore("salesforce", "center", 142)]
    for color, x, y in (("red", -112, -3), ("gold", 48, 3), ("blue", 186, -6)):
        far += [{"frames": [f"firework.{color}-a", f"firework.{color}-b"], "anchor": "center", "x": x, "y": y, "stage": "far",
                 "show": "party", "frameMs": 450}]

    under = RAIL[0] + 5                                              # first row below the deck slab: buildings start here
    girder = RAIL[0] + 10                                            # first row below the viaduct's girder
    sutro = hill("sutro", "left", 270, minW=1100)
    back += [*lights(hill("hill-low", "tile", 0), [6400, 8300]),
             *lights(sutro, [5600, 7700]), *beacons(sutro, (3000,)),
             *lights(hill("coit", "right", 276, minW=1100), [6100, 4700]),
             *lights(it("rowhouses", "tile", 0, under, "back"), [4400, 5900]),
             frames("lunar", "tile", 0, girder, "back", 900, show="season:lunar", animate="lit"),
             frames("stringlights", "tile", 0, girder, "back", 500, show="season:winter", animate="lit"),
             it("banner-newyear", "left", 250, girder + 2, "back", show="season:newyear"),
             it("banner-newyear", "right", 250, girder + 2, "back", show="season:newyear"),
             it("viaduct", "tile", 0, RAIL[0], "back"),
             it("street", "tile", 0, RAIL[1], "back"),
             it("wet-street", "tile", 0, RAIL[1], "back", show="rain"),
             it("ground", "tile", 0, RAIL[1] + 3, "back"),
             it("tunnel", "tile", 0, RAIL[2] - 29, "back"),
             it("dip-tunnel", "left", 36, RAIL[2] - 27, "back", dip=9700),      # the tunnel tile's lamps are at 36 + 96 n
             it("dip-tunnel", "left", 36 + 96 * 8, RAIL[2] - 27, "back", dip=12100)]
    back += [it("tree.plain", "left", 146, on("tree.plain", 1), "back"),
             it("tree.parrots", "left", 278, on("tree.parrots", 1), "back"),
             it("tree.plain", "right", 150, on("tree.plain", 1), "back"),
             it("tree.plain", "right", 262, on("tree.plain", 1), "back"),
             it("waymo", "left", 238, on("waymo", 1), "back")]
    back += [it("barn-cable", "left", 0, under, "back"),
             it("barn-streetcar", "right", 0, under, "back"),
             it("shed", "left", 2, on("shed", 0), "back"),
             it("shed", "right", 2, on("shed", 0), "back", flip=True),
             it("cabin", "left", 126, on("cabin", 0), "back"),
             it("dispatcher", "left", 131, on("cabin", 0) + 5, "back"),
             frames("bulkhead", "left", 0, RAIL[2] - h("bulkhead"), "back", 700),
             frames("bulkhead", "right", 0, RAIL[2] - h("bulkhead"), "back", 700, flip=True)]
    wing = -8 - w("ferry-wing")                                      # wings butt against the 17 px tower
    sub = -w("subway-wing")
    back += [it("ferry-wing", "center", wing, under, "back"),
             it("ferry-wing", "center", 9, under, "back", flip=True),
             it("canopy", "center", wing, on("canopy", 0), "back"),
             it("canopy", "center", 9, on("canopy", 0), "back", flip=True),
             it("dip-canopy", "center", wing + 56, on("canopy", 0) + 4, "back", show="lit", dip=8300),
             it("dip-canopy", "center", 9 + w("canopy") - 58, on("canopy", 0) + 4, "back", show="lit", dip=10900),
             it("ferry-tower", "center", -8, 0, "back"),
             it("subway-wing", "center", sub, RAIL[2] - h("subway-wing"), "back"),
             it("subway-wing", "center", 0, RAIL[2] - h("subway-wing"), "back", flip=True)]
    # The platform edges at the Ferry Building stand in front of the trains' wheels (the doors open towards us).
    edge = [h("platform-el"), h("platform-street"), h("platform-sub")]
    plat += [it("platform-el", "center", wing, RAIL[0] - edge[0], "platform", line=0),
             it("platform-el", "center", 9, RAIL[0] - edge[0], "platform", line=0),
             it("platform-street", "center", 1 - w("platform-street"), RAIL[1] - edge[1], "platform", line=1),
             it("platform-street", "center", 0, RAIL[1] - edge[1], "platform", line=1),
             it("platform-sub", "center", sub, RAIL[2] - edge[2], "platform", line=2),
             it("platform-sub", "center", 0, RAIL[2] - edge[2], "platform", line=2)]
    back += [it("pumpkins", "center", -90, RAIL[0] - edge[0] - h("pumpkins"), "back", show="season:halloween"),
             it("pumpkins", "center", 60, RAIL[0] - edge[0] - h("pumpkins"), "back", show="season:halloween"),
             it("pumpkins", "center", -60, RAIL[2] - edge[2] - h("pumpkins"), "back", show="season:halloween"),
             frames("xmas-tree", "center", -22, on("xmas-tree", 1) - edge[1], "back", 700, show="season:winter", animate="lit")]
    for n, (anchor, x) in enumerate((a, x) for a in ("left", "right") for x in (136, 338)):
        fore += [it("lamp", anchor, x, on("lamp", 1), "fore"),
                 it("dip-lamp", anchor, x + 1, on("lamp", 1) + 1, "fore", show="lit", dip=(7300, 9100, 11300, 12700)[n]),
                 it("pride-flag", anchor, x + (3 if anchor == "left" else -5), on("lamp", 1) + 3, "fore", show="season:pride")]
    coco = {"x": 5, "y": on("coconut.sit", 1) - edge[1]}             # on the island, right of the door, between two stopped trains

    return {
        "h": 125,
        "lines": [{"railY": y} for y in RAIL],
        "trains": [["bart-classic", "bart-new"], ["cablecar", "fline"], ["muni-red", "muni-orange"]],
        # extra cars behind a lead, one per helper, `gap` art px behind the vehicle in front: car k is
        # sheets[k % len(sheets)]; a streetcar is followed by other PCC paints and a cable car by its own trailer
        "cars": {
            "bart-classic": {"sheets": ["bart-classic-car"], "gap": 0},
            "bart-new": {"sheets": ["bart-new-car"], "gap": 0},
            "cablecar": {"gap": 0},
            "fline": {"gap": 3},
            "muni-red": {"sheets": ["muni-red-car"], "gap": 0},
            "muni-orange": {"sheets": ["muni-orange-car"], "gap": 0},
        },
        # the paints a streetcar, a cable car or the new BART train may wear: one is picked per agent run, by weight
        "liveries": {
            "fline": [{"name": n, "sheet": fline_sheet(n), "weight": 178, "recalls": RECALLS[n], "pcc": True} for n in PCC]
                     + [{"name": n, "sheet": fline_sheet(n), "weight": w, "recalls": RECALLS[n], "pcc": False} for n, (_, w) in ONEOFF.items()],
            "cablecar": [{"name": n, "sheet": cable_sheet(n), "weight": 60 if n.startswith("california") else 190,
                          "recalls": RECALLS[n], "trailer": trailer_sheet(n)} for n in CABLE],
            "bart-new": [{"name": n, "sheet": s, "weight": w, "recalls": RECALLS[n], "car": f"{s}-car"}
                         for n, s, w in (("bart-new", "bart-new", 3), ("barty", "bart-barty", 1))],
        },
        "center": {
            "tower": 8,
            "clock": {"x": -6, "y": 8},
            "coconut": coco,
            "zzz": {"x": coco["x"] + 11, "y": coco["y"] - 5},
            "boards": [{"x": wing + 2, "y": under, "w": 60, "h": BOARD_H}, {"x": 9 + w("ferry-wing") - 62, "y": under, "w": 60, "h": BOARD_H}],
            "signs": [{"x": -30, "y": 24}, {"x": -30, "y": 47}, {"x": -30, "y": 102}],
        },
        # the mod lights the crown itself (crown.js): center-anchored cells `cell` px wide, rows of (first cell, cells)
        "crown": {"x": 142 + 2, "y": HORIZON - BASE["salesforce"], "cell": 2, "rows": [list(r) for r in CROWN]},
        "sky": {
            "horizon": HORIZON, "sunArc": 36, "fogY": 14, "lowY": 0, "fogFrontY": 87 - h("fogfront"), "rainBottom": 87,
            "splash": [RAIL[0] - h("splash.a"), RAIL[1] - h("splash.a")],
            "bands": {
                "night":  ["#0b1026", "#101a3a", "#16224a", "#1c2a5a", "#243466", "#2c3d70"],
                "dawn":   ["#2a2f5e", "#4a3f78", "#8a5a8a", "#d07f7a", "#f2a56c", "#f9d28a"],
                "day":    ["#3f8fd8", "#56a3e4", "#6fb6ec", "#8cc8f2", "#a9d8f6", "#c6e6f9"],
                "golden": ["#4f7fc0", "#7f8fc8", "#c79aa8", "#f0a070", "#f7b860", "#fbd98a"],
                "dusk":   ["#1b1f3b", "#2a2a55", "#4a3468", "#84466f", "#c9645f", "#f0955a"],
            },
        },
        "items": far + back + plat + fore,
    }


def main():
    ASSETS.mkdir(exist_ok=True)
    for f in ASSETS.glob("*.png"):
        f.unlink()
    for draw in (trains, balloons, signals, coconut, dispatcher, clocks, sky_bodies, weather, skyline, goldengate,
                 baybridge, towers, hills, tiles, lots, street_props, ferry, yards, seasons):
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
