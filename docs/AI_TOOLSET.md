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

## Animations, loops and transitions

These are ready-made motions. The app writes each one as ordinary keyframes and effects on the layer, so the result stays
editable. They live in code (`Motions.kt`), so the catalog is made by reading that file; the generator stops with an error if the file
changes in a way it cannot read.

### `ai/animations.json`

- `limits`: `animationMs` = the shortest and longest In/Out animation, `loopMs` = the shortest and longest loop period, in ms.
- `inOut`: animations a layer can have when it **appears (In)** and when it **leaves (Out)**. The same animation works for both.
  - `category` is one of `categories`. `easing` is the curve used for **In**; **Out** uses its mirror image when the curve can be mirrored.
  - `looks`: changes to the layer's own transform. Every look moves between the layer's normal ("rest") value and an "away" value.
    In starts away and ends at rest; Out starts at rest and ends away.
    - `{"property":"opacity","away":0}`: fades to or from 0.
    - `{"property":"location","in":{x,y},"out":{x,y}}`: the away offset from the rest position, in project widths (x) and heights (y).
      `slide-left` has `in` x = 1 (comes in from the right side) and `out` x = -1 (leaves to the left).
    - `{"property":"scale","in":n,"out":n}`: the away scale as a multiple of the rest scale. A list `[x, y]` scales the axes differently.
    - `{"property":"rotation","in":deg,"out":deg}`: the away rotation in degrees, added to the rest rotation.
  - `effects`: effects added to the layer for the length of the animation. `effect` is an id from `effects-index.json`.
    Each `animated` parameter goes from `rest` to `away` over an Out animation and from `away` to `rest` over an In animation.
    `fixed` parameters stay the same.
- `loops`: motions that repeat for as long as the layer is shown. Each is one `effect` with `fixed` parameters. A text value is a
  formula: `hz` = 1000 ÷ the loop period in ms (cycles per second), `h` = the project height in pixels. For example
  `"magnitude":"0.015 * h"` is 1.5% of the project height.

### `ai/transitions.json`

Transitions join two clips. `durationMs` is the shortest and longest.

- `mode: "overlap"`: the two clips overlap in time for the whole transition. `mode: "cut"`: the transition runs half its length
  before the cut and half after it, on each clip's own side.
- `direction`: for slides, pushes and wipes, as named in the app.
- `looks` (`slide`, `scale`, `rotate`, `fade`): which transform changes are used. `effects`: effect ids the transition uses.
  Exact amounts live in the app; this file says what a transition is made of, not every number.

### `ai/shapes.json`

The shapes in the shape picker: `name`, `kind` (the app's shape id), `fillType` and `properties` with each one's `type`
(`float`, `vec2`, `bool`) and `default` value as text. Shapes drawn as strokes (such as Arc) also have `stroke`.

## Export (`ai/export.json`)

What the export screen offers, so an AI can choose settings that the app accepts.

- `video`: `resolutionsShortSide` (label and the short side in pixels), `frameRates`, `codecs` and `containers`.
  - A container lists the `videoCodecs` and `audioCodecs` it can hold. Only those pairs are offered.
  - `bitsVsH264` is the bitrate a codec needs compared with H.264 (1.0). `minAndroidApiInMp4Mov` is the lowest Android version (API level) that can
    use that codec in MP4 or MOV, when there is one.
  - `clearBackgroundPossibleWith` says which codecs can export a transparent background.
- `gif`: `maxShortSide` and `frameRates`.
- `audio`: `codecs`, `bitratesKbps` and `sampleRates` for the sound inside a video; `audioOnlyFormats` for exporting sound alone
  (`lossless` says whether the format is lossless).
- `images`: single-frame formats (`alpha` = can be transparent, `lossy`) and the `qualities` offered for lossy ones.
- `smoothing`: frame interpolation `methods`, strength `levels` and `motionBlurShutterDegrees` (shutter angle for each motion blur setting).

## Audio (`ai/audio.json`)

- `effects`: the audio effects of an audio layer or video clip (equalizer, filters, reverb, echo, compressor, noise gate, pitch, voice filter ...).
  Each has an `id` and `params` written like effect parameters: `min`, `max`, `default`, `unit`, `log: true` when the slider is logarithmic,
  and `choices` (send the index) for options.
- `presets`: ready-made chains. `effects` is a list of `{effect, params}` in order; only the listed parameters differ from the defaults.
- `voicePresets`: settings for the `voice` effect only.

## Speed ramps and camera moves (`ai/presets.json`)

- `speedRamps.presets`: each has `points` of `[position in the clip from 0 to 1, speed multiplier]`.
- `cameraMoves`: the one-tap moves for a camera layer (`id` and `label`).

## Palettes (`ai/palettes.json`)

- `effectPalettes.presets`: color lists for effects that take a palette (such as Palette Map), written as `#RRGGBB`. In an effect's setting the
  list is hex values without `#`, separated by spaces.
- `colorPickerPalettes`: the palettes that come with every color picker.

## Fonts (`ai/fonts.json`)

`bundled` lists the font families that ship inside the app and work offline: `family`, `category`, the `languages` it covers and its `styles`
(`weight` 100 to 900 and `italic`). The app has an online library of more families that is downloaded on demand; it is not in this catalog.

## Blend modes, brushes and easing (`ai/style.json`)

- `blendModes.categories`: every blending mode the layer panel offers, grouped as the app groups them. A layer's mode is stored as the `id`
  in its `blending` attribute; `normal` is the default.
- `brushPresets`: the freehand drawing tools (`drawTools`) and the brush presets. `look` has the full brush settings with every default filled in
  (`null` for the plain pen). The brush size at pressure p (0 to 1) is `minSize + (1 - minSize) * p^curve`, as a share of the brush width.
- `easingPresets.groups`: the presets of the keyframe easing editor. An easing is written as its `type` followed by its numbers, for example
  `cubicBezier 0.42 0 0.58 1`. Only the presets are described, not what every number of each type means.

## Built-in tools (`ai/builtin-tools.json`)

The limits of the tools that come with the app: Trim, Make a GIF, Extract Audio and Compress (levels, Discord size limits, custom sizes).
Times are in milliseconds and sizes in bytes. The Video Downloader has no entry. To automate the open project, write a tool (next section).

## Downloadable content (`ai/downloadable.json`, `ai/packs/`)

Everything in this section is **not installed by default**: the app downloads it when the person chooses it. Prefer the built-in effects and the bundled fonts. If you pick something from here, tell the person which pack or font has to be downloaded first.

- **Effect packs (More Effects).** `ai/downloadable.json` lists the packs (id, creator, description, effect count, licences, authors, parameter types, file names). The effects themselves are in `ai/packs/<pack>-<n>.json`, in the same format as `ai/effects/` plus `author`, `licence` and `usesImages`. An effect id is `<pack id>.<effect>`, for example `toji-motion.2d-tunnel`. Shader code, embedded images and render passes are left out (`usesImages` counts the images an effect carries).
- **The `wheel` parameter type** appears only in Ultra Motion.
- **Online fonts.** `onlineFonts.families` in `ai/downloadable.json` lists the Google Fonts families the app downloads when they are chosen.
- **Community.** Effects and tools shared in the Community tab change over time and are not listed.

### Licences and credit

The packs are made by different people and have different licences. Each effect keeps its own `author` and `licence`; that is the one that applies to it, not the licence of this repository.

| Pack | Effects | Licence given | Credit |
|---|---|---|---|
| `toji-motion` | 286 | GPL-3.0 | Toji Motion and Tanryu, collected by anxyis (anxy-patches) |
| `ultra-motion` | 209 | none given | Collected by Ultra Motion from many modders (github.com/Hibandd122/AlightMotionUltra) |
| `studio-fx` | 247 | CC BY 4.0 | Effect list from krutkrutaya's pull request #81, shaders written by the AbsentMotion team |
| `compositor-fx` | 147 | CC BY 4.0 | Effect list from krutkrutaya's pull request #81, shaders written by the AbsentMotion team |
| `classic-fx` | 69 | CC BY 4.0 | Effect list from krutkrutaya's pull request #81, shaders written by the AbsentMotion team |

When you reuse or quote the parameter lists of these effects, keep the author and licence with them. "None given" means the creator did not state a licence, so do not assume one.

### Updating

These files come from the packs published in the Community repository, so the generator needs internet for them: `python3 tools/gen_ai_catalog.py --packs`. It checks every pack against the size and SHA-256 in `shared/assets/effect-packs.json`. `--check` works offline and fails when the pack list, an effect id or the font catalog no longer matches these files.

## AI features (`ai/ai-features.json`)

Every AI feature runs on the device, after the person has downloaded its model once; nothing is uploaded. If the model is missing, the app asks to download it first, so say so when you suggest one. `models` lists every model with its licence, files and size; the features point at them by `id`.

- `actions`: the AI actions in the editor (Remove Background, Reduce Noise, Remove Background (video), Smooth Slowmo, Enhance, Remove Object, Split into layers). `needs` is the layer the person has to select, `offered` says when the action is shown at all (background removal needs the native engine library), and `note` means an earlier AI change on the same layer has to be undone first. Reverse is listed but never offered as an AI action.
- `layerChanges`: the mark an action leaves on a layer, and which attribute it changes.
- `removeBackground`, `removeNoise`, `removeObject`, `splitLayers`: the choices each has (quality, noise source) and the models they use. `<size>` in a text stands for the model's download size.
- `enhance`: the four modes with the largest clip size each accepts (`maxShortSide`), the options, and which model a run uses (`modelChoice`, first matching rule wins).
- `smoothSlowmo`: Low, Medium and High, each with its model. The same levels are used for AI frame interpolation in export.
- `captions`: the style fields with their defaults, the positions, 30 languages plus `auto`, and the two speech models. The high-precision model needs a phone with at least 5 GiB of RAM.

## Layers and project settings (`ai/layers.json`)

How a project is stored: the scene is XML, and every layer is an element whose name is its kind (`kinds`).

- `project`: attributes of the scene (size, frame rate, background color, nested-scene retiming).
- `layer.attributes`: what every layer can carry, with the default the app assumes when one is missing. `reads` is how the app reads it. Times are in milliseconds.
- `layer.transform`: location, pivot, scale, opacity, rotation, skew and tilt, with their defaults and how they are stored (rotation is stored negated, skew in radians).
- `layer.fillTypes`, `labelColours`, `lockValues`: the values those attributes take.
- `media`: the attributes of a layer that shows an image or a video, and the three fill modes (fill, fit, stretch).
- `text`: font, size, wrap width and alignment (the words are the `content` child).
- `look`: borders, shadow, stroke (caps, joins, end styles) and gradients, with their defaults.

Blend modes, easing and brush presets are in `ai/style.json`; effects on a layer are in `ai/effects`.

## Project files (`ai/project-format.json`)

Read this to write or change a project. A project is XML with `scene` as its root; an `.absproj` package is a zip holding `project.xml`, `manifest.json`, media and fonts.

- `scene`, `mediaDeclaration`, `layers`: the root's attributes, the media list, and the children a layer can have.
- `keyframes`: `<kf t v e>` inside a value element. **`t` runs from 0 to 1 across the layer, not in milliseconds.** `e` eases the segment that ends at that keyframe.
- `effects`: a built-in effect is `absent.<id>`, where `<id>` is the one in `ai/effects`.
- `valueLinks`: a number that follows another layer's number.
- `drawing`, `vectorPath`, `puppetPins`, `speed`, `audio`: brush strokes, hand-made shapes, puppet pins, speed curves and time remapping, audio layers and audio effects. Speed curve keyframes count time differently from all others.
- `example.xml`: a small project with text, shapes, keyframes, an effect, puppet pins and a drawing. Its element and attribute names are checked against the code, but it has not been opened in the app, so test a generated project by importing it.

**The example teaches syntax, not design.** Do not reuse its words, colours, shapes, layout, timing or effects. Take the design from what the person asked for and choose from the whole catalog. When the request leaves the style open, ask, or offer versions that really differ.

Camera, light and 3D model settings are under `special` in `ai/layers.json`.

## Video Downloader (`ai/downloader.json`)

The sites and kinds of link the tool recognises, what can be saved, and the add-on it needs first. Only download what you have the right to use.

## Not in the catalog

Community effects and tools (see above). Project file parts not listed in `ai/project-format.json` (for example camera tracking and stabilising data, sprite frames and element settings) are not spelled out. Editor settings that none of the sections above cover are not described here either.

## Tools (add-ons)

Beyond the catalog files, AbsentMotion can be extended with **tools**: small JavaScript add-ons that read and
change the open project (`am.project`), work on videos and pictures (`am.trim`, `am.compress`, `am.frames`, `am.encode` ...) and
keep their own files. Their full reference is [`TOOLS.md`](TOOLS.md). An AI that writes a tool should read that page and use
only the permissions it needs.

## Files

| File | What |
|---|---|
| `ai/effects-index.json` | One line per effect: start here |
| `ai/effects/<category>[-n].json` | Full definitions, no shader code |
| `ai/alight-map.json` | Alight Motion (and older `absent.*`) effect ids to AbsentMotion effect ids |
| `ai/animations.json` | In/Out animations and loops |
| `ai/transitions.json` | Transitions between clips |
| `ai/shapes.json` | The shape picker |
| `ai/export.json` | Export formats, codecs, resolutions, frame rates |
| `ai/audio.json` | Audio effects, audio presets, voice presets |
| `ai/presets.json` | Speed ramps and camera moves |
| `ai/palettes.json` | Effect palettes and color picker palettes |
| `ai/fonts.json` | The fonts that ship inside the app |
| `ai/builtin-tools.json` | Limits of the built-in tools |
| `ai/style.json` | Blend modes, brush presets, easing presets |
| `ai/ai-features.json` | AI actions, their options, models, captions |
| `ai/layers.json` | Project and layer settings, transform, text, media fill, borders, shadow, stroke, gradient |
| `ai/project-format.json` | The project XML, `.absproj` package, keyframes, easing, an example |
| `ai/downloader.json` | Video Downloader |
| `ai/downloadable.json` | Effect packs, online fonts and Community: what has to be downloaded first |
| `ai/packs/<pack>-<n>.json` | Parameters of every pack effect, with author and licence, no shader code |
| `tools/ai_catalog_ai.py` | Reads the AI feature sources |
| `tools/ai_catalog_layers.py` | Reads the layer, style and text sources |
| `tools/ai_catalog_project.py` | Reads the project format, special layers and downloader sources |
| `tools/ai_catalog_packs.py` | Downloads and reads the effect packs |
| `tools/ai_catalog_motion.py` | Reads `Motions.kt` and `shapes.xml` |
| `tools/ai_catalog_app.py` | Reads the font, export, audio, preset, palette, tool, blend, brush and easing sources |
| `tools/gen_ai_catalog.py` | Makes and checks all of the above |
