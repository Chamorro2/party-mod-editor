"""New Mii animations, made in Blender, for the custom events.

project.json:
    "mii_anims": [{"id": "a1", "name": "Dance"}]
Each one is animations/<id>.blend: the Mii's skeleton (the "Mii" armature, taken from your own disc) and a
doll to see the poses. Animate the bones in Blender and save; when the mod is built the animation becomes
disc/party_mod/<id>.branm (a CHR0, like the game's own pm*.branm), and the event plays it on the player
with cs::Model::addMotion (the Winter mod does the same in its cave).

Nothing here comes with the editor: the skeleton and the game animations to start from are read from the
user's disc.
"""
import json
import math
import struct
import subprocess
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
FOLDER = HERE / "animations"
CACHE = HERE / "cache"
MAX_ANIMS = 8
PLAYER = "ch_base/player/pl001.brres.lz"
MOTIONS = "ch_base/player_motion.branm.lz"
SKIP = ("nw4r_root", "body_boy", "body_girl", "hook_etc1")
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)


# ---------- files from the disc ----------
def _disc_file(path):
    """A file of the user's disc (decompressed), kept in cache/."""
    import build_mod
    target = CACHE / Path(path).name.replace(".lz", "")
    if target.exists():
        return target
    CACHE.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        r = subprocess.run([str(build_mod.DOLPHIN_TOOL), "extract", "-i", build_mod.disc(), "-s", path,
                            "-o", str(Path(tmp) / "x"), "-q"], capture_output=True, creationflags=NO_WINDOW)
        found = next(Path(tmp).rglob(Path(path).name), None)
        if r.returncode or not found:
            raise ValueError(f"I can't read {path} from your disc")
        data = found.read_bytes()
    if data[:1] and data[0] in (0x10, 0x11):
        data = build_mod.decompress(data)
    target.write_bytes(data)
    return target


def _to_json(brres):
    """RiiStudio's JSON of a .brres (and its buffers)."""
    import models
    out = brres.with_suffix(".json")
    if not out.exists() or out.stat().st_mtime < brres.stat().st_mtime:
        r = subprocess.run([str(models.RIISTUDIO), "brres-to-json", str(brres), str(out)],
                           capture_output=True, text=True, errors="replace", creationflags=NO_WINDOW)
        if r.returncode or not out.exists():
            raise ValueError("RiiStudio couldn't read " + brres.name)
    return json.loads(out.read_text(encoding="utf-8")), out.with_suffix(".bin")


def skeleton():
    """The Mii's bones: [{"name", "parent", "translate", "rotate"}], parents first."""
    target = CACHE / "mii_skeleton.json"
    if target.exists():
        return json.loads(target.read_text(encoding="utf-8"))["bones"]
    data, _ = _to_json(_disc_file(PLAYER))
    raw = data["models"][0]["bones"]
    bones = []
    for b in raw:
        if b["name"] in SKIP or b["name"].startswith("hook_"):
            continue
        parent = raw[b["parent"]]["name"] if b["parent"] >= 0 else None
        bones.append({"name": b["name"], "parent": parent if parent not in SKIP else None,
                      "translate": b["translate"], "rotate": b["rotate"]})
    target.write_text(json.dumps({"bones": bones}, indent=1), encoding="utf-8")
    return bones


# ---------- RiiStudio's buffer file (.bin next to the .json) ----------
def read_buffers(path):
    b = Path(path).read_bytes()
    assert b[:4] == b"RBUF", "not a RiiStudio buffer file"
    n = struct.unpack(">I", b[8:12])[0]
    table = [struct.unpack(">II", b[16 + 8 * i:24 + 8 * i]) for i in range(n)]
    return [b[o:o + s] for o, s in table]


def write_buffers(path, buffers):
    head = 16 + 8 * len(buffers)
    pos, table = (head + 63) // 64 * 64, []
    for x in buffers:
        table.append((pos, len(x)))
        pos = (pos + len(x) + 63) // 64 * 64
    out = bytearray(pos)
    out[0:16] = b"RBUF" + struct.pack(">III", 100, len(buffers), pos)
    for i, (o, s) in enumerate(table):
        out[16 + 8 * i:24 + 8 * i] = struct.pack(">II", o, s)
        out[o:o + s] = buffers[i]
    Path(path).write_bytes(bytes(out))


# ---------- game animations (to start from) ----------
def _sample(keys, f):
    """Value of a Hermite track (keys: [(frame, value, slope)]) at frame f."""
    if f <= keys[0][0]:
        return keys[0][1]
    for (f0, v0, s0), (f1, v1, s1) in zip(keys, keys[1:]):
        if f <= f1:
            d = f1 - f0
            t = (f - f0) / d if d else 0
            t2, t3 = t * t, t * t * t
            return ((2 * t3 - 3 * t2 + 1) * v0 + (t3 - 2 * t2 + t) * d * s0
                    + (-2 * t3 + 3 * t2) * v1 + (t3 - t2) * d * s1)
    return keys[-1][1]


def game_motion(name):
    """A game animation (e.g. "pm000_09") as frames: {"frames": n, "bones": {bone: [[t..., r...], ...]}}."""
    data, bin_path = _to_json(_disc_file(MOTIONS))
    chr0 = next((c for c in data["chrs"] if c["name"] == name), None)
    if chr0 is None:
        raise ValueError(f"the game has no animation {name}")
    buffers = read_buffers(bin_path)
    bind = {b["name"]: b for b in skeleton()}
    n = int(chr0["frameDuration"]) + 1
    out = {}
    for node in chr0["nodes"]:
        if node["name"] not in bind:
            continue
        flags, tracks = node["flags"], list(node["tracks"])
        b = bind[node["name"]]
        values = [list(b["translate"]), list(b["rotate"])]  # what isn't animated keeps the bind pose
        curves = [[None] * 3, [None] * 3]
        if flags & (1 << 22):  # scale: not used
            tracks = tracks[3:] if not flags & (1 << 4) else tracks[1:]
        for kind, has in ((1, 1 << 23), (0, 1 << 24)):  # rotation, then translation
            if not flags & has:
                continue
            iso = flags & (1 << (5 if kind == 1 else 6))
            for i in range(1 if iso else 3):
                t = chr0["tracks"][tracks.pop(0)]
                raw = buffers[t["framesDataBufferId"]]
                keys = [struct.unpack("<3d", raw[k:k + 24]) for k in range(0, len(raw), 24)][:t["numKeyFrames"]]
                if t["quant"].startswith("Baked"):  # one value per frame (no frame numbers)
                    keys = [(float(k), v[1], 0.0) for k, v in enumerate(keys)]
                    keys = [(f, v, ((keys[min(i + 1, len(keys) - 1)][1] - keys[max(i - 1, 0)][1]) / 2))
                            for i, (f, v, _) in enumerate(keys)]
                for j in ([0, 1, 2] if iso else [i]):
                    curves[kind][j] = keys
        frames = []
        for f in range(n):
            v = [c and _sample(c, f) for c in curves[0]], [c and _sample(c, f) for c in curves[1]]
            frames.append([v[0][i] if curves[0][i] else values[0][i] for i in range(3)]
                          + [v[1][i] if curves[1][i] else values[1][i] for i in range(3)])
        out[node["name"]] = frames
    return {"frames": n, "bones": out}


def start_motions():
    """{key: game animation name} of the Mii animations the events offer (from the SDK's comments)."""
    import custom_events
    import re
    header = Path(__import__("build_mod").SDK) / "include" / "wp" / "mr001" / "PlayerManager.hpp"
    names = {}
    if header.exists():
        for m in re.finditer(r"MOTION_(\w+),\s*//\s*(pm\d+_\d+)", header.read_text(encoding="utf-8", errors="replace")):
            names[m.group(1)] = m.group(2)
    return {k: names[v] for k, v in custom_events.MOTIONS.items() if v in names}


# ---------- Blender ----------
def blend(ident):
    return FOLDER / f"{ident}.blend"


def create(ident, start=None):
    """Makes animations/<id>.blend with the Mii's skeleton (start: a key of start_motions())."""
    import blender
    FOLDER.mkdir(exist_ok=True)
    target = blend(ident)
    if target.exists():
        raise ValueError(f"{target.name} already exists")
    with tempfile.TemporaryDirectory() as tmp:
        sk = Path(tmp) / "skeleton.json"
        sk.write_text(json.dumps({"bones": skeleton()}), encoding="utf-8")
        args = ["rig", str(sk), str(target)]
        if start:
            first = Path(tmp) / "start.json"
            first.write_text(json.dumps(game_motion(start_motions()[start])), encoding="utf-8")
            args.append(str(first))
        r = subprocess.run([blender.blender_exe(), "--background", "--factory-startup", "--python-exit-code", "1",
                            "--python", str(HERE / "blender_anim.py"), "--", *args],
                           capture_output=True, text=True, errors="replace", creationflags=NO_WINDOW)
    if r.returncode or not target.exists():
        raise ValueError("Blender failed:\n" + (r.stdout + r.stderr)[-1500:])
    return target


def open_blend(ident):
    import blender
    subprocess.Popen([blender.blender_exe(), str(blend(ident))])


def bake(ident):
    """The animation of animations/<id>.blend, as frames."""
    import blender
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp) / "anim.json"
        r = subprocess.run([blender.blender_exe(), "--background", str(blend(ident)), "--disable-autoexec",
                            "--python-exit-code", "1", "--python", str(HERE / "blender_anim.py"), "--", "bake",
                            str(out)], capture_output=True, text=True, errors="replace", creationflags=NO_WINDOW)
        if r.returncode or not out.exists():
            raise ValueError("Blender failed:\n" + (r.stdout + r.stderr)[-1500:])
        return json.loads(out.read_text(encoding="utf-8"))


# ---------- CHR0 ----------
FLAG_ONE, FLAG_SCALE_ONE, FLAG_SCALE_ISO = 1, 1 << 3, 1 << 4
FLAG_ROT, FLAG_TRANS = 1 << 23, 1 << 24


def chr0_file(name, anim, out):
    """Writes a .branm (a brres with one CHR0 called name) from frames ({"frames", "bones"})."""
    import models
    keep = {b["name"] for b in skeleton()}
    buffers, tracks, nodes = [], [], []
    n = anim["frames"]

    consts = []  # (node, slot, value): numbered after the animated tracks

    def track(values):
        if max(values) - min(values) < 1e-4:
            consts.append(values[0])
            return True
        keys = bytearray()
        for f, v in enumerate(values):
            a, b = values[max(f - 1, 0)], values[min(f + 1, len(values) - 1)]
            slope = (b - a) / ((min(f + 1, len(values) - 1)) - max(f - 1, 0) or 1)
            keys += struct.pack("<3d", float(f), v, slope)
        buffers.append(bytes(keys))
        tracks.append({"framesDataBufferId": len(buffers) - 1, "numKeyFrames": len(values), "offset": 0.0,
                       "quant": "Track96", "scale": 1.0, "step": 0.0})
        return False

    for bone in [b["name"] for b in skeleton()]:
        frames = anim["bones"].get(bone)
        if bone not in keep or not frames:
            continue
        flags = FLAG_ONE | FLAG_SCALE_ONE | FLAG_SCALE_ISO | FLAG_ROT | FLAG_TRANS
        ids = []
        any_rot = any_trans = False
        for i, column in enumerate((3, 4, 5, 0, 1, 2)):  # rotation X Y Z, then translation X Y Z
            fixed = track([f[column] for f in frames])
            ids.append(-len(consts) if fixed else len(tracks) - 1)  # Const: -(its number + 1)
            if fixed:
                flags |= 1 << (16 + i)  # 16-18 rotation fixed, 19-21 translation fixed
            elif i < 3:
                any_rot = True
            else:
                any_trans = True
        if any_rot:
            flags |= 3 << 27  # rotation: 96-bit Hermite keys
        if any_trans:
            flags |= 3 << 30
        nodes.append({"flags": flags, "name": bone, "tracks": ids})
    first = len(tracks)
    for v in consts:
        buffers.append(struct.pack("<3d", 0.0, v, 0.0))
        tracks.append({"framesDataBufferId": len(buffers) - 1, "numKeyFrames": 1, "offset": 0.0,
                       "quant": "Const", "scale": 1.0, "step": 0.0})
    for node in nodes:
        node["tracks"] = [t if t >= 0 else first - t - 1 for t in node["tracks"]]
    data = {"chrs": [{"frameDuration": max(n - 1, 1), "name": name, "nodes": nodes, "scaleRule": 0,
                      "sourcePath": "", "tracks": tracks, "wrapMode": 0}],
            "clrs": [], "models": [], "pats": [], "srts": [], "textures": [], "viss": []}
    with tempfile.TemporaryDirectory() as tmp:
        j = Path(tmp) / f"{name}.json"
        j.write_text(json.dumps(data), encoding="utf-8")
        write_buffers(j.with_suffix(".bin"), buffers)
        brres = Path(tmp) / f"{name}.brres"
        r = subprocess.run([str(models.RIISTUDIO), "json-to-brres", str(j), str(brres)],
                           capture_output=True, text=True, errors="replace", creationflags=NO_WINDOW)
        if r.returncode or not brres.exists():
            raise ValueError("RiiStudio couldn't write the animation:\n" + (r.stdout + r.stderr)[-1500:])
        Path(out).parent.mkdir(parents=True, exist_ok=True)
        Path(out).write_bytes(brres.read_bytes())
    return out


def export(ident):
    """files/disc/party_mod/<id>.branm from animations/<id>.blend (again only if the .blend changed)."""
    import models
    out = models.FOLDER / f"{ident}.branm"
    if not blend(ident).exists():
        raise ValueError(f"the animation {ident} has no Blender file ({blend(ident).name})")
    if not out.exists() or out.stat().st_mtime < blend(ident).stat().st_mtime:
        chr0_file(ident, bake(ident), out)
    return out


def new_id(project):
    used = {a.get("id") for a in project.get("mii_anims", [])}
    n = 1
    while f"a{n}" in used:
        n += 1
    return f"a{n}"
