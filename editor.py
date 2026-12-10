"""Party Mod Editor: local server + window (Edge in app mode). "Party Mod Editor.bat" opens it."""
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import traceback
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.dont_write_bytecode = True
CACHE = HERE / "cache"
CACHE.mkdir(exist_ok=True)
LOG = CACHE / "editor.log"
if sys.stdout is None:  # pythonw: no console
    sys.stdout = sys.stderr = open(LOG, "a", encoding="utf-8", buffering=1)

import legacy  # noqa: F401,E402  (renames files and keys from the old Spanish names)
import blender  # noqa: E402
import build_mod  # noqa: E402
import anims  # noqa: E402
import custom_events  # noqa: E402
import sounds  # noqa: E402
import share  # noqa: E402
import intro  # noqa: E402
import music  # noqa: E402
import events  # noqa: E402
import geometry  # noqa: E402
import models  # noqa: E402
import new_spaces  # noqa: E402
import spaces  # noqa: E402
import textures  # noqa: E402
from PIL import Image  # noqa: E402

PORT = int(os.environ.get("PARTY_MOD_PORT", 8765))  # (another port: for tests next to the real editor)
DOCS_URL = "https://chamorro2.github.io/party-mod-editor/"  # the guide (GitHub Pages, from docs/)
VERSION = "0.2.1"
# sky, clouds, inside of the volcano and the space pieces (those are drawn separately)
HIDDEN = {"m001_02", "m001_05", "m001_06", "m001_10", "m001_41", "m001_42", "m001_77", "m001_78"}
last_heartbeat = time.time()
goodbye = 0.0  # when the window said it is closing
building = threading.Lock()


def original():
    """The model the mod starts from: the chosen modified map (base/) or the disc's one (copy in cache/)."""
    if build_mod.BASE_MAP.exists():
        return build_mod.BASE_MAP.read_bytes()
    copy = CACHE / "map.brres"
    if not copy.exists():
        copy.write_bytes(build_mod.decompress(build_mod.original()))
    return copy.read_bytes()


def base_stamp():
    return build_mod.BASE_MAP.stat().st_mtime_ns if build_mod.BASE_MAP.exists() else 0


RAW = original()
STAMP = base_stamp()
if not textures.ORIGINAL.exists():
    textures.export(RAW)
textures.EDITED.mkdir(parents=True, exist_ok=True)
TEXTURES = textures.table(RAW)


def refresh():
    """If the base map changed (another program, e.g. the AI), read it again."""
    global RAW, STAMP, TEXTURES
    if base_stamp() != STAMP:
        RAW, STAMP = original(), base_stamp()
        TEXTURES = textures.table(RAW)


def base_info():
    if not build_mod.BASE_MAP.exists():
        return None
    return json.loads(build_mod.BASE_INFO.read_text(encoding="utf-8"))


def disc_info():
    try:
        path = build_mod.disc()
    except SystemExit:
        return None
    return {"name": Path(path).name, "path": path, "chosen": build_mod.chosen_disc() is not None}


def pick_file(title, filetypes, initialdir=None):
    """Opens the Windows file dialog. Returns the path, or "" if cancelled."""
    import tkinter
    from tkinter import filedialog

    root = tkinter.Tk()
    root.withdraw()
    root.attributes("-topmost", True)
    path = filedialog.askopenfilename(parent=root, title=title, filetypes=filetypes, initialdir=initialdir)
    root.destroy()
    return path


def save_file(title, filetypes, name):
    """Opens the Windows "save as" dialog. Returns the path, or "" if cancelled."""
    import tkinter
    from tkinter import filedialog

    root = tkinter.Tk()
    root.withdraw()
    root.attributes("-topmost", True)
    path = filedialog.asksaveasfilename(parent=root, title=title, filetypes=filetypes, initialfile=name,
                                        defaultextension=filetypes[0][1][1:])
    root.destroy()
    return path


def share_request(what, data):
    """Saves or loads an event (.pmevent) or the whole board (.pmboard) with the Windows dialogs."""
    import re as _re
    project = spaces.load_project()
    if what == "event/export":
        e = next((x for x in project.get("custom_events", []) if x.get("id") == data.get("id")), None)
        if e is None:
            raise ValueError("that event doesn't exist")
        name = _re.sub(r'[<>:"/\\|?*]', "_", e.get("name") or e["id"]).strip() or e["id"]
        path = save_file("Save the event", [("Party Mod Editor events", "*.pmevent")], f"{name}.pmevent")
        return share.export_event(e["id"], path) if path else {"cancelled": True}
    if what == "event/import":
        path = pick_file("Choose an event", [("Party Mod Editor events", "*.pmevent"), ("All files", "*.*")])
        return share.import_event(path) if path else {"cancelled": True}
    if what == "board/export":
        name = _re.sub(r'[<>:"/\\|?*]', "_", (project.get("mod") or {}).get("name") or "my-board").strip()
        path = save_file("Save your board", [("Party Mod Editor boards", "*.pmboard")], f"{name}.pmboard")
        return share.export_board(path) if path else {"cancelled": True}
    if what == "board/import":
        path = pick_file("Choose a board", [("Party Mod Editor boards", "*.pmboard"), ("All files", "*.*")])
        return share.import_board(path) if path else {"cancelled": True}
    raise ValueError("unknown request")


def choose_disc():
    path = pick_file("Choose your Wii Party disc (European, SUPP01)",
                     [("Wii discs", "*.iso *.rvz *.wbfs *.wia *.ciso"), ("All files", "*.*")])
    if not path:
        return {"cancelled": True}
    build_mod.save_disc(path)
    return {"ok": True, "disc": disc_info()}


def problems_with(raw):
    """What in the current project doesn't fit another map (empty if everything fits)."""
    res = []
    board_spaces = spaces.read(raw)
    if not board_spaces:
        raise ValueError("that map has no spaces: it isn't the island board (mr001)")
    project = spaces.load_project()
    try:
        board = bytearray(new_spaces.add(raw, project))
        spaces.apply(board, project, log=lambda *_: None)
        events.check(spaces.read(bytes(board)), project.get("vines", []),
                     project.get("cliffs", []), project.get("bridges", []), project.get("event_spaces", []))
    except (ValueError, KeyError, IndexError) as e:
        res.append(f"Your space changes don't fit that map ({e}).")
    texture_table = textures.table(raw)
    wrong = []
    for png in textures.EDITED.glob("*.png"):
        if png.stem not in texture_table or Image.open(png).size != tuple(texture_table[png.stem][1:3]):
            wrong.append(png.stem)
    if wrong:
        res.append(f"Changed textures that don't exist with the same size in that map: {', '.join(sorted(wrong))}.")
    if blender.BLEND.exists():
        res.append("board.blend (Blender) was made with the other map: using it would undo the shapes of the new map.")
    return res


pending = {}  # the chosen map, waiting for the user to confirm


def choose_base():
    """Opens the Windows dialog to choose the modified map and checks whether it fits the project."""
    path = pick_file("Choose the modified map (map.brres.lz, map.brres or an ISO/RVZ disc)",
                     [("Maps and discs", "*.lz *.brres *.iso *.rvz *.wbfs *.ciso *.gcz *.wia"), ("All files", "*.*")])
    if not path:
        return {"cancelled": True}
    return prepare_base(path)


def prepare_base(path):
    raw = build_mod.read_map(path)
    pending.clear()
    pending.update(raw=raw, name=Path(path).name, source=str(path))
    problems = problems_with(raw)
    if problems:
        return {"problems": problems, "name": Path(path).name}
    return use_base(False)


def remove_base():
    pending.clear()
    pending.update(raw=None, name="original")
    problems = problems_with(build_mod.decompress(build_mod.original()))
    if problems:
        return {"problems": problems, "name": "the original map"}
    return use_base(False)


def use_base(set_aside):
    """Switches the base map to the pending one. With set_aside=True it backs up what doesn't fit and removes it."""
    global RAW, STAMP, TEXTURES
    if not pending:
        raise ValueError("no map has been chosen")
    raw = pending["raw"]
    if set_aside:
        new_raw = raw if raw is not None else build_mod.decompress(build_mod.original())
        problems = problems_with(new_raw)
        stamp = time.strftime("%Y%m%d-%H%M%S")
        project = spaces.load_project()
        if any(p.startswith("Your space changes") for p in problems):
            spaces.PROJECT.with_name(f"project.backup-{stamp}.json").write_text(
                json.dumps(project, indent=1, ensure_ascii=False), encoding="utf-8")
            for k in ("spaces", "links", "added", "vines", "cliffs", "bridges", "event_spaces"):
                project.pop(k, None)
            spaces.PROJECT.write_text(json.dumps(project, indent=1, ensure_ascii=False), encoding="utf-8")
        texture_table = textures.table(new_raw)
        for png in list(textures.EDITED.glob("*.png")):
            if png.stem not in texture_table or Image.open(png).size != tuple(texture_table[png.stem][1:3]):
                backup = textures.EDITED.parent / f"edited-backup-{stamp}"
                backup.mkdir(exist_ok=True)
                png.rename(backup / png.name)
        if blender.BLEND.exists():
            blender.BLEND.rename(blender.BLEND.with_name(f"board.backup-{stamp}.blend"))
    if raw is None:
        if build_mod.BASE.exists():
            build_mod.BASE_MAP.unlink(missing_ok=True)
            build_mod.BASE_INFO.unlink(missing_ok=True)
    else:
        build_mod.BASE.mkdir(exist_ok=True)
        build_mod.BASE_INFO.write_text(json.dumps({
            "name": pending["name"], "source": pending["source"], "date": time.strftime("%Y-%m-%d %H:%M"),
            "compression": build_mod.original()[0]}, ensure_ascii=False, indent=1), encoding="utf-8")
        build_mod.BASE_MAP.write_bytes(raw)
    pending.clear()
    # everything that came from the previous map is extracted again
    (CACHE / "scene.json").unlink(missing_ok=True)
    shutil.rmtree(textures.ORIGINAL, ignore_errors=True)
    RAW, STAMP = original(), base_stamp()
    textures.export(RAW)
    TEXTURES = textures.table(RAW)
    return {"ok": True, "base": base_info()}


def scene():
    """Triangles of the board grouped by texture, in game coordinates."""
    path = CACHE / "scene.json"
    if path.exists():
        return path.read_bytes()
    groups = {}
    for p in geometry.pieces(RAW)[0]:
        if p["model"] in HIDDEN:
            continue
        m = p["matrix"]
        world = [[m[0] * x + m[1] * y + m[2] * z + m[3], m[4] * x + m[5] * y + m[6] * z + m[7],
                  m[8] * x + m[9] * y + m[10] * z + m[11]] for x, y, z in p["verts"]]
        for part in p["parts"]:
            tex = next((t for t in part["textures"] if t.startswith("mr001_t") and not t.startswith(("mr001_t3", "mr001_t004"))),
                       "mr001_t000")  # (only lights: water)
            g = groups.setdefault(tex, {"tex": tex, "pos": [], "uv": []})
            for tri in part["faces"]:
                for v, u in tri:
                    g["pos"] += [round(c, 1) for c in world[v]]
                    uv = part["uv"][u] if part["uv"] and u is not None else (0, 0)
                    g["uv"] += [round(uv[0], 4), round(uv[1] if len(uv) > 1 else 0, 4)]
    data = json.dumps(list(groups.values()), separators=(",", ":")).encode()
    path.write_bytes(data)
    return data


def space_shapes():
    """The shape of each space (in its own coordinates, not moved) to draw it like in the game."""
    board = new_spaces.add(RAW, spaces.load_project())
    res = {}
    for p in geometry.pieces(board)[0]:
        if p["model"] not in ("m001_77", "m001_78") or not all(q["uv"] for q in p["parts"]):
            continue  # the tmsh ones (path) have no drawing
        m = p["matrix"]
        pos, uv = [], []
        for part in p["parts"]:
            for tri in part["faces"]:
                for v, u in tri:
                    pos += [round(c, 2) for c in p["verts"][v]]
                    t = part["uv"][u] if part["uv"] and u is not None else (0, 0)
                    uv += [round(t[0], 4), round(t[1] if len(t) > 1 else 0, 4)]
        # rotation of the bone (without the position: the editor puts the space wherever it is now)
        res[p["bone"]] = {"rotation": [m[0], m[1], m[2], m[4], m[5], m[6], m[8], m[9], m[10]], "pos": pos, "uv": uv}
    return res


SPACE_TEXTURES = CACHE / "space_textures"


def space_texture(name):
    """The pictures of the space types (mr001_t500..t514, loose files on the disc), as PNG."""
    png = SPACE_TEXTURES / f"{name}.png"
    if not png.exists():
        SPACE_TEXTURES.mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory() as tmp:
            subprocess.run([str(build_mod.DOLPHIN_TOOL), "extract", "-i", build_mod.disc(), "-s", "mr001/pictures",
                            "-o", tmp, "-q"], check=True, creationflags=subprocess.CREATE_NO_WINDOW)
            for lz in Path(tmp).rglob("mr001_t5*.brtex.lz"):
                data = build_mod.decompress(lz.read_bytes())
                for n, (start, w, h, f, _) in textures.table(data).items():
                    img = textures.decode(data[start:start + textures.size(w, h, f)], w, h, f)
                    img.save(SPACE_TEXTURES / f"{n}.png")
    return png.read_bytes()


def change_stamp():
    """Mark of the last time project.json was saved (by the editor or by the AI over MCP)."""
    try:
        return str(spaces.PROJECT.stat().st_mtime_ns)
    except FileNotFoundError:
        return ""


def state():
    project = spaces.load_project()
    for k in ("vines", "cliffs", "bridges", "custom_events", "event_spaces", "mii_anims", "obj_anims"):
        project.setdefault(k, [])
    board = new_spaces.add(RAW, project)
    board_spaces = spaces.public(spaces.read(board))
    added, copyable = {nv["name"] for nv in project.get("added", [])}, new_spaces.copyable(board)
    for c in board_spaces:
        c["new"], c["copyable"] = c["name"] in added, c["name"] in copyable and bool(c["options"])
    return {
        "spaces": board_spaces,
        "change": change_stamp(),
        "base": base_info(),
        "disc": disc_info(),
        "max_new_spaces": new_spaces.MAX_NEW,
        "type_names": spaces.TYPE_NAMES,
        "project": project,
        "textures": [{"name": n, "width": t[1], "height": t[2], "edited": (textures.EDITED / f"{n}.png").exists()}
                     for n, t in sorted(TEXTURES.items())],
        "blender": blender.BLEND.exists(),
        "max_models": models.MAX_PLACED,
        "vine": {"max": events.MAX_VINES, "distance": events.DISTANCE, "height": events.HEIGHT,
                 "steps": events.FREE_STEPS},
        "cliff": {"max": events.MAX_CLIFFS, "steps": events.CLIFF_STEPS},
        "bridge": {"max": events.MAX_BRIDGES, "span": events.SPAN, "before": events.BEFORE, "after": events.AFTER},
        "custom": {"max": custom_events.MAX_PLACED, "max_models": custom_events.MAX_MODELS,
                   "max_steps": custom_events.MAX_STEPS, "ball": custom_events.BUILTIN_BALL,
                   "telops": list(custom_events.TELOPS), "dice": list(custom_events.DICE),
                   "motions": list(custom_events.MOTIONS), "preset": custom_events.BALL_PRESET, "presets": custom_events.PRESETS,
                   "model_anims": list(custom_events.MODEL_ANIMS), "max_anims": anims.MAX_ANIMS,
                   "effects": list(custom_events.EFFECTS), "effect_at": list(custom_events.EFFECT_AT),
                   "cameras": list(custom_events.CAMERA), "sounds": sounds.labels(),
                   "accessory_defaults": models.ACCESSORY_DEFAULTS,
                   "songs": music.songs(), "music_original": music.ORIGINAL,
                   "anim_files": [a["id"] for a in project.get("mii_anims", []) if anims.blend(a["id"]).exists()]},
    }


def save_project_file(project):
    spaces.PROJECT.write_text(json.dumps(project, indent=1, ensure_ascii=False), encoding="utf-8")


def import_model(path=None):
    """Converts a .fbx (chosen in the Windows dialog if no path is given) and adds it to the project."""
    if path is None:
        path = pick_file("Choose the model exported from Blender", [("FBX models", "*.fbx"), ("All files", "*.*")],
                         initialdir=str(HERE / "models"))
    elif not Path(path).is_file():
        raise ValueError(f"I can't find {path}")
    if not path:
        return {"cancelled": True}
    project = spaces.load_project()
    used = project.setdefault("models", {})
    base = ident = models.identifier(path)
    n = 2
    while ident in used and used[ident].get("source") != path:
        ident, n = f"{base}{n}", n + 1
    models.convert(path, ident)
    used[ident] = {"source": path}
    save_project_file(project)
    return {"id": ident, "project": project}


def delete_model(ident):
    project = spaces.load_project()
    project.get("models", {}).pop(ident, None)
    project["placed"] = [c for c in project.get("placed", []) if c.get("model") != ident]
    project["accessories"] = [a for a in project.get("accessories", []) if a.get("model") != ident]
    for e in project.get("custom_events", []):  # events that used it: without a model now
        if e.get("model") == ident:
            e["model"] = ""
            e["steps"] = [s for s in e.get("steps", []) if s.get("type") not in ("hop", "model_anim")]
    (models.FOLDER / f"{ident}.brres").unlink(missing_ok=True)
    save_project_file(project)
    return {"project": project}


def new_anim(data):
    """A new Mii animation: its .blend (the skeleton, maybe a game animation to start from), opened in Blender."""
    project = spaces.load_project()
    items = project.setdefault("mii_anims", [])
    if len(items) >= anims.MAX_ANIMS:
        raise ValueError(f"{anims.MAX_ANIMS} Mii animations at most")
    ident = anims.new_id(project)
    start = data.get("start") or None
    if start and start not in custom_events.MOTIONS:
        raise ValueError("unknown animation to start from")
    anims.create(ident, start)
    items.append({"id": ident, "name": (data.get("name") or ident).strip()[:40]})
    save_project_file(project)
    anims.open_blend(ident)
    return {"id": ident, "project": project}


def model_source(project, ident):
    """The .fbx of a model of the project (or of the built-in ball)."""
    if ident == custom_events.BUILTIN_BALL:
        return HERE / "models" / "ball" / "ball.fbx"
    source = project.get("models", {}).get(ident, {}).get("source")
    if not source:
        raise ValueError("this model has no .fbx file: import it again")
    return Path(source)


def new_model_anim(data):
    """A new model animation: a .blend with the model, opened in Blender to animate it in Object Mode."""
    project = spaces.load_project()
    items = project.setdefault("obj_anims", [])
    if len(items) >= anims.MAX_ANIMS:
        raise ValueError(f"{anims.MAX_ANIMS} model animations at most")
    model = data.get("model") or ""
    if model != custom_events.BUILTIN_BALL and model not in project.get("models", {}):
        raise ValueError("choose a model")
    ident = anims.new_model_id(project)
    anims.create_model(ident, model_source(project, model))
    items.append({"id": ident, "name": (data.get("name") or ident).strip()[:40], "model": model})
    save_project_file(project)
    anims.open_blend(ident)
    return {"id": ident, "project": project}


def delete_anim(ident):
    """Removes a Mii animation from the project (its .blend goes to animations/deleted, it isn't erased)."""
    project = spaces.load_project()
    project["mii_anims"] = [a for a in project.get("mii_anims", []) if a.get("id") != ident]
    project["obj_anims"] = [a for a in project.get("obj_anims", []) if a.get("id") != ident]
    for e in project.get("custom_events", []):  # steps that played it: back to a game animation
        for st in e.get("steps", []):
            if st.get("type") == "motion" and st.get("motion") == "custom:" + ident:
                st["motion"] = "cheer"
            if st.get("type") == "model_anim" and st.get("anim") == "custom:" + ident:
                st["anim"] = "spin"
    source = anims.blend(ident)
    if source.exists():
        trash = anims.FOLDER / "deleted"
        trash.mkdir(exist_ok=True)
        source.replace(trash / f"{ident}-{time.strftime('%Y%m%d-%H%M%S')}.blend")
    (models.FOLDER / f"{ident}.branm").unlink(missing_ok=True)
    save_project_file(project)
    return {"project": project}


def save_project(project):
    board = bytearray(new_spaces.add(RAW, project))
    spaces.apply(board, project, log=lambda *_: None)  # checks before saving
    events.check(spaces.read(bytes(board)), project.get("vines", []),
                 project.get("cliffs", []), project.get("bridges", []), project.get("event_spaces", []))
    custom_events.check(project)
    music.check(project)
    if len((project.get("intro") or {}).get("shots", [])) > intro.MAX_SHOTS:
        raise ValueError(f"the opening cutscene has {intro.MAX_SHOTS} shots at most")
    if len(project.get("placed", [])) > models.MAX_PLACED:
        raise ValueError(f"{models.MAX_PLACED} placed models at most")
    if len(project.get("accessories", [])) > models.MAX_ACCESSORIES:
        raise ValueError(f"{models.MAX_ACCESSORIES} accessories at most")
    save_project_file(project)


def review():
    """What would stop the mod from being built (errors) or may not be what you want (warnings), without
    building it: the checklist of the Build tab."""
    project = spaces.load_project()
    out = []

    def attempt(check):
        try:
            check()
        except ValueError as e:
            out.append({"kind": "error", "text": str(e)})

    board = bytearray(new_spaces.add(RAW, project))
    attempt(lambda: spaces.apply(board, project, log=lambda *_: None))
    final = spaces.read(bytes(board))
    attempt(lambda: events.check(final, project.get("vines", []), project.get("cliffs", []),
                                 project.get("bridges", []), project.get("event_spaces", [])))
    attempt(lambda: custom_events.check(project, build=True))
    attempt(lambda: intro.check(project))
    attempt(lambda: models.check(project, build=False))
    attempt(lambda: music.check(project))
    try:
        out += [{"kind": "warning", "text": w} for w in events.warnings(final, project)]
    except (ValueError, KeyError):
        pass  # (already an error above)
    return {"problems": out}


LAUNCHER_DATA = Path(os.environ.get("APPDATA", "")) / "dev.wiiparty.launcher"


def setup_check():
    """What the editor needs, for the first-start checklist (required ones first)."""
    def blender_found():
        try:
            return Path(blender.blender_exe()).exists()
        except SystemExit:
            return False
    try:
        import PIL  # noqa: F401
        pillow = True
    except ImportError:
        pillow = False
    launcher = Path(os.environ.get("LOCALAPPDATA", "")) / "Wii Party Launcher" / "wp-launcher.exe"
    return {"version": VERSION, "items": [
        {"id": "disc", "required": True, "ok": True},
        {"id": "pillow", "required": True, "ok": pillow},
        {"id": "launcher", "required": True, "ok": launcher.exists() and build_mod.DOLPHIN_TOOL.exists(),
         "link": "https://github.com/prstance/wp-launcher"},
        {"id": "sdk", "required": True, "ok": (build_mod.SDK / "wpmod.py").exists(), "where": str(build_mod.SDK),
         "link": "https://prstance.github.io/wp-mod-sdk/"},
        {"id": "riistudio", "required": False, "ok": models.RIISTUDIO.exists(), "where": str(models.RIISTUDIO),
         "link": "https://github.com/riidefi/RiiStudio/releases"},
        {"id": "blender", "required": False, "ok": blender_found(), "link": "https://www.blender.org/download/"},
    ]}
game_log = {"pos": 0}


def launcher_running():
    tasks = subprocess.run(["tasklist", "/fi", "imagename eq wp-launcher.exe"], capture_output=True, text=True,
                           errors="replace", creationflags=subprocess.CREATE_NO_WINDOW).stdout
    return "wp-launcher.exe" in tasks


def close_launcher():
    """Closes PartyLauncher and the game it started (/t: its child processes too)."""
    subprocess.run(["taskkill", "/im", "wp-launcher.exe", "/t", "/f"], capture_output=True,
                   creationflags=subprocess.CREATE_NO_WINDOW)
    for _ in range(50):
        if not launcher_running():
            time.sleep(0.5)  # let it let go of its files
            return
        time.sleep(0.1)


def dolphin_dir():
    """The Dolphin user folder the launcher plays with (its own, or the one chosen in its settings)."""
    try:
        chosen = json.loads((LAUNCHER_DATA / "settings.json").read_text(encoding="utf-8")).get("dolphinUser")
    except (OSError, ValueError):
        chosen = None
    return Path(chosen) if chosen else LAUNCHER_DATA / "dolphin"


def _logger_ini():
    import configparser
    ini = configparser.ConfigParser(interpolation=None)
    ini.optionxform = str
    path = dolphin_dir() / "Config" / "Logger.ini"
    try:
        ini.read(path, encoding="utf-8")
    except (OSError, configparser.Error):
        pass
    return ini, path


def game_log_on():
    ini, _ = _logger_ini()
    return (ini.get("Options", "WriteToFile", fallback="False") == "True"
            and ini.get("Logs", "OSREPORT", fallback="False") == "True")


def set_game_log(on):
    """Asks Dolphin to save the game's messages (OSReport) in Logs/dolphin.log. Only when the user ticks it."""
    if launcher_running():
        raise ValueError("Close PartyLauncher first.")
    ini, path = _logger_ini()
    for section, key in (("Options", "WriteToFile"), ("Logs", "OSREPORT")):
        if not ini.has_section(section):
            ini.add_section(section)
        ini.set(section, key, "True" if on else "False")
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        ini.write(f, space_around_delimiters=True)
    return {"on": game_log_on()}


def read_game_log(start=False):
    """The game's new messages since the last call (Dolphin may empty the log when a game starts)."""
    path = dolphin_dir() / "Logs" / "dolphin.log"
    size = path.stat().st_size if path.is_file() else 0
    if start:
        game_log["pos"] = size
        return []
    if size < game_log["pos"]:
        game_log["pos"] = 0
    if size == game_log["pos"]:
        return []
    with open(path, "rb") as f:
        f.seek(game_log["pos"])
        chunk = f.read(size - game_log["pos"])
    end = chunk.rfind(b"\n") + 1
    game_log["pos"] += end
    lines = []
    for raw in chunk[:end].decode("utf-8", errors="replace").splitlines():
        at = raw.find("[OSREPORT")
        if at >= 0:
            colon = raw.find(": ", at)
            lines.append(raw[colon + 2:] if colon >= 0 else raw)
    return lines[-200:]


def build(data=None):
    data = data or {}
    if launcher_running():
        if not data.get("close"):
            return {"ok": False, "running": True, "output": ""}
        close_launcher()
    if data.get("play"):
        if not game_log_on():
            set_game_log(True)  # "Test in the game" shows the game's messages: Dolphin must save them
        read_game_log(start=True)
    with building:
        r = subprocess.run([sys.executable.replace("pythonw", "python"), "-B", str(HERE / "build_mod.py")],
                           cwd=HERE, capture_output=True, text=True, errors="replace",
                           creationflags=subprocess.CREATE_NO_WINDOW)
    output = "\n".join(l for l in (r.stdout + r.stderr).splitlines() if not l.startswith("warning:"))
    return {"ok": r.returncode == 0 and "installed" in output, "output": output}


class Request(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def reply(self, body, content_type="application/json", status=200):
        if isinstance(body, (dict, list)):
            body = json.dumps(body, ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def body(self):
        return self.rfile.read(int(self.headers.get("Content-Length", 0)))

    def handle_request(self, method):
        global last_heartbeat, goodbye
        url = urlparse(self.path)
        path = unquote(url.path)
        try:
            refresh()
            if method == "GET" and path == "/":
                return self.reply((HERE / "app" / "index.html").read_bytes(), "text/html; charset=utf-8")
            if method == "GET" and path == "/i18n.js":
                return self.reply((HERE / "app" / "i18n.js").read_bytes(), "text/javascript; charset=utf-8")
            if method == "GET" and path == "/api/state":
                return self.reply(state())
            if method == "GET" and path == "/api/scene":
                return self.reply(scene())
            if method == "GET" and path.startswith("/tex/"):
                name = Path(path).stem
                if name not in TEXTURES:
                    return self.reply({"error": "not found"}, status=404)
                png = textures.EDITED / f"{name}.png"
                if "original" in self.path or not png.exists():
                    png = textures.ORIGINAL / f"{name}.png"
                return self.reply(png.read_bytes(), "image/png")
            if method == "POST" and path == "/api/heartbeat":
                last_heartbeat = time.time()
                return self.reply({})
            if method == "POST" and path == "/api/bye":
                goodbye = time.time() + 0.001
                return self.reply({})
            if method == "GET" and path == "/api/space-shapes":
                return self.reply(space_shapes())
            if method == "GET" and path.startswith("/tex-space/"):
                name = Path(path).stem
                if name not in {f"mr001_t{i}" for i in range(500, 515)}:
                    return self.reply({"error": "not found"}, status=404)
                return self.reply(space_texture(name), "image/png")
            if method == "GET" and path == "/api/change":
                return self.reply({"change": change_stamp()})
            if method == "POST" and path == "/api/project":
                base = parse_qs(url.query, keep_blank_values=True).get("base", [None])[0]
                if base is not None and base != change_stamp():  # someone (the AI) changed it in the meantime
                    return self.reply({"ok": False, "conflict": True,
                                       "error": "the project was changed from outside (AI)"})
                save_project(json.loads(self.body()))
                return self.reply({"ok": True, "change": change_stamp()})
            if path.startswith("/api/texture/"):
                name = path.rsplit("/", 1)[1]
                if name not in TEXTURES:
                    return self.reply({"error": "not found"}, status=404)
                target = textures.EDITED / f"{name}.png"
                if method == "DELETE":
                    target.unlink(missing_ok=True)
                    return self.reply({"ok": True})
                img = Image.open(io.BytesIO(self.body())).convert("RGBA")
                img.resize(TEXTURES[name][1:3], Image.LANCZOS).save(target)
                return self.reply({"ok": True})
            if method == "POST" and path in ("/api/space/new", "/api/space/delete"):
                data = json.loads(self.body())
                project = data["project"]
                if path.endswith("new"):
                    name = new_spaces.create(RAW, project, data["space"])
                else:
                    name = None
                    new_spaces.delete(RAW, project, data["space"])
                    for k in ("vines", "cliffs", "bridges", "event_spaces"):
                        project[k] = [l for l in project.get(k, []) if l["space"] != data["space"]]
                save_project(project)
                return self.reply({"ok": True, "name": name})
            if method == "POST" and path == "/api/anim/new":
                data = json.loads(self.body())
                return self.reply(new_model_anim(data) if data.get("kind") == "model" else new_anim(data))
            if method == "POST" and path in ("/api/anim/open", "/api/anim/delete"):
                ident = json.loads(self.body()).get("id", "")
                current = spaces.load_project()
                if ident not in {a.get("id") for a in current.get("mii_anims", []) + current.get("obj_anims", [])}:
                    return self.reply({"error": "not found"}, status=404)
                if path.endswith("delete"):
                    return self.reply(delete_anim(ident))
                if not anims.blend(ident).exists():
                    return self.reply({"error": "its Blender file is missing"}, status=400)
                anims.open_blend(ident)
                return self.reply({"ok": True})
            if method == "POST" and path == "/api/model/import":
                return self.reply(import_model())
            if path.startswith("/api/model/"):
                ident = path.rsplit("/", 1)[1]
                if ident == custom_events.BUILTIN_BALL and method == "GET":
                    custom_events.model_file(ident)
                    return self.reply(models.preview(ident))
                if ident not in spaces.load_project().get("models", {}):
                    return self.reply({"error": "not found"}, status=404)
                if method == "DELETE":
                    return self.reply(delete_model(ident))
                return self.reply(models.preview(ident))
            if method == "POST" and path == "/api/disc/choose":
                return self.reply(choose_disc())
            if method == "POST" and path == "/api/base/choose":
                return self.reply(choose_base())
            if method == "POST" and path == "/api/base/remove":
                return self.reply(remove_base())
            if method == "POST" and path == "/api/base/use":  # confirmed: set aside what doesn't fit
                return self.reply(use_base(True))
            if method == "POST" and path == "/api/build":
                return self.reply(build(json.loads(self.body() or b"{}")))
            if method == "GET" and path.startswith("/music/") and path.endswith(".wav"):
                return self.reply(music.preview(path[7:-4]).read_bytes(), "audio/wav")
            if method == "GET" and path.startswith("/sound/") and path.endswith(".wav"):
                return self.reply(sounds.preview(path[7:-4]).read_bytes(), "audio/wav")
            if method == "POST" and path.startswith("/api/share/"):
                return self.reply(share_request(path[11:], json.loads(self.body() or b"{}")))
            if method == "POST" and path == "/api/picture":  # the board picture (PNG made by the page)
                import re as _re
                name = _re.sub(r'[<>:"/\\|?*]', "_", (spaces.load_project().get("mod") or {}).get("name") or "my-board").strip()
                target = save_file("Save the board picture", [("PNG pictures", "*.png")], f"{name}.png")
                if not target:
                    return self.reply({"cancelled": True})
                Path(target).write_bytes(self.body())
                return self.reply({"ok": True, "path": target})
            if method == "POST" and path == "/api/help":  # a page of the guide, in the system's browser
                import re as _re
                page = str(json.loads(self.body() or b"{}").get("page", ""))
                if not _re.fullmatch(r"(es|en)/[a-z-]*", page):
                    return self.reply({"error": "not found"}, status=404)
                webbrowser.open(DOCS_URL + page)
                return self.reply({"ok": True})
            if method == "GET" and path == "/api/review":
                return self.reply(review())
            if method == "GET" and path == "/api/setup":
                return self.reply(setup_check())
            if method == "GET" and path == "/api/game-log":
                return self.reply({"lines": read_game_log(), "on": game_log_on(), "running": launcher_running()})
            return self.reply({"error": "not found"}, status=404)
        except ValueError as e:
            return self.reply({"error": str(e)}, status=400)
        except Exception as e:
            traceback.print_exc()
            return self.reply({"error": f"{type(e).__name__}: {e}"}, status=500)

    def do_GET(self):
        self.handle_request("GET")

    def do_POST(self):
        self.handle_request("POST")

    def do_DELETE(self):
        self.handle_request("DELETE")


def open_window():
    url = f"http://127.0.0.1:{PORT}/"
    for edge in (Path(os.environ.get("ProgramFiles(x86)", "")) / "Microsoft/Edge/Application/msedge.exe",
                 Path(os.environ.get("ProgramFiles", "")) / "Microsoft/Edge/Application/msedge.exe"):
        if edge.exists():
            subprocess.Popen([str(edge), f"--app={url}", "--window-size=1400,900",
                              f"--user-data-dir={CACHE / 'window'}"])
            return
    webbrowser.open(url)


def watch(server):
    """Shuts down by itself when the window has been closed for a while.

    When the window closes, /api/bye arrives and the server stops after 15 s (unless it comes back). If it
    doesn't arrive, it waits 10 minutes without heartbeats: Windows delays them up to a minute for
    background windows.
    """
    while True:
        time.sleep(5)
        wait = 15 if goodbye > last_heartbeat else 600
        if time.time() - last_heartbeat > wait and not building.locked():
            server.shutdown()
            return


class Server(ThreadingHTTPServer):
    allow_reuse_address = False  # on Windows it lets a second editor listen on the same port as the first


if __name__ == "__main__":
    scene()
    no_window = "--no-window" in sys.argv or "--sin-ventana" in sys.argv  # (old flag name)
    try:
        server = Server(("127.0.0.1", PORT), Request)
    except OSError:  # already running
        if not no_window:
            open_window()
        sys.exit()
    print(time.strftime("%H:%M:%S"), "editor running")
    if not no_window:
        open_window()
    threading.Thread(target=watch, args=(server,), daemon=True).start()
    server.serve_forever()
