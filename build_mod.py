"""Builds and installs the project's mod (spaces from project.json, textures and board.blend).

The editor uses it (Party Mod Editor.bat). By hand:   python build_mod.py
It needs the Mod SDK (../sdk folder) and your PAL Wii Party disc.
"""
import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
import legacy  # noqa: F401,E402  (renames files and keys from the old Spanish names)
SDK = HERE.parent / "sdk" / "WiiParty-ModSDK-0.2.0"
DOLPHIN_TOOL = Path(os.environ.get("LOCALAPPDATA", "")) / "Wii Party Launcher/tools/dolphin/Dolphin/DolphinTool.exe"

APP_CONFIG = Path(os.environ.get("APPDATA", HERE)) / "party-mod-editor" / "config.json"  # shared with the Rust app
OLD_CONFIG = APP_CONFIG.parent.parent / "casillas-locas" / "config.json"  # old app name
if not APP_CONFIG.exists() and OLD_CONFIG.exists():
    APP_CONFIG.parent.mkdir(parents=True, exist_ok=True)
    APP_CONFIG.write_bytes(OLD_CONFIG.read_bytes())


def disc_id(path):
    """The game code (SUPP01 = European Wii Party) of an ISO, WBFS, RVZ/WIA or CISO."""
    with open(path, "rb") as f:
        header = f.read(0x8100)
    if header[:4] == b"WBFS":
        start = 0x200
    elif header[:3] in (b"RVZ", b"WIA"):
        start = 0x58  # the disc header is copied inside the WIA/RVZ header
    elif header[:4] == b"CISO":
        start = 0x8000
    else:
        start = 0
    return header[start:start + 6].decode("ascii", "replace")


def _read_config():
    return json.loads(APP_CONFIG.read_text(encoding="utf-8")) if APP_CONFIG.exists() else {}


def chosen_disc():
    """The disc the user chose in the app (or in the editor), if it still exists."""
    path = os.environ.get("PARTY_MOD_DISC")
    if not path:
        config = _read_config()
        path = config.get("disc") or config.get("disco")  # "disco": old key
    return path if path and Path(path).is_file() else None


def save_disc(path):
    if disc_id(path) != "SUPP01":
        raise ValueError(f"that disc is {disc_id(path)!r}: it must be European Wii Party (SUPP01)")
    APP_CONFIG.parent.mkdir(parents=True, exist_ok=True)
    config = _read_config()
    config.pop("disco", None)
    config["disc"] = str(path)
    APP_CONFIG.write_text(json.dumps(config, ensure_ascii=False, indent=1), encoding="utf-8")


def disc():
    chosen = chosen_disc()
    if chosen:
        return chosen
    settings = Path(os.environ["APPDATA"]) / "dev.wiiparty.launcher" / "settings.json"
    if not settings.exists():
        sys.exit("I don't know where your Wii Party disc is: choose it in the app (or in Build > Your Wii Party disc).")

    def find(x):
        if isinstance(x, dict):
            x = list(x.values())
        if isinstance(x, list):
            for v in x:
                yield from find(v)
        elif isinstance(x, str) and "(Europe)" in x and Path(x).is_file():
            yield x

    for path in find(json.loads(settings.read_text(encoding="utf-8"))):
        return path
    sys.exit("I can't find your European disc in the launcher settings.")


def original():
    """map.brres.lz (compressed) from the user's disc."""
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run([str(DOLPHIN_TOOL), "extract", "-i", disc(), "-s", "mr001/map.brres.lz",
                        "-o", str(Path(tmp) / "x"), "-q"], check=True)
        return next(Path(tmp).rglob("map.brres.lz")).read_bytes()


BASE = HERE / "base"  # modified map chosen in the editor (if there is none, the disc's map is used)
BASE_MAP = BASE / "map.brres"
BASE_INFO = BASE / "base.json"
DISC_EXTENSIONS = (".iso", ".rvz", ".wbfs", ".ciso", ".gcz", ".wia")


def base_map():
    """(decompressed model, compression type) of the map the mod starts from."""
    if BASE_MAP.exists():
        return BASE_MAP.read_bytes(), json.loads(BASE_INFO.read_text(encoding="utf-8"))["compression"]
    compressed = original()
    return decompress(compressed), compressed[0]


def read_map(path):
    """The decompressed model from a file: map.brres.lz, map.brres or a disc (ISO, RVZ...)."""
    path = Path(path)
    if path.suffix.lower() in DISC_EXTENSIONS:
        with tempfile.TemporaryDirectory() as tmp:
            r = subprocess.run([str(DOLPHIN_TOOL), "extract", "-i", str(path), "-s", "mr001/map.brres.lz",
                                "-o", str(Path(tmp) / "x"), "-q"], capture_output=True,
                               creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            found = next(Path(tmp).rglob("map.brres.lz"), None)
            if r.returncode or not found:
                raise ValueError("I can't find mr001/map.brres.lz on that disc (is it Wii Party?)")
            data = found.read_bytes()
    else:
        data = path.read_bytes()
    if data[:1] and data[0] in (0x10, 0x11):
        try:
            data = decompress(data)
        except Exception:
            raise ValueError("the file looks compressed but it can't be decompressed")
    if data[:4] != b"bres":
        raise ValueError("that file isn't a map (.brres)")
    return data


def decompress(data):
    kind, size, pos = data[0], int.from_bytes(data[1:4], "little"), 4
    if size == 0:
        size, pos = int.from_bytes(data[4:8], "little"), 8
    assert kind in (0x10, 0x11), f"unknown compression {kind:#x}"
    out = bytearray()
    while len(out) < size:
        flags = data[pos]
        pos += 1
        for bit in range(8):
            if len(out) >= size:
                break
            if not flags & (0x80 >> bit):
                out.append(data[pos])
                pos += 1
                continue
            a = data[pos] >> 4
            if kind == 0x10:
                n, e = a + 3, 0
            elif a == 0:
                n, e = ((data[pos] & 0xF) << 4 | data[pos + 1] >> 4) + 0x11, 1
            elif a == 1:
                n, e = ((data[pos] & 0xF) << 12 | data[pos + 1] << 4 | data[pos + 2] >> 4) + 0x111, 2
            else:
                n, e = a + 1, 0
            dist = ((data[pos + e] & 0xF) << 8 | data[pos + e + 1]) + 1
            pos += e + 2
            for _ in range(n):
                out.append(out[-dist])
    return bytes(out)


def compress(raw, kind):
    """LZ10 or LZ11, the same format as the original file."""
    max_length = 18 if kind == 0x10 else 0x1000
    out = bytearray([kind]) + len(raw).to_bytes(3, "little")
    seen = {}
    i, total = 0, len(raw)
    while i < total:
        flag_pos = len(out)
        out.append(0)
        for bit in range(8):
            if i >= total:
                break
            length, dist = 0, 0
            for j in reversed(seen.get(raw[i:i + 3], ())):
                if i - j > 0x1000:
                    break
                n, limit = 0, min(max_length, total - i)
                while n < limit and raw[j + n] == raw[i + n]:
                    n += 1
                if n > length:
                    length, dist = n, i - j
                    if n == limit:
                        break
            step = length if length >= 3 else 1
            for k in range(i, i + step):
                positions = seen.setdefault(raw[k:k + 3], [])
                positions.append(k)
                if len(positions) > 32:
                    del positions[0]
            if length < 3:
                out.append(raw[i])
            else:
                out[flag_pos] |= 0x80 >> bit
                d = dist - 1
                if kind == 0x10:
                    out += bytes([(length - 3) << 4 | d >> 8, d & 0xFF])
                elif length <= 0x10:
                    out += bytes([(length - 1) << 4 | d >> 8, d & 0xFF])
                elif length <= 0x110:
                    n = length - 0x11
                    out += bytes([n >> 4, (n & 0xF) << 4 | d >> 8, d & 0xFF])
                else:
                    n = length - 0x111
                    out += bytes([0x10 | n >> 12, n >> 4 & 0xFF, (n & 0xF) << 4 | d >> 8, d & 0xFF])
            i += step
    return bytes(out)


def slug(text):
    """'Ana' + 'Crazy spaces' -> 'ana.crazy-spaces' (what the wpmod.json id needs)."""
    import re
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-") or "mod"


def mod_spec(project):
    """wpmod.json = the existing one (or wpmod.template.json) + the "Your mod" fields of the project."""
    path = HERE / "wpmod.json"
    if not path.exists():
        path = HERE / "wpmod.template.json"
    spec = json.loads(path.read_text(encoding="utf-8"))
    mod = project.get("mod") or {}
    if mod.get("name"):
        author = mod.get("author") or "anonymous"
        spec["id"] = f"{slug(author)}.{slug(mod['name'])}"
        spec["name"] = {"en": mod["name"], "es": mod["name"]}
        spec["authors"] = [author]
        text = mod.get("description") or mod["name"]
        spec["description"] = {"en": text, "es": text}
    if mod.get("version"):
        spec["version"] = mod["version"]
    return spec


def main():
    base, compression = base_map()
    raw = bytearray(base)
    if BASE_MAP.exists():
        print(f"base map: {json.loads(BASE_INFO.read_text(encoding='utf-8'))['name']}")
    import spaces  # project.json: types, positions and paths
    import new_spaces  # spaces added in the editor

    try:
        project = spaces.load_project()
        raw = bytearray(new_spaces.add(bytes(raw), project))
        if project.get("added"):
            print(f"new spaces: {len(project['added'])}")
        spaces.apply(raw, project)
    except ValueError as e:
        sys.exit(f"Spaces: {e}")

    import textures  # PNGs in textures/edited/

    textures.apply(raw)

    import blender  # pieces reshaped in board.blend, if it exists

    blender.apply(raw)

    new_lz = compress(bytes(raw), compression)
    assert decompress(new_lz) == bytes(raw), "compression failed"
    target = HERE / "files/disc/mr001/map.brres.lz"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(new_lz)
    print(f"map.brres.lz: {len(new_lz)} bytes")

    # New models: their files and, if any is placed, the C++ code that puts them on the board
    import models

    try:
        model_files, code = models.generate(spaces.load_project())
    except ValueError as e:
        sys.exit(f"Models: {e}")

    # Extra events (vines, cliffs, bridges): more C++ code in the same mod
    import events

    try:
        event_code = events.generate(spaces.read(bytes(raw)), spaces.load_project())
    except ValueError as e:
        sys.exit(f"Events: {e}")
    if event_code:
        model_files += event_code.pop("files", [])
        if code:
            code["mr001"]["sources"] += event_code["mr001"]["sources"]
            code["mr001"]["hooks"].update(event_code["mr001"]["hooks"])
        else:
            code = event_code
    # The opening cutscene (Events tab), if it is on
    import intro

    try:
        intro_code = intro.generate(spaces.load_project())
    except ValueError as e:
        sys.exit(f"Opening cutscene: {e}")
    if intro_code:
        if code:
            code["mr001"]["sources"] += intro_code["mr001"]["sources"]
            code["mr001"]["hooks"].update(intro_code["mr001"]["hooks"])
        else:
            code = intro_code
    # The board's music (Build tab), if another song was chosen
    import music

    try:
        music_code = music.generate(spaces.load_project())
    except ValueError as e:
        sys.exit(f"Music: {e}")
    if music_code:
        if code:
            code["mr001"]["sources"] += music_code["mr001"]["sources"]
            code["mr001"]["hooks"].update(music_code["mr001"]["hooks"])
        else:
            code = music_code
    spec = mod_spec(spaces.load_project())
    spec["patches"] = [{"type": "files", "files": [
        {"disc": "/mr001/map.brres.lz", "file": "disc/mr001/map.brres.lz"}] + model_files}]
    spec.pop("code", None)
    if code:
        spec["code"] = code
        print(f"placed models: {len(spaces.load_project().get('placed', []))}")
    (HERE / "wpmod.json").write_text(json.dumps(spec, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    # Package with the SDK (it compiles the code, if there is any)
    sys.path.insert(0, str(SDK))
    import wpmod

    tables = wpmod.setup()
    report = wpmod.wpcheck.Report()
    wpmod.spec_checks(HERE, spec, report)
    if code and not report.errors:
        wpmod.ensure_compiler()
    if report.errors:
        sys.exit(wpmod.show(report, "wpmod.json"))
    package = wpmod.build(HERE, False, None)
    if wpmod.show(wpmod.check_built(package, tables, None, report), package.name):
        sys.exit(1)
    install(package)


def install(package):
    """PartyLauncher uses its own copy of the mod: without this, changes don't reach the game.
    It opens the launcher with the package, like the SDK's play.py does."""
    if os.environ.get("PARTY_MOD_NO_INSTALL"):
        print("(not installed)")
        return
    tasks = subprocess.run(["tasklist", "/fi", "imagename eq wp-launcher.exe"],
                           capture_output=True, text=True, errors="replace").stdout
    if "wp-launcher.exe" in tasks:
        sys.exit("\nNOT INSTALLED: close PartyLauncher and run this again.")
    launcher = Path(os.environ["LOCALAPPDATA"]) / "Wii Party Launcher/wp-launcher.exe"
    log = Path(os.environ["APPDATA"]) / "dev.wiiparty.launcher/play.log"
    since = time.time() - 1
    subprocess.Popen([str(launcher), "--log", str(package)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                     creationflags=subprocess.DETACHED_PROCESS)
    for _ in range(300):
        if log.is_file() and log.stat().st_mtime >= since:
            print("PartyLauncher:", log.read_text(encoding="utf-8", errors="replace").strip())
            return
        time.sleep(0.1)
    print("PartyLauncher didn't confirm the installation.")


if __name__ == "__main__":
    main()
