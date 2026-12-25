"""Effect packs and online fonts for the AI catalog (used by gen_ai_catalog.py).

The effect packs ("More Effects") are downloaded by the app from the Community repository, so their effects are not in
shared/assets/effects. Their list is in shared/assets/effect-packs.json. This module downloads each pack, checks it against the
size and SHA-256 recorded there, and writes the parameters of every effect (no shader code, no embedded images) to docs/ai/packs/.
It also writes docs/ai/downloadable.json: the packs, the online fonts and a note on Community content.

Every effect keeps the `author` and `licence` its creator gave it. The licences differ per pack: read them before reusing the files.

    python3 tools/gen_ai_catalog.py --packs    # needs internet; rewrites docs/ai/packs/ and docs/ai/downloadable.json
    python3 tools/gen_ai_catalog.py --check    # offline: checks the files against effect-packs.json and the font catalog
"""
import hashlib
import io
import json
import re
import urllib.request
import zipfile
from collections import Counter

import ai_catalog_app
from ai_catalog_motion import fail

PACKS = "shared/assets/effect-packs.json"
ABOUT = "shared/kotlin/app/absentmotion/ui/home/AboutScreen.kt"
KEEP = ("name", "category", "description", "author", "licence", "version", "minVersion", "params")
SHARD_BYTES = 60000


def dump(obj):
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":"))


def community_url(root, override=None):
    if override:
        return override.rstrip("/") + "/"
    text = (root / ABOUT).read_text(encoding="utf-8")
    match = re.search(r'HOME_PAGE\s*=\s*"https://github\.com/([\w.-]+)/', text)
    if not match:
        fail("HOME_PAGE not found in " + ABOUT + "; pass --community-url")
    return f"https://raw.githubusercontent.com/{match.group(1)}/AbsentMotion-Community/main/"


def read_items(root):
    data = json.loads((root / PACKS).read_text(encoding="utf-8"))
    return [item for item in data["items"] if item.get("kind") == "effect"]


def download(url):
    last = None
    for _ in range(3):
        try:
            with urllib.request.urlopen(url, timeout=120) as response:
                return response.read()
        except OSError as error:  # network errors, HTTP errors
            last = error
    fail(f"could not download {url}: {last}")


def read_pack(item, data, issues):
    """Effects of one downloaded pack as catalog records."""
    if hashlib.sha256(data).hexdigest() != item["sha256"] or len(data) != item["bytes"]:
        fail(f"pack {item['name']} does not match the size and SHA-256 in {PACKS}; update the list or try again")
    archive = zipfile.ZipFile(io.BytesIO(data))
    wanted = {c["id"]: c for c in item["contents"]}
    effects = []
    for name in archive.namelist():
        if not name.endswith(".json"):
            continue
        raw = json.loads(archive.read(name))
        record = {"id": f"{item['name']}.{raw['id']}"}
        for key in KEEP:
            if key in raw:
                record[key] = raw[key]
        images = raw.get("images")
        if images:
            record["usesImages"] = len(images)
        if record["id"] not in wanted:
            issues.append(f"{item['name']}: {name} is in the pack but not in the list in {PACKS}")
        elif wanted[record["id"]]["name"] != record["name"]:
            issues.append(f"{item['name']}: '{record['id']}' is named '{record['name']}' in the pack and '{wanted[record['id']]['name']}' in the list")
        for param in record.get("params", []):
            if "id" not in param or "type" not in param:
                issues.append(f"{record['id']}: a parameter has no id or type")
        effects.append(record)
    order = {c["id"]: n for n, c in enumerate(item["contents"])}
    effects.sort(key=lambda e: order.get(e["id"], len(order)))
    for missing in sorted(set(wanted) - {e["id"] for e in effects}):
        issues.append(f"{item['name']}: '{missing}' is in the list but not in the pack")
    return effects


def shards(item, effects):
    chunks, current, size = [], [], 0
    for effect in effects:
        line = dump(effect)
        if current and size + len(line) > SHARD_BYTES:
            chunks.append(current)
            current, size = [], 0
        current.append(line)
        size += len(line) + 2
    chunks.append(current)
    names = [f"packs/{item['name']}-{n + 1}.json" for n in range(len(chunks))]
    out = {}
    for name, chunk in zip(names, chunks):
        head = dump({"schema": 1, "pack": item["name"], "title": item["title"], "creator": item["creator"], "credit": item.get("credit", "")})[:-1]
        out[name] = head + ',"effects":[\n' + ",\n".join(chunk) + "\n]}\n"
    return out


def online_fonts(root):
    rows = ai_catalog_app.read_fonts(root)
    return [{k: v for k, v in row.items() if k != "bundled"} for row in rows if not row["bundled"]]


def build(root, schema, base_url):
    """Downloads every pack. Returns ({file name: text}, issues)."""
    issues, files, summary = [], {}, []
    for item in read_items(root):
        effects = read_pack(item, download(base_url + item["file"]), issues)
        names = shards(item, effects)
        files.update(names)
        summary.append({
            "id": item["name"], "title": item["title"], "creator": item["creator"], "official": bool(item.get("official")),
            "description": item["description"], "tags": item.get("tags", []), "minAppVersionCode": item.get("minVersion"),
            "credit": item.get("credit", ""), "effectCount": len(effects),
            "licences": dict(Counter(e.get("licence", "none given") for e in effects)),
            "authors": dict(Counter(e.get("author", "") for e in effects)),
            "paramTypes": sorted({p["type"] for e in effects for p in e.get("params", [])}),
            "packBytes": item["bytes"], "packSha256": item["sha256"], "files": list(names)})
    fonts = online_fonts(root)
    doc = {
        "schema": schema,
        "note": "Everything here is downloaded by the app on demand and is not installed by default. Prefer the built-in effects and fonts; if you use one of these, tell the person it needs the pack or font downloaded first.",
        "effectPacks": {
            "note": "Packs from More Effects. Each effect's parameters are in the files listed under `files` (same format as docs/ai/effects, with `author` and `licence`; an effect id is `<pack id>.<effect>`). Shader code and embedded images are left out (`usesImages` counts the images an effect carries). The licence of each effect is its own: the packs differ, and some have no licence given.",
            "packs": summary},
        "onlineFonts": {"note": "Google Fonts families the app downloads when they are chosen.", "families": fonts},
        "community": {"note": "Effects and tools shared in the app's Community tab are downloaded on demand and change over time, so they are not listed. A tool is a JavaScript add-on; see docs/TOOLS.md."},
    }
    files["downloadable.json"] = dump_lines_nested(doc)
    return files, issues


def dump_lines_nested(doc):
    """downloadable.json: top-level sections on their own lines, packs and fonts one per line."""
    rows = []
    for key, value in doc.items():
        if isinstance(value, dict) and any(isinstance(v, list) and v and isinstance(v[0], dict) for v in value.values()):
            inner = []
            for k, v in value.items():
                if isinstance(v, list) and v and isinstance(v[0], dict):
                    inner.append(dump(k) + ":[\n" + ",\n".join(dump(i) for i in v) + "\n]")
                else:
                    inner.append(dump(k) + ":" + dump(v))
            rows.append(dump(key) + ":{\n" + ",\n".join(inner) + "\n}")
        else:
            rows.append(dump(key) + ":" + dump(value))
    return "{\n" + ",\n".join(rows) + "\n}\n"


def check(root, out):
    """Offline: are the pack files in `out` still what effect-packs.json and the font catalog describe?"""
    problems = []
    path = out / "downloadable.json"
    if not path.is_file():
        return ["downloadable.json is missing"]
    doc = json.loads(path.read_text(encoding="utf-8"))
    recorded = {p["id"]: p for p in doc["effectPacks"]["packs"]}
    items = read_items(root)
    if set(recorded) != {i["name"] for i in items}:
        problems.append("the packs in downloadable.json differ from " + PACKS)
    for item in items:
        pack = recorded.get(item["name"])
        if not pack:
            continue
        if pack["packSha256"] != item["sha256"]:
            problems.append(f"pack {item['name']} changed upstream (SHA-256 differs)")
            continue
        found = set()
        for name in pack["files"]:
            shard = out / name
            if not shard.is_file():
                problems.append(f"{name} is missing")
                continue
            found |= {e["id"] for e in json.loads(shard.read_text(encoding="utf-8"))["effects"]}
        if found != {c["id"] for c in item["contents"]}:
            problems.append(f"pack {item['name']}: its effect files do not list the same effects as {PACKS}")
    if doc["onlineFonts"]["families"] != online_fonts(root):
        problems.append("the online font list differs from the font catalog")
    known = {n for p in recorded.values() for n in p["files"]}
    if (out / "packs").is_dir():
        for extra in sorted(f"packs/{p.name}" for p in (out / "packs").glob("*.json")):
            if extra not in known:
                problems.append(f"{extra} is not listed in downloadable.json")
    return problems
