"""Layer and project options for the AI catalog (used by gen_ai_catalog.py): the kinds of layer, the settings every layer
and the project carry, the transform, the look of borders, shadows, strokes and gradients, text, and media fill.

Everything is read from the app's source files, as text. The file format is XML: an attribute below is an XML attribute
on the layer's element unless it is written as a child name. When a source no longer looks the way this module expects,
it stops with an error.
"""
import re

from ai_catalog_app import BASE, enum_entries, quoted, source
from ai_catalog_motion import fail, label_of, number, split_top

SCENE = BASE + "model/Scene.kt"
STYLING = BASE + "model/Styling.kt"
TEXT = BASE + "model/Text.kt"
MEDIA = BASE + "model/Media.kt"
BORDER_PANEL = BASE + "ui/editor/panels/BorderShadowPanel.kt"
GRADIENT_PANEL = BASE + "ui/editor/panels/GradientPanel.kt"
TEXT_EDITOR = BASE + "ui/editor/TextEditor.kt"
UI = BASE + "ui/"

GETTER = re.compile(r"^\s*(?:@get:\w+\s+)?val (?:Layer\.)?(\w+): ([\w<>?.]+) get\(\) = (.+)$", flags=re.M)


def region(text, start, end=None):
    at = text.index(start)
    stop = text.index(end, at) if end else len(text)
    return text[at:stop]


def default_of(expression):
    found = re.findall(r'\?: (-?[\d_.]+f?|"[^"]*"|true|false)(?=\)|\s|,|$)', expression)
    if not found:
        return None
    last = found[-1]
    if last.startswith('"'):
        return last[1:-1]
    if last in ("true", "false"):
        return last == "true"
    return number(last.replace("_", ""))


def rows_of(text):
    """Getters that read an attribute of the element: [{property, type, attribute, default, reads}]."""
    rows = []
    for name, kind, expression in GETTER.findall(text):
        attrs = re.findall(r'node\["([\w-]+)"\]', expression)
        if not attrs:
            continue
        row = {"property": name, "type": kind, "attribute": attrs[0]}
        if len(set(attrs)) > 1:
            row["attributes"] = list(dict.fromkeys(attrs))
        default = default_of(expression)
        if default is not None:
            row["default"] = default
        row["reads"] = expression.strip()
        rows.append(row)
    return rows


def transforms(layer_text):
    rows = []
    for name, kind, expression in GETTER.findall(layer_text):
        match = re.search(r'transform\("(\w+)"(?:, ([^)]*))?\)', expression)
        if not match:
            continue
        defaults = [number(x) for x in match.group(2).split(",")] if match.group(2) else []
        row = {"property": name, "child": match.group(1), "defaults": defaults}
        if expression.strip().startswith("-"):
            row["stored"] = "the value in the file is the negative of the property"
        if "toDegrees" in expression:
            row["stored"] = "radians in the file; the property is in degrees"
        rows.append(row)
    return rows


def literal_list(text, name):
    match = re.search(r"val %s(?::[^=]*)? = listOf\(([^)]*)\)" % re.escape(name), text)
    if not match:
        fail(f"list {name} not found")
    return [quoted(x) for x in split_top(match.group(1))]


def used_fill_types(root):
    found = {}
    for path in sorted((root / UI).rglob("*.kt")):
        for kind in re.findall(r'withFill\("(\w+)"', path.read_text(encoding="utf-8")):
            found[kind] = found.get(kind, 0) + 1
    return list(found)


def styling(root, strings, issues):
    text = source(root, STYLING)
    border_panel = source(root, BORDER_PANEL)
    border_size = re.search(r'number\("border\[\$i\]/size", if \(direction == "centered"\) ([\d.]+)f else ([\d.]+)f\)', text)
    new = dict(re.findall(r"const val (\w+) = ([\d.]+)f", text))
    shadow = {k: number(v.replace("f", "")) for k, v in re.findall(r'number\("shadow/(\w+)", ([\d.]+f)\)', text)}
    offset = re.search(r"offset\?\.getOrNull\(0\) \?: ([\d.]+)f, offset\?\.getOrNull\(1\) \?: ([\d.]+)f", text)
    stroke = re.search(r"s\?\.get\(\"cap\"\) \?: \"(\w+)\", s\?\.get\(\"join\"\) \?: \"(\w+)\", s\?\.get\(\"start\"\) \?: \"(\w+)\", s\?\.get\(\"end\"\) \?: \"(\w+)\", s\?\.get\(\"end-size\"\)\?\.finiteFloat\(\) \?: ([\d.]+)f", text)
    stroke_size = re.search(r'number\("path-stroke/size", ([\d.]+)f\)', text)
    gradient = re.search(r'GradientStyle\(g\?\.get\("type"\) \?: "(\w+)"', text)
    points = re.findall(r'point\("(\w+)", ([\d.]+)f, ([\d.]+)f\)', text)
    if not (border_size and offset and stroke and stroke_size and gradient and shadow and len(points) == 2):
        fail("Styling.kt no longer looks the way ai_catalog_layers.py expects")
    ends = re.findall(r'"([\w-]+)" -> R\.string\.(stroke_end_\w+)', border_panel)
    if not ends:
        fail("stroke end styles not found")
    end_rows = [{"id": "none", "label": label_of(strings, "none", issues)}] + [{"id": i, "label": label_of(strings, s, issues)} for i, s in ends]
    cap_strings = re.search(r"private val CapNames = listOf\((.*?)\)", border_panel).group(1)
    join_strings = re.search(r"private val JoinNames = listOf\((.*?)\)", border_panel).group(1)
    caps = literal_list(border_panel, "caps")
    joins = literal_list(border_panel, "joins")
    grad_panel = source(root, GRADIENT_PANEL)
    types = literal_list(grad_panel, "Types")
    type_names = re.findall(r"R\.string\.(\w+)", re.search(r"private val TypeNames = listOf\((.*?)\)", grad_panel).group(1))
    return {
        "note": "Borders, shadow and stroke are child elements of the layer; sizes and colors are value children that can be keyframed.",
        "borders": {"element": "border (the app lists every border child, in order)", "attributes": {"direction": {"values": literal_list(border_panel, "Directions"), "default": "inside",
                                                                                              "new": "outside"},
                                                                                       "enabled": {"default": True, "written as": "enabled=\"false\" when off"}},
                    "children": {"color": {"default": "white"}, "size": {"defaultCentered": number(border_size.group(1)), "defaultOther": number(border_size.group(2)),
                                                                         "newBorder": number(new["BorderSize"])}}},
        "shadow": {"element": "shadow (the app reads the first one)", "attributes": {"enabled": {"default": True}},
                   "children": {"color": {"default": "black"}, "opacity": {"default": shadow["opacity"]}, "size": {"default": shadow["size"], "newShadow": number(new["ShadowSize"])},
                                "offset": {"default": [number(offset.group(1)), number(offset.group(2))], "newShadow": [number(new["ShadowOffset"])] * 2}}},
        "stroke": {"element": "path-stroke (the app reads the first one)",
                   "attributes": {"enabled": {"default": True}, "cap": {"values": caps, "default": stroke.group(1)}, "join": {"values": joins, "default": stroke.group(2)},
                                  "start": {"values": [r["id"] for r in end_rows], "default": stroke.group(3)}, "end": {"values": [r["id"] for r in end_rows], "default": stroke.group(4)},
                                  "end-size": {"default": number(stroke.group(5))}},
                   "children": {"color": {"default": "black"}, "size": {"default": number(stroke_size.group(1)), "newStroke": number(new["StrokeWidth"])}},
                   "endStyles": end_rows},
        "gradient": {"element": "gradient (used when fillType is gradient)",
                     "attributes": {"type": {"values": types, "default": gradient.group(1), "labels": [label_of(strings, s, issues) for s in type_names]},
                                    "startColor": {"default": "black"}, "endColor": {"default": "white"},
                                    **{k: {"default": [number(x), number(y)], "format": "x,y"} for k, x, y in points}}},
        "colors": "Colors are written as #aarrggbb (alpha first).",
    }


def build(root, strings, issues):
    scene_text = source(root, SCENE)
    scene_class = region(scene_text, "value class Scene(", "    fun layer(id")
    layer_class = region(scene_text, "data class Layer(", "    companion object {\n        private val nextId")
    text_text = source(root, TEXT)
    media_text = source(root, MEDIA)

    tags = re.search(r"val LAYER_TAGS = setOf\(([^)]*)\)", scene_text)
    if not tags:
        fail("LAYER_TAGS not found")
    kinds = [quoted(x) for x in split_top(tags.group(1))]

    layer_rows = rows_of(layer_class)
    if len(layer_rows) < 10:
        fail("too few layer attributes were read from Scene.kt")
    text_rows = rows_of(text_text)
    scene_rows = rows_of(scene_class)
    mixed = [r for r in layer_rows if r["property"] == "fillType"]
    fills = used_fill_types(root)
    if "color" not in fills or "gradient" not in fills or "media" not in fills:
        issues.append("fill types: could not find color, gradient and media in the editor")
    modes = [{"id": a[0].strip().strip('"'), "name": e} for e, a in enum_entries(media_text, "MediaFillMode")]
    label_ids = [{"name": e, "id": quoted(a[0])} for e, a in enum_entries(scene_text, "LabelColour")]
    alignments = literal_list(source(root, TEXT_EDITOR), "alignments")

    media_rows = []
    fill = re.search(r"val mediaFill: MediaFill\? get\(\) \{(.*?)\n    \}", layer_class, flags=re.S)
    if not fill:
        fail("Layer.mediaFill not found")
    for attr in dict.fromkeys(re.findall(r'node\["(\w+)"\]', fill.group(1))):
        row = {"attribute": attr}
        found = re.search(r'node\["%s"\][^\n]*?\?: (-?[\d_.]+f?|"[^"]*")' % attr, fill.group(1))
        if found:
            row["default"] = default_of("?: " + found.group(1))
        media_rows.append(row)
    if {r["attribute"] for r in media_rows} < {"fillImage", "fillVideo", "mediaFillMode", "inTime", "outTime", "speed"}:
        fail("media fill attributes: some were not found")
    return {
        "note": ("Layers are XML elements of a project's scene. `kinds` are the element names. The sections below say which attributes and children exist, "
                 "with the default the app uses when one is missing. Times are in milliseconds. Colors are #aarrggbb."),
        "kinds": kinds,
        "project": {"note": "Attributes of the scene element (the project).", "attributes": scene_rows},
        "layer": {"note": "Attributes every layer element can carry. `reads` is how the app reads it.", "attributes": layer_rows,
                  "transform": {"note": "Children of the layer's transform element; each holds a value or keyframes.", "children": transforms(layer_class)},
                  "fillTypes": fills, "fillTypeDefault": mixed[0].get("default") if mixed else None,
                  "labelColours": label_ids, "lockValues": sorted(set(re.findall(r'node\["lock"\] == "(\w+)"', layer_class)))},
        "media": {"note": "A layer that shows an image or video has fillType media; the file is named by fillImage or fillVideo.",
                  "fillModes": modes, "attributes": media_rows},
        "text": {"note": "Attributes of text layers; the words are the text of the content child.", "attributes": text_rows, "alignments": alignments,
                 "fontNames": "See ai/fonts.json"},
        "look": styling(root, strings, issues),
    }
