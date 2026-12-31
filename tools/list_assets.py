"""Write unreal/assets.json: every asset file, what is in it and whether the Godot game uses it."""
import json
import re
import struct
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKIP = {".import", ".uid"}


def gltf(path):
    data = path.read_bytes()
    if path.suffix == ".glb":
        size = struct.unpack("<I", data[12:16])[0]
        return json.loads(data[20:20 + size])
    return json.loads(data)


used, todo = set(), [p for d in ("scenes", "scripts") for p in (ROOT / d).iterdir()
                     if p.suffix in {".tscn", ".gd"} and p.stem != "operative"]
for source in todo:
    used.update(re.findall(r'res://(assets/[^"]+)', source.read_text()))
files = sorted(p for p in (ROOT / "assets").rglob("*") if p.is_file() and p.suffix not in SKIP)
models = {p: gltf(p) for p in files if p.suffix in {".glb", ".gltf"}}
parts = {}
for path, doc in models.items():
    for item in doc.get("buffers", []) + doc.get("images", []):
        uri = item.get("uri", "")
        if uri and not uri.startswith("data:"):
            part = (path.parent / uri.replace("%20", " ")).resolve()
            assert part.exists(), f"{path} needs missing {uri}"
            parts.setdefault(str(part.relative_to(ROOT)), []).append(str(path.relative_to(ROOT)))
rows = []
for path in files:
    name = str(path.relative_to(ROOT))
    row = {"file": name, "bytes": path.stat().st_size, "used_in_godot": name in used}
    if name in parts:
        row["part_of"] = parts[name]
        row["used_in_godot"] |= any(m in used for m in parts[name])
    if path in models:
        doc, acc = models[path], models[path].get("accessors", [])
        row["meshes"] = len(doc.get("meshes", []))
        row["triangles"] = sum(
            acc[q.get("indices", q["attributes"]["POSITION"])]["count"] // 3
            for m in doc.get("meshes", []) for q in m["primitives"])
        row["skeletal"] = bool(doc.get("skins"))
        row["animations"] = [a.get("name", "") for a in doc.get("animations", [])]
        row["materials"] = [m.get("name", "") for m in doc.get("materials", [])]
    rows.append(row)
missing = used - {r["file"] for r in rows}
assert not missing, missing
(ROOT / "unreal").mkdir(exist_ok=True)
(ROOT / "unreal/assets.json").write_text(json.dumps(rows, indent=1) + "\n")
print(len(rows), "files", len(models), "models", Counter(r["used_in_godot"] for r in rows),
      "models used", sum(r["used_in_godot"] for r in rows if "meshes" in r))
