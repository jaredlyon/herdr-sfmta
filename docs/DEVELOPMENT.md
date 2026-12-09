# Development

Run commands from the repository root. Node runs the pure JavaScript tests; Python with Pillow builds the art. Regenerating the bell additionally needs numpy and ffmpeg on PATH.

## Manual install

For a first install with these names available, the original build-and-copy script is:

```bash
python tools/build.py && npm test
H=~/.config/herdr-app
mkdir -p $H/mods/herdr-sfmta && rm -rf $H/mods/herdr-sfmta/art
cp mods/herdr-sfmta/*.js mods/herdr-sfmta/mod.json mods/herdr-sfmta/bell.mp3 $H/mods/herdr-sfmta/
[ -e $H/mods/herdr-sfmta/config.json ] || cp mods/herdr-sfmta/config.json $H/mods/herdr-sfmta/
cp -r mods/herdr-sfmta/art $H/mods/herdr-sfmta/
cp layouts/herdr-sfmta.json $H/layouts/
herdr-app check $H/mods/herdr-sfmta
herdr-app do layout.switch --name herdr-sfmta
```

The line testing `config.json` preserves installed pins. The script replaces installed code and art, so back up an existing installation before using it to update. If these names belong to a different layout or mod, rename this installation and its internal paths instead of overwriting. Ensure `~/.config/herdr-app/layouts/` exists. Also copy the Settings thumbnail:

```bash
cp layouts/herdr-sfmta.png ~/.config/herdr-app/layouts/
```

Read the local `~/.config/herdr-app/AGENTS.md` before installing. Needs herdr-app 0.1.19 or newer (it uses layout options). Merge options into `settings.json` rather than replacing the file; [README Settings](../README.md#settings) is the reference for exact strings/defaults and Fit height, fixed 2× and reset-to-Automatic examples. Use the actual layout id if renamed and preserve all other preferences. Scene sizing is separate from Display scaling (DPI); `config.json` is pins only. Verify the visible window after the initial check. If a remote/headless check cannot open a window, use the actual running client's `herdr-app status` and `herdr-app shot` to inspect it; that does not make the headless check a passing check.

## Tests

```bash
npm test
TZ=Asia/Tokyo npm test
TZ=America/Los_Angeles npm test
```

These use Node's built-in test runner for the JavaScript modules. They do not substitute for clicking trains, board rows and Coconut, hearing the bell, checking crisp art at the target display scaling, and inspecting the live and scripted scenes in a running client. Exercise Automatic, Fit height and Fixed pixel size with the client's existing DPI calibration; Fit may soften edges and large fixed sizes may crop the skyline. Restore the original preferences after testing.

The preview geometry tests need Pillow and exercise actual rendered pixels, including tiny/cropped views, stars in added sky, low-overcast coverage and the dry subway boundary:

```bash
python3 -B -m unittest discover -s test -p 'preview_test.py'
```

## Art pipeline

Needs Python with Pillow (and numpy plus ffmpeg for the bell).

```bash
python tools/draw.py                               # draws assets/*.png, writes assets/sprites.json and assets/scene.json
python tools/build.py --preview /tmp/preview.png    # writes mods/herdr-sfmta/art/*.svg and art.gen.js, plus a preview
python tools/bell.py                               # synthesizes mods/herdr-sfmta/bell.mp3
python3 -B tools/build.py --fleet docs/img/fleet.png # renders every train and livery, lit by day with pin names
```

- `tools/draw.py` is the source of the art, the sheet manifest and the scene placement. Edit it, not the JSON or PNG files: rerunning it overwrites them.
- Commit the generated files (`assets/`, `mods/herdr-sfmta/art/`, `art.gen.js`). Never hand-edit them.
- Preview options: `--phase day|golden|dusk|night|dawn`, `--season lunar|pride|fleetweek|halloween|winter|newyear`, `--party`, `--cloud`, `--fog`, `--low`, `--rain` (each 0 to 1), `--coconut nap|sit|flag`, `--width` (strip width in art pixels), `--height N` (positive viewport height in art pixels; default 125).

The preview shows the scene with sample trains. Its tags, signs and departure-board text are stand-ins for what the mod draws; it is not a live client capture. `--height` changes only the viewport, not the nominal 125-pixel `scene.h` in generated metadata. Preview generation still rebuilds the SVGs and metadata through the existing generator-backed pipeline.

Compare nominal and tall sky at 125, 150 and 250 art pixels, both on a clear night and with storm-like cloud, low overcast and rain:

```bash
for height in 125 150 250; do
  python3 -B tools/build.py --preview "/tmp/night-$height.png" --phase night --height "$height" --cloud 0 --season lunar --coconut sit
  python3 -B tools/build.py --preview "/tmp/rain-$height.png" --phase night --height "$height" --cloud 1 --low 1 --rain 1
done
```

These static PNGs check composition: stars and weather reach the extra sky, floating objects use the headroom, mounts stay aligned, splashes meet rails and the subway stays dry. They do not prove native twinkle, lightning timing, train motion or live setting updates; the rain example uses existing weather flags, not a thunderstorm animation flag. Check those in the running native client's live/scripted scenes, inspect `herdr-app status` for errors, and use `herdr-app shot` for captures. Keep the same DPI calibration and restore the client's original settings after exercising the sizing modes.

The public preview is `../preview.png`; the Settings thumbnail is `../layouts/herdr-sfmta.png`; the status, sky, weather, season and helper pictures are in `img/`. Live captures are taken with `herdr-app shot`; preserve nearest-neighbour scaling when enlarging pixel art.

## Sheets (`assets/sprites.json`)

A sheet is a PNG with its frames side by side, one art pixel per pixel. A sheet with `frames` gives sprites named `<sheet>.<frame>`; without, one sprite named `<sheet>`.

- `phased`: built once per sky phase. A color in `swap` is replaced for that phase, a color in `glow` is left alone, every other color is darkened and tinted by the phase's `mul`, `tint` and `k`.
- `flip`: a mirrored copy is built too.
- File names: `<sprite>[.flip][.<phase>].svg`.

## Scene (`assets/scene.json`)

Coordinates are art pixels in a nominal scene 125 tall, bottom-aligned in the viewport with `oy = H-SCENE.h`. Extra height is adaptive sky, not a taller authored scene: upper color, stars and atmospheric effects fill upward; sun/moon arcs, ordinary clouds, fireworks and Fleet Week jets use the headroom. Ground scenery, horizon colors, bridge/crown lights, horizon fog, street wisps, rail splashes and mounted decorations retain their authored anchors plus `oy`; negative `oy` intentionally crops the top. `lines[i].railY` is the first row below a train's wheels. `center` positions are offsets from the strip's middle column. Each entry in `items` has:

| Field | Meaning |
|---|---|
| `sprite` | sprite name; or `frames`, two sprites shown in turn for `frameMs` each. With two numbers in `frameMs`, each frame comes and goes at its own pace instead |
| `anchor` | `left` (x from the left edge), `right` (x inset from the right edge), `center` (x offset from the middle), `tile` (repeated across the strip) |
| `x`, `y` | position |
| `stage` | `far` (on the horizon, behind the fog bank), `back` (behind the trains), `platform` (the platform edges, in front of the trains' wheels), `fore` (in front of the trains) |
| `flip` | use the mirrored copy |
| `minW` | hidden when the strip is narrower than this |
| `show` | `party`, `rain`, `lit` (dusk, night and dawn), `season:<name>`, or `cloud:<n>` (shown when cloud cover in sixths is at least n) |
| `animate` | `lit`: a `frames` item stands still on its first frame by day |
| `pulse` | fade down and up every this many ms (warning beacons) |
| `dip` | show for half a second every this many ms (the dim overlay of a flickering lamp) |
| `line` | the line a platform edge belongs to |

`sky.horizon` is the row where the sky ends and the bay begins; it lies behind the viaduct, so sky, bridges, hills and weather read as one view across the elevated and street levels. `sky.fogFrontY` and `sky.splash` are the rows of the front fog wisps and of the rain splashes; `center.zzz` is where Coconut's sleep letters go. `crown` is where `crown.js` draws Salesforce Tower's lights. A `<sheet>-dim` sheet holds the two overlays that switch some of a sheet's lights off.

### Extra cars (`SCENE.cars`)

`tools/draw.py` writes this field into the scene; `tools/build.py` exports it through `art.gen.js`:

```json
"cars": {
  "bart-classic": { "sheets": ["bart-classic-car"], "gap": 0 },
  "bart-new":     { "sheets": ["bart-new-car"], "gap": 0 },
  "cablecar":     { "gap": 0 },
  "fline":        { "gap": 3 },
  "muni-red":     { "sheets": ["muni-red-car"], "gap": 0 },
  "muni-orange":  { "sheets": ["muni-orange-car"], "gap": 0 }
}
```

- The kind keys are fixed. `gap` is the space in art pixels between vehicles (it may be negative). Streetcars use 3; cable cars use 0.
- Every car sheet has exactly the frames `dark, lit, open, roll-a, roll-b`, faces right, and stands on the same wheel line as its lead (the code bottom-aligns parts).
- For BART and Muni, extra car `k` (0 = next to the lead) uses `sheets[k % sheets.length]`, unless the lead's livery names its own `car`. For F-line and cable cars, `livery.js` chooses follower sheets from `SCENE.liveries` below. Every part's width is `SPRITES["<sheet>.lit"].w`.
- `muni-red`, `muni-orange`, `muni-red-car`, `muni-orange-car` are NOT phased (subway trains keep daytime colours at every hour). All other train and car sheets are phased.

The world caps extra cars at four and at the number that fits in the train's track block. A rolling train keeps its current length until it stands or returns off screen; labels show any excess helper count. Rebuild generated art after changing sheets or gaps.

### Liveries (`SCENE.liveries`)

`SCENE.trains` stays `[["bart-classic", "bart-new"], ["cablecar", "fline"], ["muni-red", "muni-orange"]]`: these are vehicle kinds, not paint names. `tools/draw.py` writes the livery lists into the scene and `tools/build.py` exports them through `art.gen.js`. Their entries have these shapes:

```js
{
  fline: [
    { name: "muni", sheet: "fline", weight: 178, recalls: "San Francisco Muni", pcc: true },
    // 37 more entries, in the generator's order
  ],
  cablecar: [
    { name: "powell", sheet: "cablecar", weight: 190, recalls: "Powell Street", trailer: "cable-trailer" },
    // 13 more entries, in the generator's order
  ],
  "bart-new": [
    { name: "bart-new", sheet: "bart-new", weight: 3, recalls: "BART's new cars, 2018", car: "bart-new-car" },
    { name: "barty", sheet: "bart-barty", weight: 1, recalls: "BART's BARTy wrap, 2026", car: "bart-barty-car" },
  ],
}
```

| Field | Meaning |
|---|---|
| `name` | Pin name, unique across all kinds; lower-case letters, digits and hyphens only. |
| `sheet` | Lead sprite sheet with `dark`, `lit`, `open`, `roll-a`, `roll-b` frames. |
| `weight` | Positive integer used for the seeded random pick. List order determines the weighted intervals. |
| `recalls` | Short human label printed on the fleet sheet. |
| `pcc` | F-line only: true for the 30 PCC schemes, false for the eight one-off cars. |
| `trailer` | Cable car only: the matching trailer's sprite sheet. |
| `car` | New BART only: the matching middle car's sprite sheet. |

The 38 F-line entries total weight 6000: 30 PCC schemes at 178 each; `milan-orange`, `milan-green`, `milan-yellow` at 80 each; `new-orleans`, `melbourne`, `car-1` at 120 each; `boat`, `boat-red` at 30 each. Their sheet names are `fline-<name>`, except `muni`, whose sheet is `fline`.

The 14 cable-car entries total weight 2400. `powell`, `powell-1888`, `powell-green`, `municipal`, `white-front`, `sacramento-clay`, `white-front-late`, `united-green`, `powell-mason`, `powell-blue`, `market-street` and `united-red` each have weight 190; `california` and `california-green` each have weight 60. Their sheets are `cable-<name>` and their trailers `cable-trailer-<name>`, except `powell`, which uses `cablecar` and `cable-trailer`.

`livery.js` chooses a lead from the kind's weighted list using the agent's seed, unless a matching livery pin selects it. F-line followers use seeded PCC schemes, excluding a PCC lead's paint and repeating none within the four-car limit; one-off cars never follow. Cable-car trailers and new BART middle cars match the lead. The original BART and both Muni trains have no livery list and keep using `SCENE.cars` unchanged.

Widths vary: read `SPRITES["<sheet>.lit"].w` rather than assuming PCC or Powell dimensions. A train keeps its paint while visible; a changed pick waits until it stands off screen.
