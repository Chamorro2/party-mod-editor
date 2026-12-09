"""Connects Blender with the mod.

  python blender.py      creates board.blend from your disc (and opens it)

After editing and saving in Blender:  python build_mod.py
"""
import json
import subprocess
import sys
import tempfile
from pathlib import Path

import legacy  # noqa: F401  (renames files and keys from the old Spanish names)
import geometry

HERE = Path(__file__).resolve().parent
BLEND = HERE / "board.blend"


def blender_exe():
    versions = sorted(Path(r"C:\Program Files\Blender Foundation").glob("Blender*/blender.exe"))
    if not versions:
        sys.exit("I can't find Blender.")
    return str(versions[-1])


def apply(raw):
    """Copies the pieces changed in board.blend into the model (bytearray)."""
    if not BLEND.exists():
        return 0
    with tempfile.TemporaryDirectory() as tmp:
        output = Path(tmp) / "v.json"
        r = subprocess.run([blender_exe(), "--background", str(BLEND), "--disable-autoexec", "--python-exit-code", "1",
                            "--python", str(HERE / "blender_export.py"), "--", str(output)],
                           capture_output=True, text=True, errors="replace")
        if r.returncode or not output.exists():
            sys.exit(f"Blender failed:\n{r.stdout[-3000:]}{r.stderr[-3000:]}")
        data = json.loads(output.read_text(encoding="utf-8"))
    for warning in data["warnings"]:
        print("warning:", warning)
    originals = {p["id"]: p for p in geometry.pieces(bytes(raw))[0]}
    changes = {}
    for key, new in data["vertices"].items():
        before = originals[key]["verts"]
        if len(new) != len(before) or any(abs(a - b) > 0.02 for v, w in zip(new, before) for a, b in zip(v, w)):
            changes[key] = new
    n = geometry.apply(raw, changes)
    print(f"Blender: {n} pieces changed")
    return n


def create():
    import build_mod
    import textures

    if BLEND.exists():
        sys.exit(f"{BLEND} already exists and I won't overwrite it. To start from scratch, rename it.")
    raw = build_mod.base_map()[0]
    if not textures.ORIGINAL.exists():
        textures.export(raw)
    with tempfile.TemporaryDirectory() as tmp:
        copy = Path(tmp) / "map.brres"
        copy.write_bytes(raw)
        r = subprocess.run([blender_exe(), "--background", "--factory-startup", "--python-exit-code", "1",
                            "--python", str(HERE / "blender_import.py"), "--", str(copy)],
                           capture_output=True, text=True, errors="replace")
    if r.returncode or not BLEND.exists():
        sys.exit(f"Blender failed:\n{r.stdout[-3000:]}{r.stderr[-3000:]}")
    print(next((l for l in r.stdout.splitlines() if l.startswith("RESULT")), ""))
    print(f"Created {BLEND}")


if __name__ == "__main__":
    sys.dont_write_bytecode = True
    create()
    if "--no-open" not in sys.argv:
        subprocess.Popen([blender_exe(), str(BLEND)])
