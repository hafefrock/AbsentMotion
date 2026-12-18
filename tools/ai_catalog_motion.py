"""Animations, loops, transitions and shapes for the AI catalog (used by gen_ai_catalog.py).

Animations, loops and transitions are defined in code (shared/kotlin/app/absentmotion/model/Motions.kt), shapes in
shared/assets/shapes.xml. This module reads those files as text and writes plain data. It stops with an error when the
code no longer looks the way it expects, so the catalog never silently loses entries.
"""
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

MOTIONS = "shared/kotlin/app/absentmotion/model/Motions.kt"
STRINGS = "shared/res/values/strings.xml"
SHAPES = "shared/assets/shapes.xml"
ALIAS_EFFECTS = {"BlurFx": "blur", "ZoomBlurFx": "radialblur", "MotionBlurFx": "motionblur", "SlideBlurFx": "directionalblur"}


def fail(message):
    sys.exit("error: " + message)


def number(text):
    text = text.strip()
    match = re.fullmatch(r"(-?\d+(?:\.\d+)?)f?", text)
    if not match:
        return None
    value = float(match.group(1))
    return int(value) if value == int(value) else value


def close_of(text, open_at):
    """Index of the bracket that closes the one at open_at (strings are skipped)."""
    depth, i, quoted = 0, open_at, False
    while i < len(text):
        c = text[i]
        if quoted:
            if c == "\\":
                i += 1
            elif c == '"':
                quoted = False
        elif c == '"':
            quoted = True
        elif c in "([{":
            depth += 1
        elif c in ")]}":
            depth -= 1
            if depth == 0:
                return i
        i += 1
    fail("unbalanced brackets in " + MOTIONS)


def split_top(text):
    parts, depth, quoted, start, i = [], 0, False, 0, 0
    while i < len(text):
        c = text[i]
        if quoted:
            if c == "\\":
                i += 1
            elif c == '"':
                quoted = False
        elif c == '"':
            quoted = True
        elif c in "([{":
            depth += 1
        elif c in ")]}":
            depth -= 1
        elif c == "," and depth == 0:
            parts.append(text[start:i].strip())
            start = i + 1
        i += 1
    tail = text[start:].strip()
    if tail:
        parts.append(tail)
    return parts


def call_at(text, name_start):
    """Text inside the parentheses of the call whose name starts at name_start."""
    open_at = text.index("(", name_start)
    return text[open_at + 1:close_of(text, open_at)]


def strip_comments(source):
    return re.sub(r"^\s*//.*$", "", source, flags=re.M)


def read_strings(root):
    xml = (root / STRINGS).read_text(encoding="utf-8")
    out = {}
    for name, value in re.findall(r'<string name="(\w+)"[^>]*>(.*?)</string>', xml, flags=re.S):
        value = value.replace("\\'", "'").replace('\\"', '"').replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">")
        out[name] = value.strip()
    return out


def label_of(strings, ref, issues):
    key = ref.strip().removeprefix("R.string.")
    if key not in strings:
        issues.append(f"strings.xml has no '{key}'")
        return key
    return strings[key]


def read_easings(source):
    easings = {"Easing.Linear": {"type": "linear"}}
    for name, kind, values in re.findall(r'val (\w+) = Easing\("(\w+)", listOf\(([^)]*)\)\)', source):
        easings[name] = {"type": kind, "values": [number(v) for v in values.split(",")]}
    return easings


def fx_value(expr):
    expr = expr.strip()
    inner = re.fullmatch(r"number\((.*)\)", expr, flags=re.S)
    if inner:
        expr = inner.group(1).strip()
    value = number(expr)
    return value if value is not None else expr.replace("f ", " ").replace("f*", "*").rstrip("f") if re.search(r"[a-z]", expr) else expr


def map_entries(text):
    text = text.strip()
    if text in ("emptyMap()", ""):
        return []
    if not text.startswith("mapOf("):
        return None
    return split_top(call_at(text, 0))


def parse_fx(text, aliases, flip_turn=None):
    """Fx("absent.x", keyed, fixed) -> {"effect", "animated": [...], "fixed": {...}}."""
    text = text.strip()
    if text in aliases:
        return aliases[text]
    flip = re.fullmatch(r"FlipFx\((.*)\)", text, flags=re.S)
    if flip:
        return parse_fx('Fx("absent.flip", %s, mapOf("shading" to number(0f), "shine" to number(0f)))' % flip.group(1), aliases)
    if text.startswith("overlay("):
        return {"effect": "solid", "animated": [{"param": "amount", "rest": 0, "away": 1}], "fixed": {"blend": 0, "color": "per transition"}}
    if not text.startswith("Fx("):
        fail(f"cannot read effect '{text[:60]}' in {MOTIONS}")
    args = split_top(call_at(text, 0))
    effect = re.fullmatch(r'"absent\.(\w+)"', args[0])
    if not effect:
        fail(f"cannot read effect id in '{text[:60]}'")
    animated, fixed = [], {}
    keyed = map_entries(args[1]) if len(args) > 1 else []
    for entry in keyed or []:
        match = re.fullmatch(r'"(\w+)" to \((.+?) to (.+?)\)', entry, flags=re.S)
        if not match:
            fail(f"cannot read animated parameter '{entry[:60]}'")
        animated.append({"param": match.group(1), "rest": fx_value(match.group(2)), "away": fx_value(match.group(3))})
    for entry in (map_entries(args[2]) if len(args) > 2 else []) or []:
        match = re.fullmatch(r'"(\w+)" to (.+)', entry, flags=re.S)
        if not match:
            fail(f"cannot read fixed parameter '{entry[:60]}'")
        fixed[match.group(1)] = fx_value(match.group(2))
    row = {"effect": effect.group(1)}
    if animated:
        row["animated"] = animated
    if fixed:
        row["fixed"] = fixed
    return row


def read_aliases(source):
    aliases = {}
    for match in re.finditer(r"^private val (\w+Fx) = (Fx\()", source, flags=re.M):
        aliases[match.group(1)] = parse_fx("Fx(" + call_at(source, match.start(2)) + ")", {})
    return aliases


def parse_look(token):
    token = token.strip()
    if token == "Fade":
        return {"property": "opacity", "away": 0}
    if token == "Drop":
        return {"property": "location", "in": {"x": 0, "y": -0.6}, "out": {"x": 0, "y": -0.6}}
    if token == "Stretch":
        return {"property": "scale", "in": [2.4, 0.55], "out": [2.4, 0.55]}
    slide = re.fullmatch(r"slide\(Dir\.(\w+)\)", token)
    if slide:
        x, y = {"Left": (-1, 0), "Right": (1, 0), "Up": (0, -1), "Down": (0, 1)}[slide.group(1)]
        return {"property": "location", "in": {"x": -x, "y": -y}, "out": {"x": x, "y": y}}
    scaled = re.fullmatch(r"scaled\((.+?),\s*(.+?)\)", token)
    if scaled:
        return {"property": "scale", "in": number(scaled.group(1)), "out": number(scaled.group(2))}
    turn = re.fullmatch(r"turn\((.+?)\)", token)
    if turn:
        degrees = number(turn.group(1))
        return {"property": "rotation", "in": -degrees, "out": degrees}
    fail(f"cannot read look '{token}' in {MOTIONS}")


def list_items(text):
    text = text.strip()
    if text == "emptyList()":
        return []
    if not text.startswith("listOf("):
        fail(f"expected a list, got '{text[:50]}'")
    return split_top(call_at(text, 0))


def read_animations(source, aliases, easings, strings, issues):
    start = source.index("val InOut: List<Motion> = listOf(")
    end = source.index("val Loops:")
    region = source[start:end]
    rows, pos = [], 0
    while True:
        at = region.find("Motion(", pos)
        if at < 0:
            break
        if at and (region[at - 1].isalnum() or region[at - 1] == "."):
            pos = at + 7
            continue
        args = split_top(call_at(region, at))
        pos = at + 7 + len(call_at(region, at))
        ident = re.fullmatch(r'"([\w-]+)"', args[0])
        if not ident:
            fail(f"cannot read animation id '{args[0][:40]}'")
        ease = easings.get(args[2])
        if ease is None:
            fail(f"unknown easing '{args[2]}' in animation {ident.group(1)}")
        lists, category = [], "Basic"
        for arg in args[3:]:
            named = re.fullmatch(r"category\s*=\s*MotionCategory\.(\w+)", arg)
            positional = re.fullmatch(r"MotionCategory\.(\w+)", arg)
            if named or positional:
                category = (named or positional).group(1)
            else:
                lists.append(arg)
        looks = [parse_look(t) for t in list_items(lists[0])] if lists else []
        effects = [parse_fx(t, aliases) for t in list_items(lists[1])] if len(lists) > 1 else []
        row = {"id": ident.group(1), "label": label_of(strings, args[1], issues), "category": category, "easing": ease}
        if looks:
            row["looks"] = looks
        if effects:
            row["effects"] = effects
        rows.append(row)
    if len(rows) < 20:
        fail(f"only {len(rows)} animations found in {MOTIONS}; the file has changed shape")
    return rows


def read_loops(source, strings, issues):
    pairs = re.findall(r'"([\w-]+)" to (R\.string\.\w+)', source[source.index("val Loops:"):source.index("fun find(")])
    body = source[source.index("fun loop("):]
    rows = []
    for ident, label in pairs:
        match = re.search(r'"%s" -> (Fx\()' % re.escape(ident), body)
        if not match:
            fail(f"loop '{ident}' has no definition in {MOTIONS}")
        fx = parse_fx("Fx(" + call_at(body, match.start(1)) + ")", {})
        rows.append({"id": ident, "label": label_of(strings, label, issues), "effect": fx["effect"], "fixed": fx.get("fixed", {})})
    if not rows:
        fail("no loops found")
    return rows


def read_transitions(source, strings, issues):
    header = source[source.index("enum class TransitionKind("):]
    header = header[:header.index("val category:")]
    entries = re.findall(r'(\w+)\("([\w-]+)",\s*(R\.string\.\w+),\s*(true|false)(?:,\s*Dir\.(\w+))?\)', header)
    categories = {}
    cat_body = source[source.index("val category: TransitionCategory"):source.index("fun sides(")]
    for names, cat in re.findall(r"([A-Z]\w*(?:,\s*[A-Z]\w*)*)\s*->\s*TransitionCategory\.(\w+)", cat_body):
        for name in re.split(r",\s*", names):
            categories[name] = cat
    sides = source[source.index("fun sides("):source.index("private fun topOnly")]
    branches = {}
    parts = re.split(r"^\s{12}([A-Z]\w*(?:,\s*[A-Z]\w*)*)\s*->", sides, flags=re.M)
    for names, chunk in zip(parts[1::2], parts[2::2]):
        for name in re.split(r",\s*", names):
            branches[name] = chunk
    rows = []
    for name, ident, label, overlap, direction in entries:
        if name not in categories or name not in branches:
            fail(f"transition {name} is missing from the category or sides table")
        chunk = branches[name]
        effects = []
        for found in re.findall(r'"absent\.(\w+)"|\b(ZoomBlurFx|BlurFx|MotionBlurFx|SlideBlurFx)\b|\b(overlay)\(', chunk):
            effect = found[0] or ALIAS_EFFECTS.get(found[1]) or "solid"
            if effect not in effects:
                effects.append(effect)
        looks = [kind for kind, pattern in (("slide", r"slide\(dir\)"), ("scale", r"scaled\("), ("rotate", r"turn\("), ("fade", r"fade[AB]")) if re.search(pattern, chunk)]
        row = {"id": ident, "label": label_of(strings, label, issues), "category": categories[name],
               "mode": "overlap" if overlap == "true" else "cut"}
        if direction:
            row["direction"] = direction.lower()
        if looks:
            row["looks"] = looks
        if effects:
            row["effects"] = effects
        rows.append(row)
    if len(rows) < 20:
        fail(f"only {len(rows)} transitions found in {MOTIONS}")
    return rows


def category_labels(source, enum, strings, issues):
    body = source[source.index(f"enum class {enum}("):]
    body = body[:body.index("}")]
    return [{"id": name, "label": label_of(strings, ref, issues)} for name, ref in re.findall(r"(\w+)\((R\.string\.\w+)\)", body)]


def read_shapes(root):
    shapes = []
    for element in ET.parse(root / SHAPES).getroot().findall("shape"):
        row = {"name": element.get("name"), "kind": element.get("s"), "fillType": element.get("fillType"), "properties": []}
        for prop in element.findall("property"):
            row["properties"].append({"name": prop.get("name"), "type": prop.get("type"), "default": prop.get("value")})
        stroke = element.find("path-stroke")
        if stroke is not None:
            row["stroke"] = {"direction": stroke.get("direction")}
            if stroke.get("end-size"):
                row["stroke"]["endSize"] = stroke.get("end-size")
            size = stroke.find("size")
            if size is not None:
                row["stroke"]["size"] = size.get("value")
        shapes.append(row)
    if not shapes:
        fail("no shapes found")
    return shapes


def build(root, effect_ids, schema):
    """Returns ({file name: data}, issues)."""
    issues = []
    source = strip_comments((root / MOTIONS).read_text(encoding="utf-8"))
    strings = read_strings(root)
    easings = read_easings(source)
    aliases = read_aliases(source)
    animations = read_animations(source, aliases, easings, strings, issues)
    loops = read_loops(source, strings, issues)
    transitions = read_transitions(source, strings, issues)
    shapes = read_shapes(root)

    def limit(name):
        match = re.search(r"const val %s = (\d+)" % name, source)
        if not match:
            fail(f"{name} not found in {MOTIONS}")
        return int(match.group(1))

    for kind, rows in (("animation", animations), ("loop", loops), ("transition", transitions)):
        ids = [r["id"] for r in rows]
        for dup in sorted({i for i in ids if ids.count(i) > 1}):
            issues.append(f"{kind} id '{dup}' is used twice")
        for row in rows:
            used = [fx["effect"] for fx in row.get("effects", [])] if kind == "animation" else [row["effect"]] if kind == "loop" else row.get("effects", [])
            for effect in used:
                if effect not in effect_ids:
                    issues.append(f"{kind} '{row['id']}' uses unknown effect '{effect}'")
    return {
        "animations.json": {"schema": schema,
                            "limits": {"animationMs": [limit("MOTION_MIN_MS"), limit("MOTION_MAX_MS")], "loopMs": [limit("LOOP_MIN_MS"), limit("LOOP_MAX_MS")]},
                            "categories": category_labels(source, "MotionCategory", strings, issues),
                            "inOut": animations, "loops": loops},
        "transitions.json": {"schema": schema, "durationMs": [limit("MOTION_MIN_MS"), limit("MOTION_MAX_MS")],
                             "categories": category_labels(source, "TransitionCategory", strings, issues), "transitions": transitions},
        "shapes.json": {"schema": schema, "shapes": shapes},
    }, issues
