"""The project file format, the settings of camera, light and 3D model layers, and the Video Downloader, for the AI
catalog (used by gen_ai_catalog.py). Read from the app's source files, as text. When a source no longer looks the way this
module expects, it stops with an error.
"""
import re
import xml.etree.ElementTree as ElementTree

from ai_catalog_app import BASE, quoted, source
from ai_catalog_motion import fail, label_of, number, split_top

SCENE = BASE + "model/Scene.kt"
KEYFRAMES = BASE + "model/Keyframes.kt"
MEDIA = BASE + "model/Media.kt"
VALUE_LINKS = BASE + "model/ValueLinks.kt"
STRUCTURE = BASE + "editor/StructureActions.kt"
EXPORTER = BASE + "export/Exporter.kt"
EFFECTS = BASE + "effects/EffectDefinition.kt"
CAMERA = BASE + "ui/editor/panels/CameraPanel.kt"
LIGHT = BASE + "ui/editor/panels/LightPanel.kt"
MODEL = BASE + "ui/editor/panels/ModelPanel.kt"
LINKS = BASE + "tools/MediaLinks.kt"
FORMATS = BASE + "tools/DownloadFormats.kt"
DOWNLOADER = BASE + "tools/VideoDownloader.kt"


def need(pattern, text, what, flags=re.S):
    found = re.search(pattern, text, flags)
    if not found:
        fail(f"{what} not found; ai_catalog_project.py needs an update")
    return found


def f(text):
    return number(text.strip().rstrip("f"))


# ---- camera, light and 3D model layers ----

def special_layers(root, strings, issues):
    camera = source(root, CAMERA)
    fields = []
    for label, path, default, lo, hi in re.findall(
            r'Field\(R\.string\.(\w+), "([\w/-]+)", ([\d.]+)f, [\d.]+f, ([\d.]+)f, ([\d.]+)f', camera):
        if float(lo) == float(hi):  # "Zoom" is another view of fov, without a range of its own
            continue
        fields.append({"element": path, "label": label_of(strings, label, issues), "default": f(default), "min": f(lo), "max": f(hi)})
    if len(fields) < 6:
        fail("camera fields not found")
    light = source(root, LIGHT)
    types = re.findall(r'"(\w+)" to R\.string\.(light_\w+)', light)
    params = []
    for name, default, lo, hi in re.findall(r'EffectParam\("(\w+)", "", "float", "([\d.]+)", ([\d.]+)f, ([\d.]+)f', light):
        params.append({"property": name, "type": "float", "default": f(default), "min": f(lo), "max": f(hi)})
    if not types or len(params) != 2:
        fail("light types or settings not found")
    model = source(root, MODEL)
    model_params = [{"property": name, "type": kind, "label": label_of(strings, label, issues), "default": f(default),
                     "min": f(lo), "max": f(hi)}
                    for name, kind, default, lo, hi, label in re.findall(
                        r'EffectParam\("(\w+)", "", "(\w+)", "(-?[\d.]+)", (-?[\d.]+)f, (-?[\d.]+)f, [\d.]+f\) to R\.string\.(\w+)', model)]
    if len(model_params) != len(re.findall(r"EffectParam\(", model.split("ModelParams = listOf(")[1].split("\n)")[0])):
        fail("some 3D model settings were not read")
    structure = source(root, STRUCTURE)
    camera_new = need(r"fun EditorState\.addCamera\(\) \{.*?\n\}", structure, "addCamera").group(0)
    light_new = need(r"fun EditorState\.addLight\(\) \{.*?\n\}", structure, "addLight").group(0)
    return {
        "camera": {"attributes": {"type": {"values": ["perspective", "orthographic"], "new": need(r'attrs\["type"\] = "(\w+)"', camera_new, "camera type").group(1)}},
                   "note": "`element` is a child path: focus-blur/distance is the distance element inside focus-blur. Each holds `value` or keyframes. focus-blur and fog are off when enabled=\"false\".",
                   "settings": fields, "fogColor": "fog/color"},
        "light": {"attributes": {"type": {"values": [t for t, _ in types], "labels": [label_of(strings, s, issues) for _, s in types],
                                          "new": need(r'attrs\["type"\] = "(\w+)"', light_new, "light type").group(1)}},
                  "note": "Settings are property children. falloff is offered for point lights only.",
                  "color": {"property": "color", "type": "color", "default": "#ffffffff"}, "settings": params},
        "model": {"attributes": {"src": "the 3D model file (a media uri)", "pose": "skin pose of the model"},
                  "note": "Settings are property children.", "settings": model_params},
    }


# ---- the project file ----

def easings(root):
    text = source(root, KEYFRAMES)
    block = need(r"val count = when \(type\) \{(.*?)\n            \}", text, "easing table").group(1)
    counts = {}
    for names, count in re.findall(r'^\s*((?:"\w+"(?:, )?)+) -> (.+)$', block, re.M):
        for name in re.findall(r'"(\w+)"', names):
            counts[name] = number(count.strip()) if re.fullmatch(r"\d+", count.strip()) else None
    counts["cyclic"] = "5 to 7"
    counts["random"] = "3 or 6"
    if not {"linear", "cubicBezier", "bounce"} <= set(counts):
        fail("easing types not found")
    return [{"type": name, "numbers": value} for name, value in counts.items()]


def example_effect(root):
    import json
    path = root / "shared/assets/effects/gaussianblur.json"
    if not path.is_file():
        fail("the effect used in the example project (gaussianblur) is gone")
    params = json.loads(path.read_text(encoding="utf-8"))["params"]
    first = params[0]
    return "absent.gaussianblur", first["id"], first["type"], str(first["default"])


def example(root):
    effect, name, kind, default = example_effect(root)
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<scene title="Example" width="1080" height="1920" exportWidth="1080" exportHeight="1920" precompose="dynamicResolution" bgcolor="#ff000000" totalTime="3000" fps="30" retime="freeze">
  <text id="1001" label="Title" startTime="0" endTime="3000" fillType="color" mediaFillMode="fill" textMetrics="pixel" size="18" font="googlefonts?name=Roboto&amp;weight=400" wrapWidth="512" align="center">
    <transform>
      <location value="540,960,0" />
      <opacity>
        <kf t="0.000000" v="0" />
        <kf t="0.250000" v="1" e="cubicBezier 0.42 0 0.58 1" />
      </opacity>
    </transform>
    <fillColor value="#ffffffff" />
    <content>Hello</content>
    <effect id="{effect}" hidden="false">
      <property name="{name}" type="{kind}" value="{default}" />
    </effect>
  </text>
  <shape id="1002" label="Box" startTime="500" endTime="3000" fillType="color" s=".rect">
    <transform>
      <location value="540,1400,0" />
      <scale>
        <kf t="0.000000" v="0.5,0.5" />
        <kf t="1.000000" v="1,1" />
      </scale>
    </transform>
    <property name="size" type="vec2" value="200,100" />
    <fillColor value="#ff3d5ae0" />
  </shape>
</scene>
"""


def check_example(root, text):
    """Every element and attribute of the example must be a name the app's sources use."""
    tree = ElementTree.fromstring(text.encode("utf-8"))
    sources = "".join(p.read_text(encoding="utf-8") for p in sorted((root / BASE).rglob("*.kt")))
    names = set()
    for element in tree.iter():
        names.add(element.tag)
        names.update(element.attrib)
    missing = sorted(n for n in names if f'"{n}"' not in sources)
    if missing:
        fail("the example project uses names the app's code does not: " + ", ".join(missing))


def project_format(root, strings, issues):
    scene = source(root, SCENE)
    create = need(r'fun create\(title: String.*?linkedMapOf\((.*?)\),\n            \),', scene, "Scene.create").group(1)
    defaults = re.findall(r'"(\w+)" to ("[^"]*"|[\w$."{}()]+)', create)
    new_scene = {k: (v[1:-1] if v.startswith('"') and "$" not in v else "(set by the app)") for k, v in defaults}
    media = source(root, MEDIA)
    declaration = need(r"value class MediaDeclaration\(val node: XmlNode\) \{(.*?)\n\}", media, "MediaDeclaration").group(1)
    media_attrs = re.findall(r'node\["(\w+)"\]', declaration)
    keyframes = source(root, KEYFRAMES)
    need(r'val ms = oldStart \+ t \* \(oldEnd - oldStart\)', keyframes, "keyframe time rule")
    need(r'val easing = b\.e', keyframes, "which keyframe holds the easing")
    loops = need(r'when \(this\["loop"\]\) \{ "(\w+)" -> 1; "(\w+)" -> 2', keyframes, "loop modes")
    pause = need(r'\?: 0f\)\.coerceIn\(0f, ([\d.]+)f\)', keyframes, "loopPause range")
    links = source(root, VALUE_LINKS)
    link_attrs = re.findall(r'"(\w+)" to ', need(r'XmlNode\("valueLink", mapOf\((.*?)\)\)', links, "valueLink").group(1))
    exporter = source(root, EXPORTER)
    manifest = need(r'put\("format", "([\w-]+)"\)\.put\("version", (\d+)\)', exporter, "package manifest")
    project_entry = need(r'put\("project", "([\w.]+)"\)', exporter, "project entry").group(1)
    need(r'"amproj:media/', exporter, "package media uri")
    need(r'return EffectDefinition\("absent\.\$key"', source(root, EFFECTS), "effect id rule")
    text = example(root)
    check_example(root, text)
    return {
        "note": ("A project is an XML document whose root is `scene`. The layer attributes, the transform and the look (border, shadow, gradient) "
                 "are in layers.json. This file covers how the parts fit together."),
        "package": {"extension": ".absproj", "container": "zip", "format": manifest.group(1), "version": number(manifest.group(2)),
                    "entries": {project_entry: "the scene XML", "manifest.json": "format, version, title, project, media[] and fonts[]",
                                "media/<n>_<file name>": "packed media files", "fonts/<n>_<file name>": "packed imported fonts"},
                    "mediaUri": "inside project.xml a packed file is named amproj:media/<n>_<file name>"},
        "scene": {"newProject": new_scene, "childOrder": ["media", "bookmark", "layers, drawn in the order written"],
                  "bookmark": {"attributes": {"t": "time in milliseconds", "beat": "1 when it marks a beat"}}},
        "mediaDeclaration": {"element": "media", "attributes": media_attrs, "note": "One per file a layer uses; layers refer to it by `uri`."},
        "layers": {"note": "Each layer is a child of scene named after its kind. `id` is a unique number, `startTime`/`endTime` are milliseconds. A group is an `embedScene` with its own `scene` child.",
                   "children": {"transform": "location, pivot, scale, rotation, skew, tilt, opacity",
                                "fillColor": "value=#aarrggbb, used when fillType is color",
                                "property": "name, type, value: shape and other per-kind settings. For the .rect shape, `size` is half the width and half the height",
                                "effect": "an effect applied to the layer", "content": "the words of a text layer"}},
        "values": {"note": "Several numbers are comma separated: location and pivot x,y,z; scale, skew, tilt x,y; rotation and opacity one number.",
                   "attribute": "value"},
        "keyframes": {"element": "kf", "replaces": "the `value` attribute of the element it is inside",
                      "attributes": {"t": "0 to 1: position within the layer, 0 at startTime and 1 at endTime (not milliseconds)",
                                     "v": "the value, written like `value`", "e": "easing of the segment that ends at this keyframe; linear when absent"},
                      "loop": {"attribute": "loop", "values": [loops.group(1), loops.group(2)], "pauseAttribute": "loopPause", "pauseMax": f(pause.group(1))},
                      "easing": {"syntax": "[local] [reverse] <type> <numbers...>", "types": easings(root), "example": "cubicBezier 0.42 0 0.58 1"}},
        "effects": {"element": "effect", "attributes": {"id": "built-in effects: absent.<id in ai/effects>", "hidden": "true or false"},
                    "children": "one property (name, type, value) per parameter; a property can hold keyframes",
                    "packs": "an effect from a pack also carries name, version and pack"},
        "valueLinks": {"element": "valueLink", "attributes": link_attrs, "note": "Inside a value element: the number follows a number of another layer."},
        "example": {"note": "Put together from the rules above; every element and attribute name is checked against the app's code, but the file has not been opened in the app.",
                    "xml": text},
    }


# ---- Video Downloader ----

def downloader(root, strings, issues):
    links = source(root, LINKS)
    block = need(r"enum class LinkSite\(.*?\{\n(.*?)\n\}", links, "LinkSite").group(1)
    sites = [{"site": title, "hosts": [quoted(x) for x in split_top(hosts)]}
             for title, hosts in re.findall(r'\w+\("(\w+)", ([^)]*)\)', block)]
    kinds = split_top(need(r"enum class LinkKind\([^)]*\) \{(.*?)\}", links, "LinkKind").group(1))
    modes = split_top(need(r"enum class SaveMode \{(.*?)\}", source(root, FORMATS), "SaveMode").group(1))
    engine = source(root, DOWNLOADER)
    python = need(r'"python-([\d.]+)-[\w-]+\.tar\.gz", PYTHON_RELEASE.*?\n\s*([\d_]+),', engine, "Python download")
    mode_labels = {"Both": "downloader_video_audio", "VideoOnly": "downloader_video_only", "AudioOnly": "downloader_audio_only"}
    if set(modes) != set(mode_labels):
        fail("SaveMode changed")
    return {
        "note": "A tool in the app that saves video, audio or pictures from a link. " + label_of(strings, "downloader_rights", issues),
        "sites": sites,
        "linkKinds": [k.split("(")[0].strip() for k in kinds if k.strip()],
        "saveModes": [{"id": m, "label": label_of(strings, mode_labels[m], issues)} for m in modes],
        "addOn": {"note": "Needed once before the first download; can be removed in Settings.",
                  "android": {"parts": ["Python " + python.group(1), "yt-dlp"], "pythonBytes": number(python.group(2).replace("_", "")),
                              "requires": label_of(strings, "downloader_engine_unavailable", issues)},
                  "desktop": {"parts": ["yt-dlp"]}},
        "cannotDownload": [label_of(strings, s, issues) for s in ("downloader_error_unsupported", "downloader_error_login", "downloader_error_private")],
    }
