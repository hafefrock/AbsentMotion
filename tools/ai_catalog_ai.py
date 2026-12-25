"""The AI features of the editor for the AI catalog (used by gen_ai_catalog.py): what each one does, which layer it needs,
its choices, and the models it downloads. Everything is read from the app's source files (shared/.../ai/ and the platform
constants), as text. When a file no longer looks the way this module expects, it stops with an error.
"""
import re

from ai_catalog_app import BASE, enum_entries, quoted, source, value
from ai_catalog_motion import call_at, fail, label_of, number, split_top

AI = BASE + "ai/"
TOOLS = AI + "AiTools.kt"
MODELS = AI + "AiModels.kt"
MARK = AI + "AiMark.kt"
ENHANCE = AI + "AiEnhance.kt"
CUTOUT = AI + "BestCutout.kt"
REMOVE = AI + "ObjectRemoval.kt"
SPLIT = AI + "SplitLayers.kt"
CAPTIONS = AI + "Captions.kt"
SMOOTH = AI + "AiSmooth.kt"
EXPORT = BASE + "export/ExportOptions.kt"
ANDROID_PLATFORM = "android/src/main/kotlin/app/absentmotion/platform/AndroidPlatform.kt"
DESKTOP_PLATFORM = "pc/src/standins/kotlin/app/absentmotion/platform/DesktopPlatform.kt"

HOW_IT_RUNS = ("Every AI feature runs on the device, after the person has downloaded its model once. Nothing is uploaded. "
               "A feature that needs a model the person has not downloaded asks to download it first.")


def string_refs(text):
    return re.findall(r"R\.string\.(\w+)", text)


def constants(root):
    """`const val NAME = "text"` and the release constants, over the whole ai folder."""
    out = {}
    for path in sorted((root / AI).glob("*.kt")):
        text = path.read_text(encoding="utf-8")
        out.update({m.group(1): m.group(2) for m in re.finditer(r'const val (\w+)\s*=\s*"([^"]*)"', text)})
    return out


def release_of(token, consts):
    token = token.strip()
    if token.startswith("MODEL_RELEASE"):
        found = re.search(r"ai-models-(\d+)", consts.get(token, ""))
        if not found:
            return consts.get(token, token)
    return token


def build_models(root, strings, issues):
    text = source(root, MODELS)
    consts = constants(root)
    # MODEL_RELEASE constants are written as "$HOME_PAGE/releases/download/ai-models-N/".
    releases = {m.group(1): m.group(2) for m in re.finditer(r'const val (MODEL_RELEASE\w*) = "\$HOME_PAGE/releases/download/(ai-models-\d+)/"', text)}
    rife_source = re.search(r'RIFE_SOURCE = "([^"]+)"', text)
    if not rife_source:
        fail("RIFE_SOURCE not found in AiModels.kt")

    def value_of(expr):
        expr = expr.strip()
        return consts[expr] if expr in consts else quoted(expr)

    rows = []
    for entry, args in enum_entries(text, "AiModel"):
        if len(args) != 5:
            fail(f"AiModel.{entry}: expected 5 arguments")
        folder, title, licence, gmac, files = args
        listed = []
        files = files.strip()
        if files.startswith("rife("):
            call = split_top(call_at(files, 0))
            for name, size in (("flownet.param", call[1]), ("flownet.bin", call[3])):
                listed.append({"name": name, "bytes": number(size.replace("_", ""))})
            origin = "rife-ncnn-vulkan (a public repository), model " + quoted(call[0])
        else:
            origin = None
            for at in [m.start() for m in re.finditer(r"hosted\(", files)]:
                call = split_top(call_at(files, at))
                listed.append({"name": value_of(call[0]), "bytes": number(call[1].replace("_", ""))})
                key = call[3].strip() if len(call) > 3 else "MODEL_RELEASE"
                where = releases.get(key)
                if not where:
                    fail(f"AiModel.{entry}: unknown release '{key}'")
                origin = f"AbsentMotion release {where}" if origin in (None, f"AbsentMotion release {where}") else "AbsentMotion releases"
        if not listed:
            fail(f"AiModel.{entry}: no files found")
        rows.append({"id": entry, "title": label_of(strings, title, issues), "licence": quoted(licence),
                     "files": listed, "totalBytes": sum(f["bytes"] for f in listed), "source": origin})
    if len(rows) != len(re.findall(r"^\s{4}\w+\(\"[\w.-]+\", R\.string\.", text, flags=re.M)):
        issues.append("AiModel: the number of entries read differs from the number written")
    return rows


def build_actions(root, strings, issues):
    text = source(root, TOOLS)
    head = text[text.index("enum class AiAction("):]
    head = head[:head.index("\n}\n")]
    titles = {entry: label_of(strings, args[0].strip(), issues) for entry, args in enum_entries(text, "AiAction")}
    offered_block = head[head.index("val offered"):head.index("val aliases")]
    offered = {}
    for entry in titles:
        match = re.search(r"\b%s -> (.+)" % entry, offered_block)
        if not match:
            fail(f"AiAction.{entry}: no rule in `offered`")
        rule = match.group(1).strip()
        offered[entry] = {"true": "always", "false": "never"}.get(rule, "only when the native engine library can be loaded" if "AVAILABLE" in rule else rule)
    aliases = {}
    alias_block = head[head.index("val aliases"):head.index("fun unavailable")]
    for match in re.finditer(r"(\w+) -> listOf\((.*?)\)", alias_block):
        aliases[match.group(1)] = [quoted(x) for x in split_top(match.group(2))]
    need = head[head.index("fun unavailable"):]
    need = need[:need.index("private fun videoReason")] if "private fun videoReason" in need else need
    video_reason = re.search(r"private fun videoReason.*?\n    }\n", text[text.index("fun unavailable"):], flags=re.S)
    video_strings = string_refs(video_reason.group(0)) if video_reason else []
    parts = re.split(r"\n        (?=%s -> )" % "|".join(titles), "\n" + need.split("\n", 1)[1])
    needs = {}
    for part in parts:
        match = re.match(r"\s*(\w+) -> ", part)
        if not match or match.group(1) not in titles:
            continue
        refs = string_refs(part)
        if "videoReason(layer, null)" in part:
            refs = [r for r in video_strings if r != "ai_undo_newer_first"] + refs
        elif "videoReason(" in part:
            refs = video_strings + refs
        needs[match.group(1)] = refs
    rows = []
    for entry, title in titles.items():
        refs = needs.get(entry)
        if refs is None:
            fail(f"AiAction.{entry}: no entry in `unavailable`")
        row = {"id": entry, "title": title, "offered": offered[entry]}
        row["needs"] = [label_of(strings, r, issues) for r in dict.fromkeys(refs) if r != "ai_undo_newer_first" and not r.startswith("speed_reverse")]
        if "ai_undo_newer_first" in refs:
            row["note"] = label_of(strings, "ai_undo_newer_first", issues)
        if entry in aliases:
            row["searchWords"] = aliases[entry]
        rows.append(row)
    return rows


def build_marks(root, strings, issues):
    text = source(root, MARK)
    rows = []
    for entry, args in enum_entries(text, "AiKind"):
        row = {"id": value(args[0]), "title": label_of(strings, args[1], issues), "changes": None if args[2].strip() == "null" else value(args[2])}
        if len(args) > 3:
            row["ai"] = value(args[3])
        rows.append(row)
    noise = [{"id": value(a[0]), "title": label_of(strings, a[1], issues), "hint": label_of(strings, a[2], issues),
              "rumbleHz": value(a[3]), "blend": value(a[4])} for _, a in enum_entries(text, "NoiseSource")]
    return rows, noise


def build_enhance(root, strings, issues):
    text = source(root, ENHANCE)
    modes = []
    for entry, args in enum_entries(text, "EnhanceMode"):
        modes.append({"id": value(args[0]), "title": label_of(strings, args[1], issues), "hint": label_of(strings, args[2], issues),
                      "help": label_of(strings, args[3], issues), "scale": value(args[4]), "maxShortSide": value(args[5])})
    options = re.search(r"data class EnhanceOptions\((.*?)\) \{", text, flags=re.S)
    if not options:
        fail("EnhanceOptions not found")
    defaults = dict(re.findall(r"val (\w+): [\w.]+ = ([\w.]+)", options.group(1)))
    models = []
    block = re.search(r"val model: AiModel get\(\) = when \{(.*?)\n    \}", text, flags=re.S)
    if not block:
        fail("EnhanceOptions.model not found")
    for condition, model in re.findall(r"^\s*(.+?) -> AiModel\.(\w+)", block.group(1), flags=re.M):
        models.append({"when": condition.strip() if condition.strip() != "else" else "otherwise", "model": model})
    grain = re.search(r"val blend: AiModel\? get\(\) = if \((.+?)\) AiModel\.(\w+) else null", text)
    if not grain:
        fail("EnhanceOptions.blend not found")
    desktop = re.search(r"fun forPlatform\(image: Boolean, desktop: Boolean\): EnhanceOptions = copy\(max = (.+?)\)", text)
    uses = re.search(r"val usesAi: Boolean get\(\) = (.+)", text)
    if not (desktop and uses):
        fail("EnhanceOptions: forPlatform or usesAi not found")
    labels = {"cartoon": "ai_enhance_cartoon", "grain": "ai_enhance_grain", "quick": "ai_enhance_quick", "max": "ai_enhance_max"}
    rows = []
    for key, string in labels.items():
        if key not in defaults:
            fail(f"EnhanceOptions has no '{key}' option any more")
        row = {"id": key, "label": label_of(strings, string, issues), "default": defaults[key] == "true"}
        if key == "quick":
            row["note"] = label_of(strings, "ai_enhance_quick_note", issues)
        rows.append(row)
    return {"modes": modes, "options": rows,
            "modelChoice": {"note": "Which model an enhance run uses, in order; the first condition that is true wins.", "rules": models,
                            "grainBlend": {"when": grain.group(1), "model": grain.group(2)}},
            "rules": {"maxOnly": desktop.group(1), "withoutAi": "mode is Sharpen and quick" if "Sharpen" in uses.group(1) and "quick" in uses.group(1) else uses.group(1)}}


def build_qualities(root, strings, issues):
    cut = source(root, CUTOUT)
    remove = source(root, REMOVE)
    cutout = [{"id": e, "title": label_of(strings, a[0], issues), "hint": label_of(strings, a[1], issues).replace("%1$s", "<size>")} for e, a in enum_entries(cut, "CutoutQuality")]
    sides = {k: int(v.replace("_", "")) for k, v in re.findall(r"const val CUTOUT_(\w+)_SIDE = ([\d_]+)", cut)}
    if set(sides) != {"LARGE", "SMALL"}:
        fail("CUTOUT_LARGE_SIDE and CUTOUT_SMALL_SIDE not found")
    sides = {"bestModel": sides["LARGE"], "standardModel": sides["SMALL"]}
    rem_model = re.search(r"val model: AiModel get\(\) = if \(this == (\w+)\) AiModel\.(\w+) else AiModel\.(\w+)", remove)
    if not rem_model:
        fail("RemoveQuality.model not found")
    mapping = {rem_model.group(1): rem_model.group(2)}
    removal = []
    for entry, args in enum_entries(remove, "RemoveQuality"):
        removal.append({"id": entry, "title": label_of(strings, args[0], issues), "hint": label_of(strings, args[1], issues).replace("%1$s", "<size>"),
                        "model": mapping.get(entry, rem_model.group(3))})
    return cutout, removal, sides


def build_smooth(root, strings, issues):
    export = source(root, EXPORT)
    smooth = source(root, SMOOTH)
    labels = {e: label_of(strings, a[0], issues) for e, a in enum_entries(export, "SmoothLevel")}
    models = dict(re.findall(r"SmoothLevel\.(\w+) -> AiModel\.(\w+)", smooth))
    if set(models) != set(labels):
        fail("SmoothLevel and the AiModel it maps to do not match")
    return [{"id": level, "label": labels[level], "model": models[level]} for level in labels]


def build_captions(root, strings, issues):
    text = source(root, CAPTIONS)
    style = re.search(r"data class CaptionStyle\((.*?)\n\) \{", text, flags=re.S)
    if not style:
        fail("CaptionStyle not found")
    fields = {}
    for name, kind, default in re.findall(r"val (\w+): ([\w.]+) = ([^,]+?)\s*(?:,|$)", re.sub(r"\s+", " ", style.group(1)).replace(", val", ",\nval"), flags=re.M):
        fields[name] = {"type": kind, "default": value(default) if re.fullmatch(r'-?[\d_.]+f?|true|false|"[^"]*"', default.strip()) else default.strip()}
    block = text[text.index("CAPTION_LANGUAGES"):]
    block = block[:block.index("\n)\n")]
    languages = [{"id": a, "name": b} for a, b in re.findall(r'"(\w+)" to "([^"]+)"', block)]
    if len(languages) != block.count(" to "):
        fail("CAPTION_LANGUAGES: some entries could not be read")
    positions = re.search(r"enum class CaptionPosition \{([^}]*)\}", text).group(1)
    models = {}
    for key in ("PRECISE_NAME", "PRECISE_BYTES", "PRECISE_RAM"):
        found = re.search(r"%s = ([^\n]+)" % key, text)
        if not found:
            fail(f"CaptionModel.{key} not found")
        models[key] = found.group(1).strip()
    release = re.search(r'RELEASE = "([^"]+)"', text)
    android = (root / ANDROID_PLATFORM).read_text(encoding="utf-8")
    desktop = (root / DESKTOP_PLATFORM).read_text(encoding="utf-8")
    base = []
    for source_text in (android, desktop):
        name = re.search(r'CAPTION_MODEL_NAME = "([^"]+)"', source_text)
        size = re.search(r"CAPTION_MODEL_BYTES = ([\d_]+)L", source_text)
        if not (name and size):
            fail("CAPTION_MODEL_NAME or CAPTION_MODEL_BYTES not found in the platform files")
        base.append((name.group(1), int(size.group(1).replace("_", ""))))
    if base[0] != base[1]:
        issues.append("captions: Android and desktop use different default caption models")
    ram = re.fullmatch(r"(\d+)L shl (\d+)", models["PRECISE_RAM"])
    return {
        "note": "Captions are made from speech by an on-device model (Whisper). The person picks the language or Auto.",
        "style": fields,
        "positions": [p.strip() for p in positions.split(",") if p.strip()],
        "languages": languages,
        "models": [
            {"id": "standard", "name": base[0][0], "bytes": base[0][1], "source": "huggingface.co/ggerganov/whisper.cpp"},
            {"id": "highPrecision", "name": models["PRECISE_NAME"].strip('"'), "bytes": int(models["PRECISE_BYTES"].replace("_", "").rstrip("L")),
             "minRamGiB": int(ram.group(1)) << int(ram.group(2)) >> 30 if ram else None, "source": "huggingface.co/ggerganov/whisper.cpp"},
        ],
    }


def models_in(root, path, known, issues):
    found = sorted(set(re.findall(r"AiModel\.([A-Z]\w*)", source(root, path))), key=lambda m: list(known).index(m) if m in known else 99)
    for model in found:
        if model not in known:
            issues.append(f"{path} uses model '{model}' that is not in AiModel")
    return found


def build(root, strings, issues):
    models = build_models(root, strings, issues)
    marks, noise = build_marks(root, strings, issues)
    cutout, removal, sides = build_qualities(root, strings, issues)
    known = [m["id"] for m in models]
    enhance = build_enhance(root, strings, issues)
    uses = [r["model"] for r in enhance["modelChoice"]["rules"]] + [enhance["modelChoice"]["grainBlend"]["model"]]
    smooth = build_smooth(root, strings, issues)
    uses += [s["model"] for s in smooth] + [r["model"] for r in removal]
    for model in uses:
        if model not in known:
            issues.append(f"an AI feature uses model '{model}' that is not in AiModel")
    split = source(root, SPLIT)
    split_models = sorted(set(re.findall(r"AiModel\.([A-Z]\w*)", split)))
    for model in split_models:
        if model not in known:
            issues.append(f"Split layers uses model '{model}' that is not in AiModel")
    return {
        "note": HOW_IT_RUNS + " In the texts below, <size> is the size of the model download (see `models`).",
        "actions": build_actions(root, strings, issues),
        "layerChanges": {"note": "What an AI action leaves on a layer, as a mark of this `type` (AiMark).", "marks": marks},
        "removeBackground": {"qualities": cutout, "longestSidePixels": sides, "models": models_in(root, CUTOUT, known, issues)},
        "removeNoise": {"sources": noise, "models": models_in(root, AI + "NoiseReduction.kt", known, issues)},
        "enhance": enhance,
        "removeObject": {"qualities": removal},
        "splitLayers": {"about": label_of(strings, "split_layers_about", issues), "models": split_models},
        "smoothSlowmo": {"about": label_of(strings, "smooth_slowmo_about", issues), "levels": smooth,
                         "note": "The same three levels are used for AI frame interpolation when exporting."},
        "captions": build_captions(root, strings, issues),
        "models": models,
    }
