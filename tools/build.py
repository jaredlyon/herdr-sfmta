"""Compiles assets/*.png into mods/herdr-sfmta/art/*.svg and art.gen.js.

    python tools/build.py [--preview out.png] [--phase day] [--season winter] [--party]
                          [--cloud 0.5] [--fog 0] [--low 0] [--rain 0] [--coconut flag] [--width 1146] [--height 125]
                          [--fleet docs/img/fleet.png]

Inputs are assets/sprites.json and assets/scene.json (both written by tools/draw.py).
"""
import argparse, json, math, sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
ASSETS, MOD = ROOT / "assets", ROOT / "mods" / "herdr-sfmta"
PHASES = ["day", "golden", "dusk", "night", "dawn"]
FLIP_OR_PHASE = {"flip", *PHASES}


def die(msg):
    sys.exit(f"build.py: {msg}")


def rgb(h):
    return tuple(int(h[i:i + 2], 16) for i in (1, 3, 5))


def hexc(c):
    return "#%02x%02x%02x" % tuple(c[:3])


def recolor(im, phase, man):
    """One phase variant: swap colors first, glow colors untouched, everything else tinted."""
    p = man["phases"][phase]
    glow = {rgb(g) for g in man["glow"]}
    swap = {rgb(k): v for k, v in man["swap"].items()}
    tint, k, cache = rgb(p["tint"]), p["k"], {}
    out = im.copy()
    px = out.load()
    for y in range(out.height):
        for x in range(out.width):
            r, g, b, a = px[x, y]
            if a < 128:
                continue
            c = (r, g, b)
            if c not in cache:
                if c in swap:
                    cache[c] = rgb(swap[c][phase]) if phase in swap[c] else c
                elif c in glow:
                    cache[c] = c
                else:
                    cache[c] = tuple(min(255, round(c[i] * p["mul"][i] * (1 - k) + tint[i] * k)) for i in range(3))
            px[x, y] = cache[c] + (255,)
    return out


def rects(im):
    """Same-color horizontal runs, then identical runs merged down. Alpha < 128 is transparent."""
    px, done, open_ = im.load(), [], {}
    for y in range(im.height):
        row, x = {}, 0
        while x < im.width:
            if px[x, y][3] < 128:
                x += 1
                continue
            x0, c = x, px[x, y][:3]
            while x < im.width and px[x, y][3] >= 128 and px[x, y][:3] == c:
                x += 1
            row[(x0, x - x0, c)] = open_.pop((x0, x - x0, c), y)
        done += [(k, y0, y - y0) for k, y0 in open_.items()]
        open_ = row
    done += [(k, y0, im.height - y0) for k, y0 in open_.items()]
    return sorted((y0, x, w, h, c) for (x, w, c), y0, h in done)


def svg(im, scale):
    body = "".join(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{hexc(c)}"/>' for y, x, w, h, c in rects(im))
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{im.width * scale}" height="{im.height * scale}" '
            f'viewBox="0 0 {im.width} {im.height}" shape-rendering="crispEdges">{body}</svg>')


def load(man):
    """-> (SPRITES meta, {(key, flip, phase|None): image})"""
    meta, var = {}, {}
    for name, s in man["sheets"].items():
        frames = s.get("frames")
        if frames and FLIP_OR_PHASE & set(frames):
            die(f"sheet {name}: frame names may not be 'flip' or a phase name")
        im = Image.open(ASSETS / s["file"]).convert("RGBA")
        n = len(frames) if frames else 1
        if im.size != (s["w"] * n, s["h"]):
            die(f"sheet {name}: {s['file']} is {im.size}, expected {(s['w'] * n, s['h'])}")
        if s["w"] > 256:
            die(f"sheet {name}: w {s['w']} > 256")
        phased, flip = s.get("phased", False), s.get("flip", False)
        for i in range(n):
            key = f"{name}.{frames[i]}" if frames else name
            frame = im.crop((i * s["w"], 0, (i + 1) * s["w"], s["h"]))
            meta[key] = {"w": s["w"], "h": s["h"], "phased": phased, "flip": flip}
            for ph in PHASES if phased else [None]:
                v = recolor(frame, ph, man) if ph else frame
                var[key, False, ph] = v
                if flip:
                    var[key, True, ph] = v.transpose(Image.FLIP_LEFT_RIGHT)
    return meta, var


def required(scene):
    names = [t for pair in scene["trains"] for t in pair] + [s for c in scene["cars"].values() for s in c.get("sheets", [])]
    names += [s for kind in scene["liveries"].values() for v in kind for s in (v["sheet"], *([v["trailer"]] if "trailer" in v else []))]
    keys = [f"{t}.{f}" for t in names for f in ("dark", "lit", "open", "roll-a", "roll-b")]
    keys += ["balloon.alert", "balloon.parcel", "signal.green", "signal.red", "signal.glow",
             "coconut.nap", "coconut.sit", "coconut.flag", "zzz.a", "zzz.b", "sun", "stars", "fog", "fogfront", "lowcloud", "lowcloud-cap",
             "rain.a", "rain.b", "splash.a", "splash.b", "stars-tw.a", "stars-tw.b"]
    keys += [f"clock-h.{i}" for i in range(12)] + [f"clock-m.{i}" for i in range(12)] + [f"moon.{i}" for i in range(8)]
    return keys


def check(meta, scene):
    for key in required(scene):
        if key not in meta:
            die(f"missing sprite '{key}' (referenced by name in the code)")
    for it in scene["items"]:
        for key in it.get("frames") or [it.get("sprite")]:
            if key not in meta:
                die(f"scene.json item references missing sprite '{key}'")
        if it.get("flip") and not meta[(it.get("frames") or [it["sprite"]])[0]]["flip"]:
            die(f"scene.json item '{it.get('sprite')}' asks for flip but its sheet has no flip variant")


def write(man, scene, meta, var):
    art = MOD / "art"
    art.mkdir(parents=True, exist_ok=True)
    for f in art.glob("*.svg"):
        f.unlink()
    for (key, flip, ph), im in var.items():
        name = key + (".flip" if flip else "") + (f".{ph}" if ph else "") + ".svg"
        (art / name).write_text(svg(im, man["scale"]), encoding="utf-8", newline="\n")
    js = ("// generated by tools/build.py; do not edit\n"
          f"export const SPRITES = {json.dumps(meta)};\n"
          f"export const SCENE = {json.dumps(scene)};\n")
    (MOD / "art.gen.js").write_text(js, encoding="utf-8", newline="\n")
    return len(var)


def preview(path, a, man, scene, meta, var):
    """The scene as draw.js stacks it, with sample trains. Text is drawn after the 2x enlarge."""
    W, H, ph, c, sky, mid = a.width, a.height if a.height is not None else scene["h"], a.phase, scene["center"], scene["sky"], a.width // 2
    oy, extra = H - scene["h"], max(0, H - scene["h"])
    im = Image.new("RGBA", (W, H), rgb(sky["bands"][ph][0]) + (255,))
    texts = []

    def get(key, flip=False):
        m = meta[key]
        return var[key, bool(flip and m["flip"]), ph if m["phased"] else None]

    def put(key, x, y, flip=False, alpha=1.0, dy=oy):
        s = get(key, flip)
        y += dy
        if x >= W or y >= H or x + s.width <= 0 or y + s.height <= 0:
            return
        if alpha < 1:
            s = s.copy()
            s.putalpha(s.getchannel("A").point(lambda v: round(v * alpha)))
        im.alpha_composite(s, dest=(max(0, x), max(0, y)), source=(max(0, -x), max(0, -y)))

    def veil(color, alpha, bottom):
        if alpha > 0 and bottom > 0:
            im.alpha_composite(Image.new("RGBA", (W, bottom), rgb(color) + (round(255 * alpha),)))

    def tile(key, y, alpha=1.0, bottom=None, dy=oy):
        w, h = meta[key]["w"], meta[key]["h"]
        for ty in range(y, bottom, h) if bottom is not None else [y]:
            for x in range(0, W, w):
                put(key, x, ty, alpha=alpha, dy=dy)

    def items(stage):
        for it in scene["items"]:
            if it["stage"] != stage or W < it.get("minW", 0) or "dip" in it:   # a dip shows a lamp going out: not in a still
                continue
            show = it.get("show")
            if show and not (show == "party" and a.party or show == "rain" and a.rain > 0 or show == f"season:{a.season}"
                             or show == "lit" and ph in ("dusk", "night", "dawn")
                             or show.startswith("cloud:") and round(a.cloud * 6) >= int(show[6:])):
                continue
            key = (it.get("frames") or [it["sprite"]])[0]
            w, x, anchor = meta[key]["w"], it.get("x", 0), it["anchor"]
            y = it["y"]
            if show and show.startswith("cloud:"):
                y -= math.floor(extra * (1 - y / (sky["horizon"] - meta[key]["h"])) + .5)
            elif show in ("party", "season:fleetweek"):
                y -= math.floor(extra / 2 + .5)
            if anchor == "tile":
                tile(key, y)
            else:
                put(key, {"left": x, "right": W - x - w, "center": mid + x}[anchor], y, it.get("flip"))

    n = len(sky["bands"][ph])
    for i, col in enumerate(sky["bands"][ph]):
        y0, y1 = sky["horizon"] * i // n, sky["horizon"] * (i + 1) // n
        top, bottom = max(0, 0 if i == 0 else y0 + oy), min(H, y1 + oy)
        if bottom > top:
            im.paste(rgb(col) + (255,), (0, top, W, bottom))
    star_bottom = max(0, sky["horizon"] + oy)
    if ph in ("night", "dusk", "dawn") and a.cloud < 1 and star_bottom > 0:
        below_stars = im.crop((0, star_bottom, W, H))
        for key in ("stars", "stars-tw.a", "stars-tw.b"):
            w, h = meta[key]["w"], meta[key]["h"]
            for row, y in enumerate(range(0, star_bottom, h)):
                for x in range(-((row * 73) % w), W, w):
                    put(key, x, y, alpha=1 - a.cloud, dy=0)
        im.paste(below_stars, (0, star_bottom))
    t = {"day": 0.35, "golden": 0.9, "dusk": 0.3, "night": 0.3, "dawn": 0.9}[ph]
    orb = "sun" if ph in ("day", "golden") else "moon.3"
    if not (a.cloud >= 0.75 or a.fog >= 0.5 or a.rain > 0):
        put(orb, round(W * (0.08 + 0.84 * t) - meta[orb]["w"] / 2),
            round(sky["horizon"] - 6 - math.sin(math.pi * t) * (sky["sunArc"] + extra) - meta[orb]["h"] / 2))
    items("far")
    if a.fog > 0:                                                      # the far bank; everything else is in front
        tile("fog", sky["fogY"], alpha=min(1, a.fog * 1.1))
    items("back")

    # sample trains: (line, half, stop, frame, balloon, name). Every train faces right; the stop math is
    # layout.js `stops` with one train per half.
    cast = [(0, 0, "mid", "roll-a", None, "MISSION"), (0, 1, "yard", "dark", None, "CASTRO"),
            (1, 0, "signal", "lit", "alert", "SUNSET 4m"), (1, 1, "mid", "roll-a", None, "HAIGHT"),
            (2, 0, "station", "open", "parcel", "MARINA 2m"), (2, 1, "mid", "roll-a", None, "PRESIDIO")]
    half_w, gap, placed = W // 2, c["tower"] + 20, []
    for line, half, stop, frame, balloon, name in cast:
        sheet, rail = scene["trains"][line][half], scene["lines"][line]["railY"]
        ln, hh = meta[f"{sheet}.lit"]["w"], meta[f"{sheet}.lit"]["h"]
        if half:
            first, yard, mast = W - half_w + gap, W - 4 - ln, W - round(half_w * 0.55) - 1
            station = first
        else:
            first, station, mast = 4, half_w - gap - ln, round(half_w * 0.55)
            yard = first
        x = {"yard": yard, "station": station, "signal": max(first, mast - 2 - ln), "mid": (yard + station) // 2 + 40}[stop]
        red = stop == "signal"
        put("signal.red" if red else "signal.green", mast - 2, rail - meta["signal.red"]["h"])
        if red:
            put("signal.glow", mast - 2, rail - meta["signal.red"]["h"])
        placed.append((frame.startswith("roll"), sheet, frame, x, rail - hh, ln, balloon, name))
    for rolling, sheet, frame, x, y, ln, balloon, name in sorted(placed, key=lambda p: not p[0]):   # standing trains in front
        put(f"{sheet}.{frame}", x, y)
        if balloon:                                                    # above the cab, tail pointing down at it
            put(f"balloon.{balloon}", x + ln - 6, y - (meta[f"balloon.{balloon}"]["h"] + 1))
        fill = {"alert": "#b3261e", "parcel": "#1f7a3f"}.get(balloon, "#0a0c14")
        texts.append((name, x + ln / 2, y - 9 + oy, fill, "#ffffff", None))
    items("platform")
    items("fore")
    put("clock-h.10", mid + c["clock"]["x"], c["clock"]["y"])
    put("clock-m.2", mid + c["clock"]["x"], c["clock"]["y"])
    put(f"coconut.{a.coconut}", mid + c["coconut"]["x"], c["coconut"]["y"])
    if a.coconut == "nap":
        put("zzz.b", mid + c["zzz"]["x"], c["zzz"]["y"])

    rb = max(0, sky["rainBottom"] + oy)                                # weather covers both street levels, not the subway
    dry = im.crop((0, rb, W, H))
    veil("#8a93a5", max(0, a.cloud - 0.5) * 0.6, rb)
    if a.low > 0:
        cap_bottom = max(0, sky["lowY"] + oy)
        if cap_bottom:
            below_cap = im.crop((0, cap_bottom, W, H))
            tile("lowcloud-cap", 0, alpha=min(0.5, a.low), bottom=cap_bottom, dy=0)
            im.paste(below_cap, (0, cap_bottom))
        tile("lowcloud", sky["lowY"], alpha=min(0.5, a.low))
    if a.fog > 0:
        tile("fogfront", sky["fogFrontY"], alpha=min(0.45, a.fog * 0.5))
        veil("#dfe6ee", a.fog * 0.15, rb)
    if a.rain > 0:
        wet = min(0.95, 0.55 + 0.4 * a.rain)
        tile("rain.a", 0, alpha=wet, bottom=rb, dy=0)
        for y in sky["splash"]:
            tile("splash.a", y + oy, alpha=wet, dy=0)
    im.paste(dry, (0, rb))
    rows = [("MISSION", "ON TIME", "#ffb000"), ("SUNSET", "DELAYED 4m", "#ff4b3e"), ("MARINA", "ARRIVED 2m", "#4be07a")], \
           [("CASTRO", "IN YARD", "#6b7280"), ("HAIGHT", "ON TIME", "#ffb000"), ("PRESIDIO", "ON TIME", "#ffb000")]
    for b, side in zip(c["boards"], rows):
        im.paste(rgb("#0d0f14") + (255,), (mid + b["x"], b["y"] + oy, mid + b["x"] + b["w"], b["y"] + b["h"] + oy))
        for i, (nm, tx, col) in enumerate(side):
            y = b["y"] + oy + b["h"] * i / 3
            texts.append((nm, mid + b["x"] + 1.5, y, None, col, "l"))
            texts.append((tx, mid + b["x"] + b["w"] - 1.5, y, None, col, "r"))

    big = im.resize((W * 2, H * 2), Image.NEAREST)
    d, f = ImageDraw.Draw(big), ImageFont.load_default(9)
    for text, x, y, fill, color, align in texts:
        tw, x, y = d.textlength(text, font=f), x * 2, y * 2
        x0 = x if align == "l" else x - tw if align == "r" else x - tw / 2
        if fill:
            d.rounded_rectangle([x0 - 4, y, x0 + tw + 4, y + 12], 4, fill=fill)
        d.text((x0, y + 1), text, fill=color, font=f)
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    big.convert("RGB").save(path)


def fleet(path, man, scene, meta, var):
    """The appendix sheet: every train and livery, lit by day at 3x, with its pin name and what it recalls."""
    Z, CW, CH, COLS, HEAD = 3, 400, 132, 4, 44
    sky, rail = rgb(scene["sky"]["bands"]["day"][3]), rgb("#3a4258")
    lit = lambda sheet: var[f"{sheet}.lit", False, "day" if meta[f"{sheet}.lit"]["phased"] else None]

    def train(sheets, gap):                                            # lead first; cars to its left, bottom-aligned
        ims = [lit(s) for s in sheets]
        w, h = sum(i.width for i in ims) + gap * (len(ims) - 1), max(i.height for i in ims)
        out, x = Image.new("RGBA", (w, h), (0, 0, 0, 0)), w
        for im in ims:
            x -= im.width
            out.alpha_composite(im, (x, h - im.height))
            x -= gap
        return out

    cars, liv = scene["cars"], scene["liveries"]
    two = lambda kind, label, note: (label, note, train([kind, cars[kind]["sheets"][0]], cars[kind]["gap"]))
    groups = [                                                         # (title, cells, columns a cell spans)
        ("BART, on the elevated line (shown with one helper car)",
         [two("bart-classic", "west side", "BART's original cars, 1972")]
         + [(f"east side: {v['name']}", v["recalls"], train([v["sheet"], v["car"]], cars["bart-new"]["gap"])) for v in liv["bart-new"]], 2),
        ("Muni Metro, in the subway (shown with one helper car)",
         [two("muni-red", "west side", "Muni light rail today, silver and red"), two("muni-orange", "east side", "Muni 'Sunset' paint, 1975")], 2),
        ("Cable cars, street level west (each shown with its trailer, the helper car)",
         [(v["name"], v["recalls"], train([v["sheet"], v["trailer"]], cars["cablecar"]["gap"])) for v in liv["cablecar"]], 1),
        ("F-line streetcars, street level east: the PCC paints (a lead's helper cars are other PCC paints)",
         [(v["name"], v["recalls"], train([v["sheet"]], 0)) for v in liv["fline"] if v["pcc"]], 1),
        ("F-line streetcars: the rare one-off cars",
         [(v["name"], v["recalls"], train([v["sheet"]], 0)) for v in liv["fline"] if not v["pcc"]], 1),
    ]
    height = lambda cells, span: -(-len(cells) * span // COLS) * CH
    im = Image.new("RGB", (COLS * CW, sum(height(c, s) for _, c, s in groups) + len(groups) * HEAD + 8), rgb("#0d0f14"))
    d, big, small = ImageDraw.Draw(im), ImageFont.load_default(20), ImageFont.load_default(14)
    y = 0
    for title, cells, span in groups:
        d.text((12, y + 12), title, fill="#ffffff", font=big)
        y += HEAD
        w, per = CW * span, COLS // span
        for k, (name, note, t) in enumerate(cells):
            x, cy = (k % per) * w, y + (k // per) * CH
            im.paste(sky, (x + 6, cy, x + w - 6, cy + 90))
            im.paste(rail, (x + 6, cy + 86, x + w - 6, cy + 87))
            t3 = t.resize((t.width * Z, t.height * Z), Image.NEAREST)
            im.paste(t3, (x + (w - t3.width) // 2, cy + 86 - t3.height), t3)
            d.text((x + 8, cy + 93), name, fill="#ffb000", font=small)
            d.text((x + 8, cy + 110), note, fill="#c9cdd3", font=small)
        y += height(cells, span)
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    im.save(path, optimize=True)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--preview")
    ap.add_argument("--phase", default="day", choices=PHASES)
    ap.add_argument("--season")
    ap.add_argument("--party", action="store_true")
    ap.add_argument("--width", type=int, default=1146)
    ap.add_argument("--height", type=int, help="viewport height in art pixels (default: scene height)")
    for w in ("cloud", "fog", "low", "rain"):
        ap.add_argument(f"--{w}", type=float, default=0.34 if w == "cloud" else 0)
    ap.add_argument("--coconut", default="flag", choices=["nap", "sit", "flag"])
    ap.add_argument("--fleet")
    a = ap.parse_args()
    if a.height is not None and a.height < 1:
        ap.error("--height must be positive")
    man = json.loads((ASSETS / "sprites.json").read_text(encoding="utf-8"))
    scene = json.loads((ASSETS / "scene.json").read_text(encoding="utf-8"))
    meta, var = load(man)
    check(meta, scene)
    n = write(man, scene, meta, var)
    print(f"{len(meta)} sprites, {n} svg files")
    if a.preview:
        preview(a.preview, a, man, scene, meta, var)
        print(f"wrote {a.preview}")
    if a.fleet:
        fleet(a.fleet, man, scene, meta, var)
        print(f"wrote {a.fleet}")


if __name__ == "__main__":
    main()
