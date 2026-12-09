# herdr-sfmta

A Herdr layout: a San Francisco railway above your terminals where every coding agent is a train.

![The railway](docs/img/demo.gif)

## Install

Give your coding agent this prompt:

```text
Read ~/.config/herdr-app/AGENTS.md, then add this layout: https://github.com/jaredlyon/herdr-sfmta
```

Needs herdr-app 0.1.19 or newer (it uses layout options).

It makes one kind of request: `GET https://api.weather.gov/stations/KSFO/observations?limit=12` when it starts and every 10 minutes, for San Francisco's weather. Turn it off with Live weather in Settings > Look. It runs no programs and reads no files outside its own folder.

## For Coco

![Coco asleep at the Ferry Building](docs/img/coco.png)

For Coco (Coconut), my black and grey Maine Coon, who moved on from me in the autumn of 2025. The stationmaster is drawn after her, and her art here is dedicated to her. I miss her very much.

## Reading the railway

| Status | Picture | What you see |
|---|---|---|
| Working | ![Working](docs/img/status-working.png) | A lit train crosses left to right, leaves by the right edge and comes back in from the left 10 to 20 seconds later. |
| Idle | ![Idle](docs/img/status-idle.png) | A dark train waits in the yard. |
| Blocked | ![Blocked](docs/img/status-blocked.png) | The signal turns red at once, an alert balloon appears, and the train stops at the signal. |
| Done | ![Done](docs/img/status-done.png) | Doors open at the Ferry Building, a parcel balloon appears, and the cable-car bell rings. |

Trains always face and move right. When an agent exits and its pane returns to a shell, its train leaves by the right edge.

## Where trains go

Choose **Train levels** in Settings > Look:

- **Spread out** (default): fill the railway in the order agents are first seen. Train 1 is elevated-west, 2 elevated-east, 3 street-west, 4 street-east, 5 subway-west, 6 subway-east, then 7 elevated-west in a second block. The pattern repeats without a train limit. A train keeps its place when another exits; a new agent fills the lowest free place.
- **By tab**: tab 1 is elevated, tab 2 street, tab 3 subway, tab 4 elevated again, and so on. Within a tab, the first and third terminal panes go west, the second and fourth east. A lone pane goes west. This uses pane order, not measured screen position.
- **By space**: the first space is elevated, the second street, the third subway, and the pattern repeats. Trains fill alternating sides on their space's level and keep their places when a neighbour exits.
- **By program**: agent program keys are sorted alphabetically; the first gets elevated, the second street, the third subway, then the pattern repeats. Within each level, trains take alternating sides and keep their places while that program remains assigned to the same level.

**Trains for** defaults to **Every space**. Choose **Shown space only** to show just the active space. Plain shells do not get trains. When many trains share a half, they share its track and may overlap.

![A busy railway](docs/img/busy.png)

## For the agent installing this

Fit the settings to the person's setup rather than rearranging their terminals:

| Their setup | Settings |
|---|---|
| One agent per tab, or anything mixed | Leave the defaults: `levels: "spread"`, `scope: "all"`. |
| A few tabs, each split in two | `levels: "tab"`, `scope: "shown"`. |
| One space per project | `levels: "space"`. |
| Several agent programs they want told apart | `levels: "program"`. |
| A specific train belongs on a specific track | Add a pin. |

Use Settings > Look, or merge the relevant keys into `~/.config/herdr-app/settings.json`, preserving other settings:

```json
{ "layouts": { "herdr-sfmta": { "levels": "tab", "scope": "shown" } } }
```

For artwork size, use [Scene sizing and its settings examples](#scene-sizing); keep Display scaling for screen DPI calibration.

Pins live in the installed `mods/herdr-sfmta/config.json`, which ships as `{ "pins": [] }`. For example:

```json
{
  "pins": [
    { "space": "writing", "level": "street" },
    { "tab": "reviews", "level": "elevated", "side": "east" },
    { "tab": 2, "level": "street", "side": "west" },
    { "program": "codex", "level": "subway" },
    { "name": "MISSION", "level": "elevated", "side": "west" },
    { "name": "DOCS", "livery": "boat" }
  ]
}
```

`level` is required (`elevated`, `street` or `subway`) unless the pin names a `livery`. `side` is optional (`west` or `east`); without it the train gets a free place on that level. A `livery` selects its own level and side; supplying a level or side that contradicts it makes the pin invalid. Livery names are printed on the [appendix sheet](#appendix-every-train). Each pin needs at least one matcher: `space` name, `tab` name or positive tab number, `program` key or display name, or full train `name` before shortening. All matchers on a pin must match; strings, including livery names, are trimmed and case-insensitive. The first matching pin wins, overriding Train levels. Invalid pins are ignored with a count in the log; invalid JSON is logged. Switch away from this layout and back after editing the pins file.

## Helpers ride along

Each live helper terminal adds a car to its parent agent's train: at most four extra cars, and only as many as fit in its block. Helpers that do not fit appear as `+N` on the name tag. Cars attach or detach while the train is standing or off screen, never mid-run.

BART and Muni gain cars. The cable car pulls passenger trailers painted to match it, as the 1873 dummy-and-trailer trains did. Following F-line streetcars get random PCC schemes, no two alike and different from a PCC lead; they are never one-off cars.

A helper with its own agent pane is its own train, not an extra car on its parent. Sub-agents running inside an agent program that are not Herdr terminals add no cars.

![Helper cars](docs/img/helpers.png)

## Liveries

The streetcar, the cable car and the new BART train get a random paint for each agent run and keep it until that agent program ends. A new agent in the same pane gets a fresh pick, which can repeat a previous paint. Every machine showing the same agents gets the same pick when Herdr reports the agent's process; otherwise each machine keeps its own pick. The original BART cars and both Muni trains (silver and red, and the 1975 "Sunset" white and orange) do not change. Paint changes wait until the train is off screen.

| Vehicle | Paint or car | Chance per pick |
|---|---|---|
| Streetcar | Each of the 30 PCC schemes | About 3 times in 100 each |
| Streetcar | A Milan tram: orange, two-tone green, or yellow and white | 1 in 25 together |
| Streetcar | New Orleans 952 | 1 in 50 |
| Streetcar | Melbourne W2 | 1 in 50 |
| Streetcar | Muni Car 1 | 1 in 50 |
| Streetcar | A Blackpool boat: green trim or red trim | 1 in 100 together |
| Cable car | The 12 Powell paints | Equally likely; together 19 times in 20 |
| Cable car | A California Street car: maroon, or green and cream | 1 time in 20 together |
| New BART train | The 2026 BARTy wrap, plain blue (the mascots are left off) | 1 in 4 |

See [every train and livery](#appendix-every-train) below, including the names to use in pins.

## Boards, clicks and Coconut

Each departure-board row represents one level and side. When it holds several trains it flips through them about every three seconds. Click a train to go to that agent, including one in another space. Click a board row to go to its most urgent train: blocked longest first, then done longest, working, idle. Hover a train for its status, task and branch.

Coconut, the grey Maine Coon stationmaster in the red cap, sleeps, sits up when someone is done, and raises her flag when someone is blocked. Click her to go to the agent blocked longest, or, if none is blocked, the one done longest.

Train names use the first available name: omp session name, pane name, explicitly named tab, meaningful terminal title with status marks removed, program name, app name, then tab name. A path, terminal address or bare program title is not a meaningful task title. Tags shorten names to 10 characters; helper counts and wait times follow the name.

## Settings

These options are in Settings > Look:

| Option | Default | Choices / effect |
|---|---|---|
| Train levels (`levels`) | Spread out (`spread`) | `spread`, `tab`, `space`, `program`; see Where trains go. |
| Trains for (`scope`) | Every space (`all`) | `all` or Shown space only (`shown`). |
| Display scaling (`display_scale`) | Auto (`auto`) | Auto assumes 200% on macOS and 100% elsewhere. Choose `100`, `125`, `150`, `175` or `200` if pixels look uneven. |
| Scene sizing (`scene_scale`) | Automatic (crisp) (`"auto"`) | `"auto"`: whole screen pixels; `"fit"`: Fit height; `"fixed"`: Fixed pixel size. |
| Fixed pixel size (`pixel_scale`) | 3× (`"3"`) | `"1"`, `"2"`, `"3"`, `"4"`, `"5"`, `"6"`: screen pixels per art pixel, used only when Scene sizing is Fixed pixel size. |
| Cable-car bell (`bell`) | On (`true`) | Ring when an agent finishes. |
| Live weather (`weather`) | On (`true`) | Fetch San Francisco's weather every 10 minutes. Off gives clear skies. |

The layout's `sfmta` block takes props: `{}` for your agents, `{"demo": true}` for a 120-second scripted demo, `{"demo": "still"}` for six idle trains by day, or `{"demo": "busy"}` for twelve trains by day. Demos do not fetch weather or ring the bell. Pins are the separate `mods/herdr-sfmta/config.json` file described above.

The bell rings as well as Herdr's own done sound. To use it as Herdr's done sound instead, merge `"sounds": { "done": "mods/herdr-sfmta/bell.mp3" }` into `settings.json` and switch **Cable-car bell** off.

### Scene sizing

**Automatic (crisp)** keeps the existing whole-screen-pixel sizing and is the default. **Fit height** fills the strip height with the 125-art-pixel scene; fractional scaling may soften pixel edges and text can be small. **Fixed pixel size** uses the selected 1×–6× size: smaller sizes show more sky; larger sizes can intentionally crop the skyline. At 1× and 2× on most screens the departure boards are too small for their text, so names and statuses run together; use 3× or larger if you read the boards. You can also resize the railway strip.

**Display scaling** calibrates screen DPI, not artwork size. Its Auto value assumes 200% on macOS and 100% elsewhere; leave a correctly calibrated value alone when changing Scene sizing. Automatic and Fixed keep art pixels whole on screen when DPI is calibrated correctly; Fit height may use fractional pixels.

Use Settings > Look, or merge one of these fragments into `~/.config/herdr-app/settings.json`. Preserve all other keys and preferences; these are not replacement files. If the layout was renamed during installation, replace `herdr-sfmta` with that layout's actual id. Choice values are strings, validated by Herdr.

Fit the scene to the strip height:

```json
{ "layouts": { "herdr-sfmta": { "scene_scale": "fit" } } }
```

Use two screen pixels per art pixel:

```json
{ "layouts": { "herdr-sfmta": { "scene_scale": "fixed", "pixel_scale": "2" } } }
```

Restore the default Automatic sizing:

```json
{ "layouts": { "herdr-sfmta": { "scene_scale": "auto" } } }
```

`pixel_scale` defaults to `"3"` and is ignored outside `"fixed"` mode, so resetting to `"auto"` does not require removing it. These changes apply per client and update the running scene. Keep `mods/herdr-sfmta/config.json` for pins only; no DPI, pin or app-code changes are needed.

## Sky, weather and seasons

The clock, sky, moon, seasons and weather are always San Francisco's, wherever you are. The sky passes through dawn, day, golden hour, dusk and night. From dusk to dawn, windows glow, stars twinkle, bridge lights and beacons shine, and lamps flicker. Salesforce Tower's crown runs a nightly light piece, with holiday colours for Lunar New Year, Valentine's Day, Holi, Pride, July 4, Halloween, Día de los Muertos, Diwali, Christmas and New Year's Eve.

![Day](docs/img/sky-day.png)
![Dusk](docs/img/sky-dusk.png)
![Night](docs/img/sky-night.png)

Weather includes cloud, low cloud, fog, haze, smoke, drizzle, rain and thunder. Snow, sleet and hail draw as rain. A reading older than three hours gives clear skies. The subway stays dry and keeps its lighting and train colours at every hour.

When smaller artwork leaves extra sky above the bottom-aligned scenery, the upper sky color, stars and their twinkle fill that space. Cloud tint, haze, smoke, fog, rain and lightning cover the full above-ground viewport; low overcast fills upward without repeating its scalloped edge. The sun and moon arc into the added sky, ordinary clouds spread through it, and fireworks and Fleet Week jets rise into it without adding copies.

The horizon colors, ground, shore, city, bridge and crown lights stay attached to the scenery. The horizon fog bank, street fog wisps and mounted seasonal decorations keep their positions relative to it; rain splashes still meet the rails and the subway stays dry. Enlarging Fixed pixel size can crop the top of this view rather than moving the scenery to fit.

![Fog](docs/img/weather-fog.png)
![Rain](docs/img/weather-rain.png)

| Season | San Francisco dates | Picture |
|---|---|---|
| Lunar New Year | New Year's Day through 14 days later, inclusive. Listed New Year's Days: 2026 Feb 17; 2027 Feb 6; 2028 Jan 26; 2029 Feb 13; 2030 Feb 3; 2031 Jan 23; 2032 Feb 11; 2033 Jan 31; 2034 Feb 19; 2035 Feb 8. | ![Lunar New Year](docs/img/season-lunar.png) |
| Pride | All of June. | ![Pride](docs/img/season-pride.png) |
| Fleet Week | October 5–13. | ![Fleet Week](docs/img/season-fleetweek.png) |
| Halloween | October 20–31. | ![Halloween](docs/img/season-halloween.png) |
| Winter | December 1–30. | ![Winter](docs/img/season-winter.png) |
| New Year | December 31–January 2. | ![New Year](docs/img/season-newyear.png) |

When three agents finish within five minutes, fireworks run for 60 seconds, at most once per 30 minutes.

## What it sends over the network

It makes one kind of request: `GET https://api.weather.gov/stations/KSFO/observations?limit=12` when it starts and every 10 minutes, for San Francisco's weather. Turn it off with Live weather in Settings > Look. It runs no programs and reads no files outside its own folder.

## Limits

- Bridges and sea lions hide below 900 art pixels of strip width; the hills hide below 1100.
- Many trains on one half may overlap; no agent in scope is deliberately omitted.
- Moving holiday dates for the crown are listed through 2030; Lunar New Year scenery dates through 2035.
- This layout replaces the whole window: sidebar, tabs, railway strip, panes and status bar, not just the strip.
- No key binding is shipped. To hide and show the strip, merge `"layout:herdr-sfmta": { "ctrl-shift-i": "layout.toggle:sfmta" }` into `keys.json`, keeping any existing bindings you want.

## Appendix: every train

![Every train and livery](docs/img/fleet.png)

Each car is shown lit by day with its pin name and what it recalls.

## Credits and licence

By Jared Lyon, 2026. Coconut was the inspiration for the [stationmaster](#for-coco).

A fan project. It is not affiliated with or endorsed by SFMTA, BART, or any company or building shown, and it uses no logos or wordmarks.

Code: MIT (`LICENSE`). Art in `assets/`, `mods/herdr-sfmta/art/`, `docs/img/`, `preview.png`, `layouts/herdr-sfmta.png` and the bell `mods/herdr-sfmta/bell.mp3`: CC BY 4.0 (`LICENSE-ART`).

History and fleet references: the Cable Car Museum's [dummy-and-trailer cars](https://cablecarmuseum.org/the-cars.html), and Market Street Railway's [F-line FAQ](https://www.streetcar.org/wheels-motion/faq/), [streetcar roster](https://www.streetcar.org/streetcarroster/) and [cable car pages](https://www.streetcar.org/cablecars/). The F-line fleet includes 32 PCC cars in 29 paint schemes.

For builders: [recipe](RECIPE.md) · [development and manual installation](docs/DEVELOPMENT.md).
