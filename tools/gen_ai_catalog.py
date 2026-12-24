#!/usr/bin/env python3
"""Builds the AI-readable catalog of AbsentMotion effects in docs/ai/.

Reads the app's own definitions and writes compact, machine-readable files that an AI can load to learn what
AbsentMotion can do: every effect with its parameters, ranges, options and presets (shared/assets/effects/*.json,
shader source left out), plus animations, loops and transitions (Motions.kt), shapes (shapes.xml), bundled
fonts, export options, audio effects, speed and camera presets, palettes, built-in tool limits, blend modes,
brush and easing presets (see
ai_catalog_motion.py and ai_catalog_app.py). See docs/AI_TOOLSET.md for how to read the files.

    python3 tools/gen_ai_catalog.py            # write docs/ai/
    python3 tools/gen_ai_catalog.py --check    # exit 1 if docs/ai/ is out of date (for CI)
"""
import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ai_catalog_ai  # noqa: E402
import ai_catalog_app  # noqa: E402
import ai_catalog_layers  # noqa: E402
import ai_catalog_motion  # noqa: E402
import ai_catalog_packs  # noqa: E402
import ai_catalog_project  # noqa: E402

DEFAULT_ROOT = Path(__file__).resolve().parents[1]
SCHEMA = 1
MAX_SHARD_BYTES = 60000
PREFIXES = ("com.alightcreative.effects.", "com.alightcreative.effect.", "com.alightcreative.")
CATEGORY_LABELS = {
    "color": "Color & Light", "blur": "Blur", "distort": "Distort/Warp", "drawing": "Drawing & Edges",
    "procedural": "Procedural", "key": "Matte/Mask/Key", "opacity": "Opacity/Visibility", "move": "Move/Transform",
    "repeat": "Repeat", "3d": "3D", "text": "Text", "other": "Other",
}
EFFECT_KEYS = ("id", "name", "category", "since", "native", "description", "aliases", "params", "presets",
               "shortcuts", "images")


def dump(obj):
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":"))


def dump_lines(obj):
    """Top-level keys on their own lines and one list item per line, so diffs and greps stay readable."""
    rows = []
    for key, value in obj.items():
        if isinstance(value, list) and len(value) > 1 and all(isinstance(item, dict) for item in value):
            rows.append(dump(key) + ":[\n" + ",\n".join(dump(item) for item in value) + "\n]")
        else:
            rows.append(dump(key) + ":" + dump(value))
    return "{\n" + ",\n".join(rows) + "\n}\n"


def first_sentence(text, limit=140):
    """First sentence of a description, for the index. The full text stays in the effect's own file."""
    match = re.match(r"(.+?[.!?])(\s|$)", text.strip())
    sentence = match.group(1) if match else text.strip()
    return sentence if len(sentence) <= limit else sentence[:limit - 1].rstrip() + "\u2026"


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def validate(effect, issues):
    eid = effect["id"]
    ids = [p["id"] for p in effect["params"]]
    for dup in sorted({i for i in ids if ids.count(i) > 1}):
        issues.append(f"{eid}: parameter id '{dup}' is used twice")
    for p in effect["params"]:
        pid, ptype = p["id"], p["type"]
        for dep in (p.get("when") or {}):
            if dep not in ids:
                issues.append(f"{eid}.{pid}: 'when' refers to unknown parameter '{dep}'")
        if ptype == "choice":
            options = p.get("options") or []
            default = p.get("default")
            if not options:
                issues.append(f"{eid}.{pid}: choice without options")
            elif not isinstance(default, int) or not 0 <= default < len(options):
                issues.append(f"{eid}.{pid}: choice default {default!r} is outside 0..{len(options) - 1}")
        elif ptype == "float" and "min" in p and "max" in p:
            default = p.get("default")
            if isinstance(default, (int, float)) and not p["min"] <= default <= p["max"]:
                issues.append(f"{eid}.{pid}: default {default} is outside {p['min']}..{p['max']}")
        elif ptype == "color" and not re.fullmatch(r"#[0-9a-fA-F]{6}([0-9a-fA-F]{2})?", str(p.get("default", ""))):
            issues.append(f"{eid}.{pid}: color default {p.get('default')!r} is not #RRGGBB")


def load_effects(root):
    folder = root / "shared/assets/effects"
    order = read_json(folder / "index.json")
    if len(order) != len(set(order)):
        sys.exit("error: index.json lists an effect twice")
    effects, issues = [], []
    for eid in order:
        path = folder / (eid + ".json")
        if not path.is_file():
            sys.exit(f"error: index.json lists '{eid}' but {path.name} does not exist")
        raw = read_json(path)
        if raw.get("id") != eid:
            sys.exit(f"error: {path.name} has id {raw.get('id')!r}, expected {eid!r}")
        for key in ("name", "category", "description", "params"):
            if key not in raw:
                sys.exit(f"error: {path.name} has no '{key}'")
        effect = {key: raw[key] for key in EFFECT_KEYS if key in raw}
        validate(effect, issues)
        effects.append(effect)
    return effects, issues


def shards_for(category, effects):
    """Splits one category into files of at most MAX_SHARD_BYTES, keeping the app's effect order."""
    chunks, current, size = [], [], 0
    for effect in effects:
        line = dump(effect)
        if current and size + len(line) > MAX_SHARD_BYTES:
            chunks.append(current)
            current, size = [], 0
        current.append(line)
        size += len(line) + 2
    if current:
        chunks.append(current)
    names = [f"effects/{category}.json"] if len(chunks) == 1 else [f"effects/{category}-{n + 1}.json" for n in range(len(chunks))]
    return names, chunks


def build(root, version=None):
    """version: write this app version into the index (check mode keeps the one already in docs/ai)."""
    effects, issues = load_effects(root)
    props = root / "version.properties"
    version = version or ""
    if not version and props.is_file():
        match = re.search(r"^versionName=(.+)$", props.read_text(encoding="utf-8"), re.M)
        version = match.group(1).strip() if match else ""

    categories = []
    for effect in effects:
        if effect["category"] not in categories:
            categories.append(effect["category"])

    files, where, meta = {}, {}, []
    for category in categories:
        members = [e for e in effects if e["category"] == category]
        names, chunks = shards_for(category, members)
        start = 0
        for name, chunk in zip(names, chunks):
            for effect in members[start:start + len(chunk)]:
                where[effect["id"]] = name
            start += len(chunk)
            head = dump({"schema": SCHEMA, "category": category, "label": CATEGORY_LABELS.get(category, category)})[:-1]
            files[name] = head + ',"effects":[\n' + ",\n".join(chunk) + "\n]}\n"
        meta.append({"id": category, "label": CATEGORY_LABELS.get(category, category), "count": len(members), "files": names})

    lines = []
    for effect in effects:
        row = {"id": effect["id"], "name": effect["name"], "category": effect["category"]}
        if "since" in effect:
            row["since"] = effect["since"]
        row["summary"] = first_sentence(effect["description"])
        row["params"] = len(effect["params"])
        row["file"] = where[effect["id"]]
        lines.append(dump(row))
    head = dump({"schema": SCHEMA, "app": "AbsentMotion", "version": version, "effectCount": len(effects),
                 "categories": meta})[:-1]
    files["effects-index.json"] = head + ',"effects":[\n' + ",\n".join(lines) + "\n]}\n"

    foreign = read_json(root / "shared/assets/effects/foreign.json")
    known = {e["id"] for e in effects}
    mapping = {}
    for full, rule in sorted(foreign.items()):
        mapping[full] = rule["to"]
        if rule["to"] not in known:
            issues.append(f"foreign.json: '{full}' maps to unknown effect '{rule['to']}'")
    lines = [f"{dump(k)}:{dump(v)}" for k, v in mapping.items()]
    files["alight-map.json"] = dump({"schema": SCHEMA}).replace("}", "") + ',"map":{\n' + ",\n".join(lines) + "\n}}\n"
    extra, more = ai_catalog_motion.build(root, known, SCHEMA)
    issues.extend(more)
    more_data, more = ai_catalog_app.build(root, SCHEMA)
    issues.extend(more)
    ai_data = ai_catalog_ai.build(root, ai_catalog_motion.read_strings(root), issues)
    ai_data["schema"] = SCHEMA
    more_data["ai-features.json"] = ai_data
    layer_data = ai_catalog_layers.build(root, ai_catalog_motion.read_strings(root), issues)
    layer_data["special"] = ai_catalog_project.special_layers(root, ai_catalog_motion.read_strings(root), issues)
    layer_data["schema"] = SCHEMA
    for name, build_it in (("project-format.json", ai_catalog_project.project_format), ("downloader.json", ai_catalog_project.downloader)):
        more_data[name] = build_it(root, ai_catalog_motion.read_strings(root), issues)
        more_data[name]["schema"] = SCHEMA
    more_data["layers.json"] = layer_data
    for name, data in {**extra, **more_data}.items():
        files[name] = dump_lines(data)
    return files, issues


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--root", type=Path, default=DEFAULT_ROOT, help="repository root (default: this script's repository)")
    parser.add_argument("--out", type=Path, help="output folder (default: <root>/docs/ai)")
    parser.add_argument("--check", action="store_true", help="do not write; exit 1 if the files differ from what would be written")
    parser.add_argument("--packs", action="store_true", help="download the effect packs and write docs/ai/packs/ and docs/ai/downloadable.json (needs internet)")
    parser.add_argument("--community-url", help="raw URL of the Community repository (default: taken from AboutScreen.kt)")
    args = parser.parse_args()
    out = args.out or args.root / "docs/ai"
    if args.packs:
        files, issues = ai_catalog_packs.build(args.root, SCHEMA, ai_catalog_packs.community_url(args.root, args.community_url))
        for issue in issues:
            print("warning:", issue, file=sys.stderr)
        (out / "packs").mkdir(parents=True, exist_ok=True)
        for old in (out / "packs").glob("*.json"):
            if f"packs/{old.name}" not in files:
                old.unlink()
        for name, text in files.items():
            (out / name).write_text(text, encoding="utf-8", newline="\n")
            if len(text.encode("utf-8")) > 128000:
                print(f"warning: {name} is {len(text.encode('utf-8'))} bytes", file=sys.stderr)
        print(f"wrote {len(files)} files ({len(files) - 1} pack files + downloadable.json) to {out}")
        return 1 if issues else 0
    recorded = None
    if args.check and (out / "effects-index.json").is_file():
        recorded = json.loads((out / "effects-index.json").read_text(encoding="utf-8")).get("version")
    files, issues = build(args.root, recorded)

    for issue in issues:
        print("warning:", issue, file=sys.stderr)
    for name, text in files.items():
        if len(text.encode("utf-8")) > 128000:
            print(f"warning: {name} is {len(text.encode('utf-8'))} bytes", file=sys.stderr)

    if args.check:
        stale = [n for n, t in files.items() if not (out / n).is_file() or (out / n).read_text(encoding="utf-8") != t]
        extra = sorted(str(p.relative_to(out)) for p in (out / "effects").glob("*.json") if str(p.relative_to(out)) not in files) if (out / "effects").is_dir() else []
        for name in stale + extra:
            print("out of date:", name)
        packs = ai_catalog_packs.check(args.root, out)
        for problem in packs:
            print("out of date:", problem)
        if packs:
            print("run: python3 tools/gen_ai_catalog.py --packs")
        print("docs/ai is up to date" if not stale and not extra and not packs else "run: python3 tools/gen_ai_catalog.py")
        props = args.root / "version.properties"
        match = re.search(r"^versionName=(.+)$", props.read_text(encoding="utf-8"), re.M) if props.is_file() else None
        if match and recorded and match.group(1).strip() != recorded:
            print(f"note: the catalog was made for app version {recorded}; the app is now {match.group(1).strip()} (the version alone is not checked)")
        return 1 if stale or extra or packs else 0

    (out / "effects").mkdir(parents=True, exist_ok=True)
    for old in (out / "effects").glob("*.json"):
        if str(old.relative_to(out)) not in files:
            old.unlink()
    for name, text in files.items():
        (out / name).write_text(text, encoding="utf-8", newline="\n")
    print(f"wrote {len(files)} files to {out} ({sum(1 for n in files if n.startswith('effects/'))} effect files)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
