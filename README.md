# herdr-sfmta

A San Francisco railway for the strip at the top of herdr-app. Each agent is a train on one of three lines
(elevated, street, subway; one line per tab), and where a train sits shows its state: dark in the yard is idle,
moving is working, stopped at a red signal is blocked, doors open at the Ferry Building is done.

**Status:** the art and its build pipeline are done. The mod's code (layout, world, sky, drawing) is not written yet,
so there is nothing to install.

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
  `--party`, `--cloud`, `--fog`, `--low`, `--rain` (each 0 to 1), `--width` (strip width in art pixels).

`docs/preview.png`, `preview-dusk.png` and `preview-night.png` show the scene with sample trains. The tags, signs and
departure-board text in them are stand-ins for what the mod will draw.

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
| `sprite` | sprite name; or `frames`, two names swapped as a blink every `frameMs` |
| `anchor` | `left` (x from the left edge), `right` (x inset from the right edge), `center` (x offset from the middle), `tile` (repeated across the strip) |
| `x`, `y` | position |
| `stage` | `far` (behind the sky weather), `back` (behind the trains), `fore` (in front of them) |
| `flip` | use the mirrored copy |
| `tip` | tooltip text |
| `minW` | hidden when the strip is narrower than this |
| `show` | `party`, `season:<name>`, or `cloud:<n>` (shown when cloud cover in sixths is at least n) |
