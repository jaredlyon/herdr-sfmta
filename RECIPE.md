# herdr-sfmta

A San Francisco railway above your terminals where every coding agent is a train: BART on the elevated line, a cable car and an F-line streetcar on the street, Muni in the subway. A train crossing the strip is working, dark in the yard is idle, held at a red signal is blocked, and standing at the Ferry Building with its doors open is done. The sky, the clock, the seasons and the weather are San Francisco's.

![herdr-sfmta](preview.png)

## What you see

A whole-window layout, not a panel added to another layout. At the left is a 268 px sidebar (minimum 44, maximum 480): a 46 px window-drag brand block, the spaces list (minimum 90 px), and a 69 px footer. The work column has a 42 px draggable tab bar, a 250 px railway block (minimum 170, maximum 520), the active tab's panes, and a 28 px status bar. A 368 px files/changes panel (minimum 280, maximum 900) sits beside the panes, hidden initially. Panes have 30 px headers, 1 px borders, 10 px corners and 8 px gaps; the body has 8 px padding. Terminal padding is 14 px vertically and 12 px horizontally. The window has no native title bar and places macOS traffic lights at 12,16.

The railway uses a bottom-aligned 125-art-pixel scene. Automatic (crisp), the default, and Fixed pixel size use whole physical pixels with calibrated DPI; Fit height fills the strip using potentially fractional pixels. Smaller artwork exposes adaptive sky above the scenery; larger fixed sizes can crop the skyline. Its three rails are at authored rows 40, 84 and 122:

- **Above and behind the elevated line:** the sky, sun or moon, stars, bay and skyline, Golden Gate and Bay bridges, sea lions, the Transamerica Pyramid, Salesforce Tower and 945 Market Street. The horizon is row 50. The daytime sky runs from blue #3f8fd8 to pale #c6e6f9; night from #0b1026 to #2c3d70. Dawn, golden hour and dusk have their own bands.
- **Elevated, rail row 40:** classic BART on the west half and new BART on the east, sheds at the ends, signals before the central station, and the Ferry Building canopy. The viaduct deck and girder sit below the rail.
- **Street, rail row 84:** cable car west, F-line streetcar east, cable-car and streetcar barns at the ends, hills and rowhouses behind, trees, parrots, street lamps and an unlettered autonomous car. Sutro Tower and Coit Tower appear with enough width.
- **Subway, rail row 122:** Muni trains in silver and red (west) and 1975 "Sunset" white and orange (east), tiled tunnel, lamps, amber bulkhead lights and the underground station. This level is dry and lit even at night.
- **Centre:** the Ferry Building and clock tower join all three levels. Platform edges cover the trains' wheels at the station. Coconut, a grey Maine Coon in a red stationmaster's cap, sits by the street platform. Two dark departure boards each have three rows, one per level on that side. Signs name the levels only when a placement rule supplies a name.

Departure boards are 60 by 18 art pixels with 9 px native text on #0d0f14: amber #ffb000 for working, red #ff4b3e for blocked, green #4be07a for done, grey #6b7280 for idle. Signs use 9 px white text on #1c345a. Train tags use 10 px text: white on red #b3261e when blocked, green #1f7a3f when done, otherwise translucent dark #0a0c14cc. The focused train uses the theme accent. Hover cards use the theme's popover and foreground colours. There are no logos or wordmarks.

## How it behaves

### Read a train

- **Working:** lit, rolling left to right. It exits the right edge, stays off screen for 10–20 seconds, then enters from the left at full speed. Pulling away from an on-screen stop and braking into one still ramp naturally.
- **Idle:** dark, standing in its yard.
- **Blocked:** its signal turns red immediately; an alert balloon pulses above the cab; the train stops at the signal. If it has already passed its stop it goes around first.
- **Done:** doors open at the Ferry Building, with a parcel balloon above the cab and a cable-car bell. If the station is behind it, it goes around first.

Trains never reverse. An agent whose pane returns to a shell leaves by the right edge. Plain shells have no train.

The streetcar, cable car and new BART train get a random paint for each agent run and keep it until the program ends; a new agent in the same pane gets a fresh pick, which can repeat. Machines showing the same agents agree when Herdr reports the agent's process; otherwise each keeps its own pick. The original BART cars and both Muni trains do not change. Each of 30 PCC schemes appears about 3 times in 100; a Milan tram 1 in 25 (orange, two-tone green, or yellow and white); New Orleans 952, Melbourne W2 and Muni Car 1 each 1 in 50; a Blackpool boat 1 in 100 (green trim or red trim). The 12 Powell cable-car paints are equally likely and together account for 19 times in 20; a California Street car appears 1 time in 20 (maroon, or green and cream). The new BART train wears the 2026 BARTy wrap (plain blue, no mascots) 1 time in 4. Paint changes wait until the train is off screen.

### Choose where trains go

Train levels defaults to **Spread out**. Agents take places in the order first seen: 1 elevated-west, 2 elevated-east, 3 street-west, 4 street-east, 5 subway-west, 6 subway-east, 7 elevated-west in the next block, then repeat. A surviving train keeps its spot when another leaves; a new train takes the lowest free spot. There is no six-train cap.

**By tab** assigns tabs 1, 2, 3 to elevated, street, subway; tab 4 wraps to elevated. The first and third terminal panes go west, the second and fourth east; a lone pane goes west. Shells count in pane order even though they have no trains.

**By space** cycles spaces over the three levels. **By program** sorts the agent program keys alphabetically and cycles that list over the levels. Both fill alternating sides on a level and preserve seats while the level stays the same. Multiple groups may share a level.

Trains for defaults to **Every space**; **Shown space only** restricts it to the active space. Places belonging to living agents in other spaces are remembered without reserving visible track. All agent panes in scope are represented; crowded halves divide their available track and trains may overlap.

Pins override a rule. A pin matches a space name, tab name or number, program key or name, or train name. Every supplied matcher must match, strings are trimmed and case-insensitive, and the first matching pin wins. It selects a level and may also fix a side; without a side it uses a sticky free seat on that level. A `livery` pin selects that paint's level and side; either field may be omitted, but a contradictory level or side makes the pin invalid.

### Helpers, names and controls

A live helper terminal rides as an extra car on its nearest ancestor with a train, including grandchildren. A helper with its own agent pane has its own train; its children ride with it. Nonterminal sub-agents inside a coding program do not add cars. BART and Muni gain middle cars; cable cars pull passenger trailers painted to match; following F-line streetcars get random PCC schemes, no two alike and different from a PCC lead, never one-off cars. Carry at most four extra cars and only as many as fit; show excess helpers as a +N suffix. Never change a moving train's length: attach or detach while standing or off screen.

Names prefer the omp session name, then pane name, explicitly named tab, meaningful terminal title stripped of status marks, program name, app name, then tab name. Ignore terminal titles that are only an address, program name/key, path, or contain an @ sign. Shorten the name to 10 characters, followed by any helper count and the blocked/done wait suffix.

Click a train to focus its pane, even in another space. Hover it for status, task and branch; the card travels with the train and is drawn above the scene. Boards cycle all trains in their level/side about every three seconds, but clicking a row always focuses the most urgent: blocked longest, done longest, working, idle; ties follow track depth. Board text is ON TIME, DELAYED with wait, ARRIVED with wait, or IN YARD. By-tab signs use the lowest-numbered tab on a level; by-space signs the first space; by-program signs the first program there. Pinned trains do not determine signs. Spread out shows none. Sign names shorten to 12 characters.

Coconut sleeps with a floating zzz, sits up for a done agent and raises her flag for a blocked agent. Clicking her focuses whoever has been blocked longest, otherwise whoever has been done longest. Three completions within five minutes trigger 60 seconds of fireworks, with a 30-minute cooldown.

### Time, sound and weather

Everything follows San Francisco wall time, not the viewer's timezone: clock hands, sunrise/sunset phases, moon, seasons and nightly crown. From dusk through dawn windows, stars, bridge lights, warning beacons and street lamps animate. Salesforce Tower chooses one of five light pieces each night and holds it through the morning. Holiday palettes mark Lunar New Year, Valentine's Day, Holi, Pride, July 4, Halloween, Día de los Muertos, Diwali, Christmas and New Year's Eve.

The scenery seasons are Lunar New Year's Day through 14 days later inclusive; all June for Pride; October 5–13 for Fleet Week; October 20–31 for Halloween; December 1–30 for winter; December 31–January 2 for New Year. These bring lanterns, flags, jets, pumpkins, string lights, a tree and New Year banners respectively.

Live weather uses SFO observations: cloud, low cloud, fog, haze, smoke, drizzle, rain and thunder. Snow, sleet and hail look like rain. Fog and rain veil the above-ground levels, including tags, but never the subway. A reading more than three hours old is ignored, giving clear skies. Turning Live weather off also gives clear skies. Polling is skipped during checks, demos and while the window is hidden. The weather report is cached locally.

Extra viewport height extends the upper sky color, staggered stars and the same two twinkle groups. Atmospheric overlays, rain and lightning fill the above-ground viewport, and low overcast fills upward with a cap rather than repeated scallops. Sun/moon arcs and ordinary cloud altitudes use the added sky; fireworks and Fleet Week jets rise without extra copies. Ground, shore, city, bridge/crown lights, horizon fog, street wisps and mounted decorations remain scenery-anchored. Splashes keep their rail contacts and the subway remains dry.

Cable-car bell and Live weather default on. Display scaling calibrates DPI; Scene sizing controls artwork size independently. For exact option strings, defaults and merge examples—including Fit height, fixed 2× and restoring Automatic—read [README Settings](README.md#settings). The bell is additional to Herdr's own done sound. To use it as Herdr's done sound instead, set that sound to the supplied bell and turn Cable-car bell off.

The live scene, the 120-second scripted demo, a six-idle-train daytime still and a twelve-train busy daytime scene are available. Demos do not fetch weather or ring the bell. The scripted cast is MISSION, CASTRO, SUNSET, HAIGHT, MARINA, PRESIDIO, then arriving RICHMOND and DOGPATCH; the busy scene adds NOPA, BAYVIEW, EXCELSIOR and GLENPARK. The scripted demo shows clear day, fog, dusk rain, night and a thunderstorm, plus helper cars, arrivals, departures and fireworks.

## Built from

Needs herdr-app 0.1.19 or newer (it uses layout options).

Read the local Herdr AGENTS.md and type declarations before rebuilding. For installation, read the recipe and every file, disclose network access, preserve the person's existing files and settings, and rename this layout and its mod paths if their names are already taken. Prefer default Spread out/Every space for mixed setups; use By tab/Shown space only for a few two-pane tabs, By space for projects separated into spaces, By program to distinguish programs, and pins for particular wishes.

The root row in `layouts/herdr-sfmta.json` contains the `sidebar` column and `work` column described above. Shipped mods provide `workspace-chrome` (brand/footer), `spaces`, `tabs`, `pane` (pane headers), `files`, `changes` and `workspace-status`. The only custom block is `sfmta`, using `herdr-sfmta`. Theme tokens provide the surrounding `chrome`, `canvas`, `background`, `border` and `accent` colours. Root `preview` is `layouts/herdr-sfmta.png`.

Root `options` exposes seven controls in Settings > Look: `levels`, `scope`, `display_scale`, `scene_scale` and `pixel_scale` are choices; `bell` and `weather` are switches. Use the authoritative [README Settings reference and sizing examples](README.md#settings). Merge preferences under `settings.json` → `layouts` → `herdr-sfmta`, or the renamed layout's actual id, preserving every other preference. Choice values are strings. Scene sizing defaults to `"auto"`; Fixed pixel size defaults to `"3"` and is ignored unless the mode is `"fixed"`. `config.json` remains pins only.

Block props are `{}` for live, `{"demo": true}` for the 120-second demo, `{"demo": "still"}` for six idle trains and `{"demo": "busy"}` for twelve trains. Switch away and back after changing demo props or the pins file. The pins file ships as `{ "pins": [] }`; a combined-matcher example is:

```json
{ "pins": [{ "space": "writing", "tab": 2, "program": "codex", "name": "MISSION", "level": "subway", "side": "east" }] }
```

`level` is required (`elevated`, `street`, `subway`) unless `livery` is supplied; `side` is optional (`west`, `east`). For example, `{ "name": "DOCS", "livery": "boat" }` selects street-east and the boat. Livery names are trimmed, lower-cased and checked against `SCENE.liveries`; a supplied level or side must agree with that livery. Every pin still needs at least one matcher. See the README's appendix sheet for livery names. Invalid pins are dropped with a logged count, malformed JSON is logged, and a missing file means no pins.

Every file in `mods/herdr-sfmta/` has a role:

| File | Role |
|---|---|
| `mod.json` | Mod metadata and `main.js` entry point. |
| `main.js` | GPUI View, live snapshots, options/pins, persisted placement and livery seeds, weather fetch/cache, timers, focus and bell. |
| `placement.js` | Pure pin validation, sticky/fixed placement and helper ancestry counting. |
| `livery.js` | Pure seeded paint selection, livery-name lookup and helper-car sheets. |
| `layout.js` | Pure viewport sizing, rank-to-track slots, stop positions and available car room. |
| `world.js` | Pure train simulation, naming, movement legs, helper parts, labels, board rows, signs, urgency, bell/firework events and next wake time. |
| `draw.js` | GPUI scene composition, native motion, boards, hover cards, hit targets, sky, weather, lights and per-part car drawing. |
| `sftime.js` | Pure San Francisco clock using the US daylight-time rule in force since 2007; no Intl dependency. |
| `sky.js` | Pure sky/moon calculations, observation normalization, freshness and clear-weather value. |
| `calendar.js` | Scenery seasons and Lunar New Year date table. |
| `crown.js` | Night identity, holiday palettes and Salesforce Tower light frames. |
| `demo.js` | Scripted 120-second cast, helpers, skies, still/busy modes and next change time. |
| `config.json` | User pins only; no layout options. |
| `art.gen.js` | Generated `SPRITES` metadata and `SCENE` geometry, extra-car sheets/gaps and `SCENE.liveries`: `{ fline: [{ name, sheet, weight, recalls, pcc }], cablecar: [{ name, sheet, weight, recalls, trailer }] }`. |
| `art/` | Generated crisp-edge SVGs, one per sprite/flip/sky-phase combination as applicable. |
| `bell.mp3` | Synthesized two-strike cable-car bell. |

`SCENE.trains` holds kinds, not paint names: `[["bart-classic", "bart-new"], ["cablecar", "fline"], ["muni-red", "muni-orange"]]`. `SCENE.liveries.fline` has 38 entries: 30 PCC schemes at weight 178 each, three Milan paints at 80 each, New Orleans/Melbourne/Car 1 at 120 each and two boats at 30 each (total 6000). `SCENE.liveries.cablecar` has 14 entries: 12 Powell paints at 190 each and two California paints at 60 each (total 2400). `SCENE.liveries["bart-new"]` has `bart-new` (weight 3) and `barty` (weight 1). `name` is the unique pin name, `sheet` the lead sprite sheet, `weight` a positive integer, `recalls` a short label, `pcc` marks PCC schemes, `trailer` names the matching cable-car trailer sheet, and `car` names a new BART paint's matching middle-car sheet. Streetcar and cable-car entries in `SCENE.cars` have only `gap` (3 and 0 respectively); their follower sheets come from `livery.js`.

The custom mod uses `View`, `div` and `image` from `gpui-kit`. Its Herdr interfaces are `agents()` for status data; `panes()` for terminal pane order and focus targets; `spaces()` for tab membership, scope and indices; `terminals()` for live helper parent chains and the agent's process id when available; `settings()` for zoom; `layoutOptions()` for the seven controls; `props()` for demo selection; `run("pane.focus", { pane })` for clicks; `setAgentOrder()` for the real agent ordering; `readTextFile()` and `appHome()` for its pins; `playSound()` for the bell; `checking()` to suppress weather during checks; `window()` for platform and visibility; and `theme()` for tags and hover colours. `fetch()` gets weather. `localStorage` keeps `herdr-sfmta.weather`, `herdr-sfmta.places` and `herdr-sfmta.rolls` (terminal address to livery seed); malformed stored JSON falls back to no reading/empty memory. Write placement and seed storage only when their JSON changes. There is no process execution.

Build art by editing `tools/draw.py`, which uses Pillow to draw original pixel sheets and write `assets/sprites.json` and `assets/scene.json`; run `tools/build.py` to compile crisp SVG rectangles and `art.gen.js`, optionally rendering a PNG preview or the fleet sheet with `--fleet docs/img/fleet.png`. `tools/bell.py` uses numpy and ffmpeg to synthesize the bell. Commit generated output, but edit only its generator. See [development](docs/DEVELOPMENT.md) for sheet, scene, `SCENE.cars` and `SCENE.liveries` formats. Muni lead and car sheets are unphased so underground colours stay unchanged; all other train/car sheets get sky variants. Every train/car sheet has `dark`, `lit`, `open`, `roll-a`, `roll-b` frames. Parts face right and bottom-align to the lead's wheel line.

It makes one kind of request: `GET https://api.weather.gov/stations/KSFO/observations?limit=12` when it starts and every 10 minutes, for San Francisco's weather. Turn it off with Live weather in Settings > Look. It runs no programs and reads no files outside its own folder.

A fan project. It is not affiliated with or endorsed by SFMTA, BART, or any company or building shown, and it uses no logos or wordmarks.

Code: MIT (`LICENSE`). Art in `assets/`, `mods/herdr-sfmta/art/`, `docs/img/`, `preview.png`, `layouts/herdr-sfmta.png` and the bell `mods/herdr-sfmta/bell.mp3`: CC BY 4.0 (`LICENSE-ART`).

## Watch out

- Herdr reports pane order, not geometry or split direction. “Left pane” means the earlier terminal pane, not an inspected screen coordinate. Count shells in that order; exclude nonterminal panes.
- Gather agent panes from every tab, not only the first three. For Shown space only, remember living agents elsewhere but do not let their remembered places occupy this call's visible seats. Drop dead addresses. Keep sticky places across JSON serialization.
- Use native `left` transitions and opacity loops, not JavaScript frame timers. Give looping elements stable ids; start dim/flip overlays at opacity zero. Rolling frames overlap in opacity rather than becoming translucent together. On a train's first frame draw its segment start, then notify after 16 ms so the native position transition can begin.
- Flipping boards need one opaque base row plus overlapping timed layers; with K rows, layer k has opacity from `-60*k/K` to `60*(1-k/K)`. For a two-row cell the period is `2*3000` ms, so each name shows about 3 seconds. For K >= 3 the period is `2*K*3000` ms, so middle rows show for 3 seconds and end rows for 6 seconds. Its click target is the cell's urgency winner, not whichever row is visible.
- A moving train never changes length or jumps. Compute capacity from its block width; attach/detach at a stop or before the next entry. Bottom-align every extra car; keep the label centred on the lead and the balloon over its nose.
- Paint never changes on a visible train. Read each selected sheet's width from `SPRITES["<sheet>.lit"].w`; one-off streetcars and California cars differ from PCC and Powell cars.
- Seeds come from the terminal address and the agent's process id at first sight, with a stored random fallback when Herdr omits the process. Keep the seed while that address belongs to a living agent, even outside the shown space; drop it when the agent is gone.
- Livery pin names are unique across streetcars and cable cars; a name fixes its kind, level and side.
- Display DPI scaling is not exposed by Herdr. Auto is only an OS assumption; calibrate Display scaling separately from Scene sizing. `viewport({ width, height }, zoom, displayScale, mode = "auto", pixels = "3")` in `layout.js` returns `{ P, W, H }`: art-pixel size in unzoomed host units and whole-art-pixel viewport dimensions. Read the nominal height from `SCENE.h`.
  - Automatic: `k = max(1, floor(height*zoom*displayScale/SCENE.h + 0.02))`, `P = k/(displayScale*zoom)`, `W = floor(width/P)`, `H = floor(height/P)`; preserve the existing tolerance.
  - Fit height: `P = height/SCENE.h`, `W = floor(width/P)`, `H = SCENE.h` exactly; fractional physical pixels may soften edges.
  - Fixed: `k = Number(pixels)`, `P = k/(displayScale*zoom)`, `W = floor(width/P)`, `H = floor(height/P)`. It may intentionally crop the skyline.
  - Scene offset is `oy = H-SCENE.h`, added headroom is `max(0, oy)`. Keep ordinary scenery at authored y plus `oy`; extend only the adaptive sky/effects. Use sprite metadata for tiling dimensions.
- San Francisco daylight time begins at 10:00 UTC on March's second Sunday and ends at 09:00 UTC on November's first Sunday. Pass one clock object to sky, calendar, crown and clock hands. The crown's night runs noon-to-noon so the same piece lasts all night. The rule is intended for instants since 2007.
- Remote helper parent ids may lack their machine prefix. Normalize them against the child's address before walking parents; stop at a missing record or after 16 hops. Finished helpers do not count, and a helper with its own train is not double-counted.
- Bridges and sea lions disappear below 900 art px of strip width; hills below 1100. Crowded halves may overlap. Crown moving-holiday dates end in 2030; Lunar New Year scenery dates end in 2035. Scenery dates are fixed windows, not a live events calendar.
- The entire layout changes, including the sidebar, tabs, panes and status bar. There is no shipped key binding. An optional `keys.json` merge is `"layout:herdr-sfmta": { "ctrl-shift-i": "layout.toggle:sfmta" }`; ask before replacing an existing binding.
- The mod bell is additional to Herdr's sound. To use it instead, merge `"sounds": { "done": "mods/herdr-sfmta/bell.mp3" }` into settings and disable the layout's `bell` option.
- `herdr-app check` checks initial rendering only. Also inspect the running window, deferred states and `herdr-app status`; a headless environment that cannot open a window is not evidence of a successful check.

## Done when

- The pure-module tests pass in the default timezone, Asia/Tokyo and America/Los_Angeles, including placement persistence, pins, helper ancestry, board urgency, cars, full-speed entry, naming and daylight-time boundaries. Rebuilding art twice succeeds and the second build changes no generated files. There are 20 generated SVG filenames beginning with muni-.
- A running client reports no mod errors. At 5 seconds into the scripted demo, working, idle, blocked and done are all visible. At 48–55 seconds MISSION is a four-car BART. After 45 seconds an elevated board row shows different names in captures 3 seconds apart. At 90 seconds Muni body colours match the daytime colours while BART is night-tinted. A newly entering BART covers its first 90 art pixels at about 220 art pixels/second, within 10%.
- With Train levels set to By tab and Trains for set to Shown space only, a tab's first pane is west and second east on the tab's level. In Automatic, art is crisp on both a 150%-scaled display and a 200%-scaled display with 0.9 zoom; where the chosen scale is 3×, one of the nine three-pixel sampling offsets reproduces nontext art exactly when reduced and enlarged by nearest neighbour.
- Exercise Automatic, Fit height and fixed 2× in a native client without changing DPI or pins. Fit fills the scene height and may soften edges; Fixed respects the chosen screen-pixel size, allowing intentional top cropping. At viewport heights 125, 150 and 250 art pixels, visible stars/twinkle and weather fill the available sky, scenery/light mounts and horizon fog stay anchored, splashes meet rails and the subway stays dry. With H=250, the horizon is y175, rain stops at y212, and splashes are at y162/206. Verify native animation as well as captures, then restore the person's original settings, including absent keys and any renamed layout id.
- Changing Train levels to Spread out updates the scene within a second and follows the fill order. Every space includes an agent in another space; clicking it focuses its real pane there. A pin for a current train's full name puts it on the specified level and side after switching away and back. Remove the test pin and restore the person's settings afterward.
- Starting two live background helper terminals under an agent adds two cars within a pass, as room permits; removing them removes the cars at the next stop or pass. A helper with its own train is not counted twice.
- Pictures show only the public demo cast, with no private terminal text, tabs or branches. `preview.png` is 2400×1500 and `layouts/herdr-sfmta.png` is 640×400. `docs/img/` contains `demo.gif`, all four `status-*.png` images, day/dusk/night skies, fog/rain weather, all six season images, helpers and busy scenes. The old `docs/preview*.png` files are absent and this recipe is under 60,000 bytes.
