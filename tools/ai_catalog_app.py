"""Fonts, export, audio, presets, palettes and built-in tool limits for the AI catalog (used by gen_ai_catalog.py).

Everything is read from the app's own source files, as text, and written as plain data. When a file no longer looks
the way this module expects, it stops with an error, so the catalog never silently loses entries.
Only what works offline is listed: fonts that ship inside the app, not the online font library.
"""
import re
from pathlib import Path

from ai_catalog_motion import call_at, fail, label_of, number, read_strings, split_top, strip_comments

BASE = "shared/kotlin/app/absentmotion/"
FONT_CATALOG = BASE + "fonts/FontCatalog.kt"
EXPORT = BASE + "export/ExportOptions.kt"
AUDIO = BASE + "audio/AudioFx.kt"
TIMING = BASE + "model/VideoTiming.kt"
CAMERA = BASE + "model/CameraRig.kt"
PALETTES = BASE + "effects/Palettes.kt"
PICKER_PALETTES = BASE + "library/PaletteLibrary.kt"
TOOL_PLANS = BASE + "tools/ToolPlans.kt"
COMPRESS = BASE + "tools/CompressPlan.kt"
BLENDING = BASE + "ui/editor/panels/BlendingPanel.kt"
DRAWING = BASE + "model/DrawingModel.kt"
DRAWING_UI = BASE + "ui/editor/DrawingEditor.kt"
KEYFRAMES = BASE + "model/Keyframes.kt"
FONT_ASSETS = "shared/assets/fonts"


def source(root, path):
    return strip_comments((root / path).read_text(encoding="utf-8"))


def quoted(text):
    match = re.fullmatch(r'"((?:[^"\\]|\\.)*)"', text.strip())
    if not match:
        fail(f"expected a quoted text, got '{text[:40]}'")
    return match.group(1)


def value(text):
    """A Kotlin literal: number, boolean, quoted text, or R.string reference (kept as is)."""
    text = text.strip()
    plain = number(text.replace("_", ""))
    if plain is not None:
        return plain
    if text in ("true", "false"):
        return text == "true"
    if text.startswith('"'):
        return quoted(text)
    return text


def enum_entries(text, name):
    """Entries of `enum class Name(...) { A(args), B(args) ... }` as (entry, [args])."""
    at = text.find(f"enum class {name}(")
    if at < 0:
        at = text.find(f"enum class {name} ")
    if at < 0:
        fail(f"enum {name} not found")
    body_start = text.index("{", at)
    depth, i = 0, body_start
    while True:
        depth += {"{": 1, "}": -1}.get(text[i], 0)
        if depth == 0:
            break
        i += 1
    body = text[body_start + 1:i]
    body = body.split(";")[0] if ";" in body else body
    rows = []
    for part in split_top(body):
        match = re.fullmatch(r"(\w+)(?:\((.*)\))?", part.strip(), flags=re.S)
        if not match:
            fail(f"cannot read enum entry '{part[:40]}' of {name}")
        rows.append((match.group(1), split_top(match.group(2)) if match.group(2) else []))
    return rows


def kotlin_list(text, name):
    match = re.search(r"val %s\s*(?::[^=]*)?=\s*listOf\(" % re.escape(name), text)
    if not match:
        fail(f"list {name} not found")
    return [value(x) for x in split_top(call_at(text, match.end() - len("listOf(")))]


def when_lists(text, func):
    """`fun f(container) = when (container) { Container.Mp4 -> listOf(A, B) ... }` -> {"Mp4": ["A", "B"]}"""
    at = text.index(f"fun {func}(")
    body = text[at:text.index("\n}\n", at)]
    return {m.group(1): re.findall(r"\w+\.(\w+)", m.group(2)) for m in re.finditer(r"\w+\.(\w+) -> listOf\(([^)]*)\)", body)}


def read_fonts(root):
    """Every family in the font catalog, each with `bundled` (ships inside the app) set."""
    text = source(root, FONT_CATALOG)
    categories = {int(k): v for k, v in re.findall(r'(\d+) to "([^"]+)"', text[text.index("val categories ="):text.index("val languages =")])}
    languages = {int(k): v for k, v in re.findall(r'(\d+) to "([^"]+)"', text[text.index("val languages ="):text.index("val entries:")])}
    if not categories or not languages:
        fail("font categories or languages not found")
    block = text[text.index('families = """') + len('families = """'):]
    block = block[:block.index('"""')]
    rows = []
    for line in block.strip().splitlines():
        fields = line.split("|")
        if len(fields) != 5:
            fail(f"font line '{line}' has {len(fields)} fields")
        styles = []
        for variant in (int(v) for v in fields[3].split(",")):
            styles.append({"weight": variant % 10 * 100, "italic": variant > 9})
        rows.append({"family": fields[0], "category": categories[int(fields[1])],
                     "languages": [languages[int(n)] for n in fields[2].split(",")], "styles": styles, "bundled": fields[4] == "1"})
    return rows


def build_fonts(root, issues):
    rows = read_fonts(root)
    total = len(rows)
    fonts = [{k: v for k, v in row.items() if k != "bundled"} for row in rows if row["bundled"]]
    folders = {p.name for p in (root / FONT_ASSETS).iterdir() if p.is_dir()}
    for font in fonts:
        folder = re.sub(r"[^A-Za-z0-9]", "", font["family"])
        if folder not in folders:
            issues.append(f"font '{font['family']}' has no folder {folder} in {FONT_ASSETS}")
    for folder in sorted(folders - {re.sub(r"[^A-Za-z0-9]", "", f["family"]) for f in fonts}):
        issues.append(f"{FONT_ASSETS}/{folder} is not listed as a bundled font")
    return {"note": "Fonts that ship inside the app and work offline. The app also has an online library of more families (downloaded on demand); it is not listed here.",
            "totalFamiliesInCatalog": total, "bundled": fonts}


def build_export(root, strings, issues):
    text = source(root, EXPORT)

    def rows(name, fields):
        out = []
        for entry, args in enum_entries(text, name):
            row = {"id": entry}
            for key, arg in zip(fields, args):
                v = value(arg)
                row[key] = label_of(strings, v, issues) if isinstance(v, str) and v.startswith("R.string.") else v
            out.append(row)
        return out

    resolutions = re.findall(r'Resolution\("([^"]+)", (\d+)\)', text)
    gif_limit = int(re.search(r"GifResolutions = VideoResolutions\.filter \{ it\.shortSide <= (\d+) \}", text).group(1))
    codecs = rows("Codec", ["label", "mime", "bitsVsH264"])
    containers = rows("Container", ["label", "ext", "mime"])
    video_codecs, audio_codecs = when_lists(text, "videoCodecsFor"), when_lists(text, "audioCodecsFor")
    for kind, table, known in (("video codec", video_codecs, {r["id"] for r in codecs}), ("audio codec", audio_codecs, None)):
        if set(table) != {c["id"] for c in containers}:
            issues.append(f"{kind} table does not cover every container")
        for names in table.values():
            if known is not None and not set(names) <= known:
                issues.append(f"{kind} table lists an unknown codec")
    for container in containers:
        container["videoCodecs"] = video_codecs.get(container["id"], [])
        container["audioCodecs"] = audio_codecs.get(container["id"], [])
    sdk_floor = {}
    block = text[text.index("fun platformAndroid("):text.index("private fun androidName")]
    for codec, sdk in re.findall(r"codec == Codec\.(\w+) -> (\d+)", block):
        sdk_floor[codec] = int(sdk)
    for codec in codecs:
        if codec["id"] in sdk_floor:
            codec["minAndroidApiInMp4Mov"] = sdk_floor[codec["id"]]
    return {
        "kinds": [e for e, _ in enum_entries(text, "ExportKind")],
        "video": {"resolutionsShortSide": [{"label": a, "shortSide": int(b)} for a, b in resolutions],
                  "frameRates": kotlin_list(text, "VideoFrameRates"), "codecs": codecs, "containers": containers,
                  "clearBackgroundPossibleWith": "ProRes in any container that has it, and VP9 in WebM"},
        "gif": {"maxShortSide": gif_limit, "frameRates": kotlin_list(text, "GifFrameRates")},
        "audio": {"codecs": rows("AudioCodec", ["label", "mime"]), "bitratesKbps": kotlin_list(text, "AudioBitratesKbps"),
                  "sampleRates": kotlin_list(text, "AudioSampleRates"),
                  "audioOnlyFormats": rows("AudioFormat", ["label", "ext", "mime", "lossless"])},
        "images": {"formats": rows("ImageKind", ["label", "ext", "mime", "alpha", "lossy"]), "qualities": kotlin_list(text, "ImageQualities")},
        "smoothing": {"methods": [e for e, _ in enum_entries(text, "FrameInterpolation")], "levels": [e for e, _ in enum_entries(text, "SmoothLevel")],
                      "motionBlurShutterDegrees": {e: value(a[1]) for e, a in enum_entries(text, "MotionBlur")}},
    }


def parse_fx_params(text):
    params = []
    for match in re.finditer(r"FxParam\(", text):
        args = split_top(call_at(text, match.start()))
        row = {"id": quoted(args[0]), "label": args[1], "min": value(args[2]), "max": value(args[3]), "default": value(args[4])}
        for extra in args[5:]:
            named = re.fullmatch(r"(\w+)\s*=\s*(.+)", extra, flags=re.S)
            if named and named.group(1) == "log":
                row["log"] = value(named.group(2))
            elif named and named.group(1) == "choices":
                row["choices"] = re.findall(r"R\.string\.\w+", named.group(2))
            elif not named and extra.startswith('"'):
                row["unit"] = quoted(extra)
            else:
                fail(f"cannot read audio parameter option '{extra[:40]}'")
        params.append(row)
    return params


def build_audio(root, strings, issues):
    text = source(root, AUDIO)
    helper = {}
    for name in re.findall(r"private fun (\w+)\(cutoff: Float\) = listOf\(", text):
        at = text.index(f"private fun {name}(cutoff: Float)")
        helper[name] = text[at:text.index("\n)\n", at)]

    start = text.index("enum class FxKind(")
    end = text.index("\n}\n", start)
    body = text[start:end]
    kinds = []
    for match in re.finditer(r"^    (\w+)\(", body, flags=re.M):
        args = split_top(call_at(body, match.start() + 4))
        params_text = args[3]
        call = re.fullmatch(r"(\w+)\(([\d.f]+)\)", params_text.strip())
        if call:
            params = parse_fx_params(re.sub(r"\bcutoff\b", call.group(2), helper[call.group(1)]))
        else:
            params = parse_fx_params(params_text)
        for p in params:
            p["label"] = label_of(strings, p["label"], issues)
            if "choices" in p:
                p["choices"] = [label_of(strings, c, issues) for c in p["choices"]]
        kinds.append({"id": args[1].strip('"'), "label": label_of(strings, args[2], issues), "kind": match.group(1), "params": params})

    def fx_list(chunk):
        return [{"effect": m.group(1), "params": {quoted(k): value(v) for k, v in re.findall(r'("[^"]+") to ([-\d.f]+)', m.group(2))}}
                for m in re.finditer(r"AudioFx\.of\(FxKind\.(\w+)((?:, \"\w+\" to [-\d.f]+)*)\)", chunk)]

    by_kind = {k["kind"]: k["id"] for k in kinds}
    presets, voices = [], []
    block = text[text.index("val AudioPresets"):text.index("class VoicePreset")]
    for match in re.finditer(r"AudioPreset\((R\.string\.\w+), listOf\(", block):
        inner = call_at(block, match.start())
        chunk = inner[inner.index("listOf("):]
        presets.append({"name": label_of(strings, match.group(1), issues),
                        "effects": [{"effect": by_kind.get(e["effect"], e["effect"]), "params": e["params"]} for e in fx_list(chunk)]})
    block = text[text.index("val VoicePresets"):]
    for match in re.finditer(r"VoicePreset\((R\.string\.\w+), (AudioFx\.of\([^)]*\))\)", block):
        effect = fx_list(match.group(2))[0]
        voices.append({"name": label_of(strings, match.group(1), issues), "params": effect["params"]})
    if len(re.findall(r"\bAudioPreset\(R\.string", block + text[text.index("val AudioPresets"):text.index("class VoicePreset")])) < len(presets):
        issues.append("audio presets: count mismatch")
    declared = len(re.findall(r"^\s+AudioPreset\(R\.string", text, flags=re.M))
    declared_voice = len(re.findall(r"^\s+VoicePreset\(R\.string", text, flags=re.M))
    if declared != len(presets) or declared_voice != len(voices):
        issues.append(f"audio presets read {len(presets)}/{declared}, voice presets {len(voices)}/{declared_voice}")
    known = {k["id"] for k in kinds}
    for preset in presets:
        for e in preset["effects"]:
            if e["effect"] not in known:
                issues.append(f"audio preset '{preset['name']}' uses unknown effect '{e['effect']}'")
            else:
                params = {p["id"] for k in kinds if k["id"] == e["effect"] for p in k["params"]}
                for name in e["params"]:
                    if name not in params:
                        issues.append(f"audio preset '{preset['name']}': '{e['effect']}' has no parameter '{name}'")
    voice_params = {p["id"] for k in kinds if k["id"] == "voice" for p in k["params"]}
    for voice in voices:
        for name in voice["params"]:
            if name not in voice_params:
                issues.append(f"voice preset '{voice['name']}' has no parameter '{name}'")
    return {"effects": kinds, "presets": presets, "voicePresets": voices}


def build_presets(root, strings, issues):
    timing = source(root, TIMING)
    ramps = []
    for entry, args in enum_entries(timing, "SpeedRamp"):
        points = [[number(a), number(b)] for a, b in re.findall(r"(-?[\d.]+)f to (-?[\d.]+)f", args[1])]
        ramps.append({"id": entry, "label": label_of(strings, args[0], issues), "points": points})
    camera = source(root, CAMERA)
    moves = [{"id": quoted(args[0]), "label": label_of(strings, args[1], issues)} for _, args in enum_entries(camera, "CameraMove")]
    return {"speedRamps": {"note": "Each point is [position in the clip from 0 to 1, speed multiplier].", "presets": ramps}, "cameraMoves": moves}


def eval_colours(expr, issues, where):
    expr = expr.strip()
    literal = re.fullmatch(r'hex\("([0-9a-f ]+)"\)', expr)
    if literal:
        return ["#" + c for c in literal.group(1).split()]
    grey = re.fullmatch(r"List\((\d+)\) \{ it \* (0x[0-9a-fA-F]+) \}", expr)
    if grey:
        return ["#%06x" % (i * int(grey.group(2), 16)) for i in range(int(grey.group(1)))]
    cube = re.fullmatch(r"cube\(listOf\(([^)]*)\)\)", expr)
    if cube:
        levels = [int(x, 16) for x in re.findall(r"0x[0-9a-fA-F]+", cube.group(1))]
        return ["#%02x%02x%02x" % (r, g, b) for r in levels for g in levels for b in levels]
    issues.append(f"{where}: cannot read colours '{expr[:40]}'")
    return []


def build_palettes(root, strings, issues):
    text = source(root, PALETTES)
    block = text[text.index("val presets: List<PalettePreset>"):]
    effect_palettes = []
    for match in re.finditer(r"PalettePreset\(", block):
        args = split_top(call_at(block, match.start()))
        if len(args) != 2 or not args[0].startswith('"'):
            continue
        effect_palettes.append({"name": quoted(args[0]), "colors": eval_colours(args[1], issues, "palette " + args[0])})
    if not effect_palettes:
        fail("no palette presets found")
    picker_text = source(root, PICKER_PALETTES)
    picker = []
    block = picker_text[picker_text.index("val BuiltInPalettes"):]
    block = block[:block.index("class PaletteLibrary")]
    default_id = re.search(r'const val DEFAULT = "([\w.]+)"', picker_text)
    if not default_id:
        fail("PaletteLibrary.DEFAULT not found")
    for match in re.finditer(r'ColourPalette\((?:"([\w.]+)"|PaletteLibrary\.DEFAULT), "", hex\("([0-9a-f ]+)"\), true, true, (R\.string\.\w+)\)', block):
        picker.append({"id": match.group(1) or default_id.group(1), "name": label_of(strings, match.group(3), issues), "colors": ["#" + c for c in match.group(2).split()]})
    if default_id.group(1) not in {p["id"] for p in picker}:
        issues.append("the default color picker palette was not read")
    by_name = {p["name"]: p for p in effect_palettes}
    for name in re.findall(r'it\.name == "([^"]+)"', block):
        if name not in by_name:
            issues.append(f"picker palette '{name}' is not an effect palette")
        else:
            picker.append({"id": "builtin." + name.lower(), "name": name, "colors": by_name[name]["colors"]})
    return {"effectPalettes": {"note": "Presets for effects with a palette setting (such as Palette Map). A color list is written in the effect as hex values without #, separated by spaces.",
                               "presets": effect_palettes},
            "colorPickerPalettes": picker}


def build_tools(root):
    plans, compress = source(root, TOOL_PLANS), source(root, COMPRESS)

    def const(text, name):
        match = re.search(r"const val %s = ([\d_L]+)" % name, text)
        if not match:
            fail(f"{name} not found")
        return int(match.group(1).replace("_", "").rstrip("L"))

    return {"note": "Limits of the tools that come with the app. Times are in milliseconds, sizes in bytes.",
            "trim": {"minCutMs": const(plans, "MIN_CUT_US") // 1000},
            "makeGif": {"maxLengthMs": const(plans, "MAX_GIF_US") // 1000, "maxFrames": const(plans, "MAX_GIF_FRAMES"),
                        "sides": kotlin_list(plans, "GifSides"), "frameRates": kotlin_list(plans, "GifRates")},
            "extractAudio": {"formats": ["m4a", "mp3"], "defaultKbps": const(plans, "FALLBACK_SOUND_KBPS")},
            "compress": {"levels": [e for e, _ in enum_entries(compress, "CompressLevel")],
                         "discordLimitsBytes": {e: value(a[0]) if not isinstance(value(a[0]), str) else int(a[0].replace("_", "").rstrip("L")) for e, a in enum_entries(compress, "DiscordLimit")},
                         "customVideoSides": kotlin_list(compress, "CustomVideoSides"), "minVideoBitrate": const(compress, "MIN_VIDEO_BITRATE")}}


def build_style(root, strings, issues):
    # Blend modes
    panel = source(root, BLENDING)
    block = panel[panel.index("private val Categories"):]
    block = block[:block.index("\n)\n") + 2]
    blend = []
    for item in split_top(call_at(block, block.index("listOf("))):
        match = re.fullmatch(r"(R\.string\.\w+) to listOf\((.*)\)", item.strip(), flags=re.S)
        if not match:
            fail(f"cannot read blend category '{item[:50]}'")
        modes = [{"id": m.group(1), "label": label_of(strings, m.group(2), issues)}
                 for m in re.finditer(r'Mode\("([\w-]+)", (R\.string\.\w+)\)', match.group(2))]
        blend.append({"category": label_of(strings, match.group(1), issues), "modes": modes})
    declared = len(re.findall(r'Mode\("', block))
    if declared != sum(len(c["modes"]) for c in blend):
        issues.append("blend modes: some entries could not be read")

    # Brush presets
    drawing = source(root, DRAWING)
    head = drawing[drawing.index("data class BrushLook("):]
    head = head[:head.index(") {")]
    defaults = {}
    for name, default in re.findall(r"val (\w+): \w+\?? = ([^,]+?)(?:,|\s*$)", head.replace("\n", " ")):
        defaults[name] = number(default) if number(default) is not None else None
    ui = source(root, DRAWING_UI)
    labels = dict(re.findall(r"BrushPreset\.(\w+) -> (R\.string\.\w+)", ui))
    presets = []
    for entry, args in enum_entries(drawing, "BrushPreset"):
        row = {"id": entry, "label": label_of(strings, labels[entry], issues) if entry in labels else entry, "hardness": value(args[1])}
        if args[0].strip() == "null":
            row["look"] = None
        else:
            call = split_top(call_at(args[0], 0))
            look = dict(defaults)
            look["brush"] = quoted(call[0])
            for extra in call[1:]:
                key, val = re.fullmatch(r"(\w+)\s*=\s*(.+)", extra).groups()
                look[key] = value(val)
            row["look"] = {k: v for k, v in look.items() if v is not None}
        presets.append(row)
    if entry not in labels:
        issues.append("brush preset without a label")
    tools = [{"id": e, "xml": quoted(a[0])} for e, a in enum_entries(drawing, "DrawTool")]

    # Easing presets
    keys = source(root, KEYFRAMES)
    block = keys[keys.index("val families: List<List<EasingPreset>>"):]
    block = block[:block.index("\n    )\n") + 6]
    families = []
    for family in split_top(call_at(block, block.index("listOf("))):
        rows = []
        for item in split_top(call_at(family, 0)):
            args = split_top(call_at(item, 0))
            label = args[0].replace("BEZIER", "R.string.keyframe_easing_cubic_bezier")
            if args[1].strip() == "Easing.Linear":
                kind, params = "linear", []
            else:
                easing = split_top(call_at(args[1], 0))
                kind = quoted(easing[0])
                params = [number(x) for x in re.findall(r"-?[\d.]+f", easing[1])]
            rows.append({"label": label_of(strings, label, issues), "type": kind, "params": params})
        families.append(rows)
    return {"blendModes": {"note": "Send the `id` as the layer's blending mode.", "categories": blend},
            "brushPresets": {"note": "Brush size at pressure p (0 to 1) is minSize + (1 - minSize) * p^curve, as a share of the brush width. The other values are as named in the app; `look` is null for the plain pen.",
                             "drawTools": tools, "presets": presets},
            "easingPresets": {"note": "Presets of the keyframe easing editor, in groups. An easing is written as its type followed by its numbers, for example `cubicBezier 0.42 0 0.58 1`.",
                              "groups": families}}


def build(root, schema):
    """Returns ({file name: data}, issues)."""
    issues = []
    strings = read_strings(root)
    data = {
        "fonts.json": build_fonts(root, issues),
        "export.json": build_export(root, strings, issues),
        "audio.json": build_audio(root, strings, issues),
        "presets.json": build_presets(root, strings, issues),
        "palettes.json": build_palettes(root, strings, issues),
        "builtin-tools.json": build_tools(root),
        "style.json": build_style(root, strings, issues),
    }
    for payload in data.values():
        payload["schema"] = schema
    return data, issues
