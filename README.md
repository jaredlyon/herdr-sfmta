# herdr-sfmta

A San Francisco railway for the strip at the top of herdr-app. Every agent in the first three tabs is a train:
tab 1 runs the elevated line, tab 2 the street, tab 3 the subway; an agent in a left pane runs on the west half, one in
a right pane on the east half. When an agent exits (its pane drops back to a shell) its train leaves by the right edge.
Later tabs get no trains. Trains run left to right only, and where a train is shows its state:
dark in the yard is idle, crossing the strip is working (it leaves by the right edge and comes back in from the left
10 to 20 seconds later), stopped at a red signal is blocked, doors open at the Ferry Building is done.

Click a train (or its row on a departure board) to focus that agent's pane; click Coconut, the stationmaster, to
focus whoever has waited longest. She sleeps unless an agent is done (she sits up) or blocked (she raises her flag).
Hover a train for its status, task and branch. A cable-car bell rings when an agent finishes. The sky follows the
real time of day in San Francisco and the weather is the latest report from SFO. From dusk to dawn the lights come
on: windows, the Bay Lights, warning beacons, and a different light piece on Salesforce Tower's crown every night.

## Install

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

The layout's `sfmta` block takes props: `{}` shows your agents, `{"demo": true}` plays a two-minute scripted demo,
and `{"demo": "still"}` shows an all-idle scene.

## Config (`mods/herdr-sfmta/config.json`)

| Key | Default | Meaning |
|---|---|---|
| `deviceScale` | `1.5` | device pixels per logical pixel on this machine's display (1.5 on the tower, 2 on a Retina Mac) |
| `sounds` | `true` | ring the bell when an agent finishes |
| `weather` | `true` | fetch real weather; `false` draws clear skies |

This mod calls api.weather.gov every 10 minutes (San Francisco weather); set `weather` to false to turn that off.

## Art pipeline

Needs Python with Pillow (and numpy plus ffmpeg for the bell).

```bash
python tools/draw.py                              # draws assets/*.png, writes assets/sprites.json and assets/scene.json
python tools/build.py --preview docs/preview.png  # writes mods/herdr-sfmta/art/*.svg and art.gen.js, plus a preview
python tools/bell.py                              # synthesizes mods/herdr-sfmta/bell.mp3
```

- `tools/draw.py` is the source of the art, the sheet manifest and the scene placement. Edit it, not the JSON or PNG
  files: rerunning it overwrites them.
- Commit the generated files (`assets/`, `mods/herdr-sfmta/art/`, `art.gen.js`). Never hand-edit them.
- Preview options: `--phase day|golden|dusk|night|dawn`, `--season lunar|pride|fleetweek|halloween|winter|newyear`,
  `--party`, `--cloud`, `--fog`, `--low`, `--rain` (each 0 to 1), `--coconut nap|sit|flag`, `--width` (strip width in
  art pixels).

`docs/preview.png`, `preview-dusk.png`, `preview-night.png` and `preview-fog.png` show the scene with sample trains.
The tags, signs and departure-board text in them are stand-ins for what the mod draws.

## Sheets (`assets/sprites.json`)

A sheet is a PNG with its frames side by side, one art pixel per pixel. A sheet with `frames` gives sprites named
`<sheet>.<frame>`; without, one sprite named `<sheet>`.

- `phased`: built once per sky phase. A color in `swap` is replaced for that phase, a color in `glow` is left alone,
  every other color is darkened and tinted by the phase's `mul`, `tint` and `k`.
- `flip`: a mirrored copy is built too.
- File names: `<sprite>[.flip][.<phase>].svg`.

## Scene (`assets/scene.json`)

Coordinates are art pixels in a scene 125 tall. `lines[i].railY` is the first row below a train's wheels.
`center` positions are offsets from the strip's middle column. Each entry in `items` has:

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

`sky.horizon` is the row where the sky ends and the bay begins; it lies behind the viaduct, so sky, bridges, hills and
weather read as one view across the elevated and street levels. `sky.fogFrontY` and `sky.splash` are the rows of the
front fog wisps and of the rain splashes; `center.zzz` is where Coconut's sleep letters go. `crown` is where
`crown.js` draws Salesforce Tower's lights. A `<sheet>-dim` sheet holds the two overlays that switch some of a
sheet's lights off.
