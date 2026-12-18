# AbsentMotion toolset for AI

This page is for an AI (or a person writing for one) who needs to know **what AbsentMotion can do** and **how to set each effect**.
The catalog in [`docs/ai/`](ai/) is made from the app's own effect definitions, so it always matches the app.

- Catalog version: the `version` field in `docs/ai/effects-index.json` (the app version it was made from).
- Do not edit `docs/ai/` by hand. Run `python3 tools/gen_ai_catalog.py` after any change in `shared/assets/effects/`.
  `python3 tools/gen_ai_catalog.py --check` exits with 1 when the catalog is out of date.

## How to read it

1. Read [`ai/effects-index.json`](ai/effects-index.json) first. It lists every effect with its id, name, category, a one-sentence
   `summary` (the first sentence of the full `description`), number of parameters and the `file` that holds the full definition. Pick the effect there.
2. Open that file in `ai/effects/` (one file per category, split in parts when large) and find the effect by `id`.
3. Set the parameters with the rules below.
4. To map an effect id from an Alight Motion project (or an older AbsentMotion id, `absent.*`) to the current effect id, use
   [`ai/alight-map.json`](ai/alight-map.json): `{"map": {"<source id>": "<effect id>"}}`. Alight ids look like `com.alightcreative.effects.gaussianblur`.
   Some Alight parameters are renamed or rescaled on import; the catalog does not record that. See [`ALIGHT_COMPATIBILITY.md`](ALIGHT_COMPATIBILITY.md).

## Effect definition

```json
{"id":"gaussianblur","name":"Gaussian Blur","category":"blur","since":"5.3.2","native":true,
 "description":"...","params":[{"id":"strength","label":"Strength","type":"float","default":0.15,"min":0,"max":1,"step":0.001}]}
```

| Field | Meaning |
|---|---|
| `id` | Stable name. Use it, not `name`, which is for people and is translated. |
| `category` | One of: `color`, `blur`, `distort`, `drawing`, `procedural`, `key`, `opacity`, `move`, `repeat`, `3d`, `text`, `other`. |
| `since` | App version that added the effect. Missing = older than the version history. |
| `native` | `true` when the engine draws it natively. |
| `aliases` | Other names people use for it. |
| `presets` | Ready-made parameter sets: `[{"name", "params": {id: value}}]`. Only the listed parameters differ from the defaults. |
| `shortcuts` | One-tap actions that add the effect together with other changes (for example 3D Text). |
| `images` | Picture files the effect uses, in `shared/assets/effects/`. |

## Parameters

Every parameter has `id`, `label`, `type` and `default`. Always send values by `id`.

| `type` | Value | Notes |
|---|---|---|
| `float` | number | Keep it between `min` and `max` when they are given. `step` is the slider step. `percent: true` means the app shows the value as a percentage, but you still send the fraction (0.75 is shown as 75%). `unit` is shown next to it (for example `Hz`). `pixels: true` means project pixels. |
| `angle` | number in degrees | May be negative or more than 360, as `min` and `max` allow. |
| `choice` | integer index | `0` is the first entry of `options`. Never send the label. |
| `switch` | `true` or `false` | |
| `color` | `"#RRGGBB"` | |
| `point` | `[x, y]` | Two numbers, in project pixels when `pixels: true`. |
| `text` | text | Free text. With `palette: true` it is a list of hex colors without `#`, separated by spaces (see Palette Map). |

Other keys:

- `when`: the parameter only matters when other parameters have one of the listed values, for example `{"style": [1]}` means
  "when `style` is 1". Leave it at its default otherwise.
- `section`: groups parameters in the app's panel (`advanced`, `palette` ...). Only for layout.
- `hidden`: not shown to people. Leave it at its default unless a preset sets it.
- `legacyDefault`: the default old projects were saved with. Use `default` for new work.
- `slider`, `slow`, `drag`, `layerTime`, `palette`, `header`, `after`: how the app draws or handles the field. They do not change the value.

## What to be careful about

- Effect parameters can be keyframed (see the README: any value, including effect parameters, can be keyframed). Which parameter types can be keyframed is not recorded in the catalog.
- Several effects can sit on one layer, in order. Order changes the result (blur then glow is not glow then blur).
- Some effects work on the layer's pixels (blur, color), some on its shape or transform (Move), and some on what is behind it
  (Copy Background, Magnify Background). Read the `description`.
- Stay inside `min` and `max`.

## Categories

| `category` | Label in the app | What is in it |
|---|---|---|
| `color` | Color & Light | Hue, levels, gradients, tone, palettes, color replacement |
| `blur` | Blur | Gaussian, directional, radial, lens, streaks, warp blur |
| `distort` | Distort/Warp | Twirl, bulge, ripple, wave, tiles, glass, displacement maps |
| `drawing` | Drawing & Edges | Glow, outline, shadows, halftone, ASCII, lens flare, pixelate |
| `procedural` | Procedural | Shapes, stripes, stars, clouds, noise, particles, lightning |
| `key` | Matte/Mask/Key | Chroma and luma key, spill, matte tools, wipes, feather |
| `opacity` | Opacity/Visibility | Dissolve, noise dissolve, blink, fade, flicker |
| `move` | Move/Transform | Shake, oscillate, swing, spin, pulse, path, tracking, beat effects |
| `repeat` | Repeat | Linear, radial, grid, scatter, along a path |
| `3d` | 3D | Cube, sphere, torus, prisms, extrude, scatter, fracture |
| `text` | Text | Progress, transform, shake, blips, spacing, font weight |
| `other` | Other | Everything else |

## Tools (add-ons)

The effects are one half of what AbsentMotion can be taught. The other half is **tools**: small JavaScript add-ons that read and
change the open project (`am.project`), work on videos and pictures (`am.trim`, `am.compress`, `am.frames`, `am.encode` ...) and
keep their own files. Their full reference is [`TOOLS.md`](TOOLS.md). An AI that writes a tool should read that page and use
only the permissions it needs.

## Files

| File | What |
|---|---|
| `ai/effects-index.json` | One line per effect: start here |
| `ai/effects/<category>[-n].json` | Full definitions, no shader code |
| `ai/alight-map.json` | Alight Motion (and older `absent.*`) effect ids to AbsentMotion effect ids |
| `tools/gen_ai_catalog.py` | Makes and checks all of the above |
