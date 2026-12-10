"""Share an event, or a whole board, as one file.

    event.pmevent   one custom event with its model (the converted .brres and the .fbx with its images)
                    and the Mii animations it uses (their .blend files)
    board.pmboard   the whole project: spaces, events, models, Mii animations and edited textures

Both are zip files with a JSON description inside (event.json / board.json). Nothing of the game goes in
them except the textures you edited yourself (a board file); the Blender board shape (board.blend has the
game's map in it) and a modified base map stay out.
"""
import json
import re
import shutil
import time
import zipfile
from pathlib import Path, PurePosixPath

import anims
import custom_events
import models
import spaces
import textures

HERE = Path(__file__).resolve().parent
FORMAT = 1
IMAGES = (".png", ".jpg", ".jpeg", ".tga", ".bmp")


def _model_files(project, ident):
    """[(name in the zip, file)] of an imported model: its .brres and its .fbx with the images it uses."""
    out = []
    brres = models.FOLDER / f"{ident}.brres"
    if brres.exists():
        out.append((f"models/{ident}/{ident}.brres", brres))
    source = project.get("models", {}).get(ident, {}).get("source")
    if source and Path(source).is_file():
        fbx = Path(source)
        out.append((f"models/{ident}/source/{fbx.name}", fbx))
        data = fbx.read_bytes()
        for f in fbx.parent.iterdir():  # only the images the .fbx names
            if f.is_file() and f.suffix.lower() in IMAGES and f.name.encode() in data:
                out.append((f"models/{ident}/source/{f.name}", f))
    return out


def _event_anims(event, step="motion", field="motion"):
    return [s[field][7:] for s in event.get("steps", [])
            if s.get("type") == step and str(s.get(field, "")).startswith("custom:")]


def _rename_steps(steps, mii, obj):
    """Steps that play animations made in Blender: to their new ids."""
    for s in steps:
        if s.get("type") == "motion" and str(s.get("motion", "")).startswith("custom:"):
            s["motion"] = "custom:" + mii.get(s["motion"][7:], s["motion"][7:])
        if s.get("type") == "model_anim" and str(s.get("anim", "")).startswith("custom:"):
            s["anim"] = "custom:" + obj.get(s["anim"][7:], s["anim"][7:])


def _write(path, description, name, files):
    tmp = Path(str(path) + ".tmp")
    with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr(name, json.dumps(description, ensure_ascii=False, indent=1))
        seen = set()
        for arc, f in files:
            if arc not in seen:
                seen.add(arc)
                z.write(f, arc)
    tmp.replace(path)
    return {"ok": True, "path": str(path), "files": len(seen)}


def export_event(ident, path):
    project = spaces.load_project()
    e = next((x for x in project.get("custom_events", []) if x.get("id") == ident), None)
    if e is None:
        raise ValueError("that event doesn't exist")
    description = {"format": FORMAT, "kind": "event", "event": e, "models": {}, "mii_anims": [], "obj_anims": []}
    files = []
    if e.get("model") and e["model"] != custom_events.BUILTIN_BALL:
        f = _model_files(project, e["model"])
        if not f:
            raise ValueError(f"the model {e['model']} has no files any more")
        files += f
        fbx = next((a for a, _ in f if a.endswith((".fbx", ".FBX"))), None)
        description["models"][e["model"]] = {"source": PurePosixPath(fbx).name if fbx else None}
    names = {a.get("id"): a.get("name") for a in project.get("mii_anims", [])}
    for a in dict.fromkeys(_event_anims(e)):
        if anims.blend(a).exists():
            files.append((f"animations/{a}.blend", anims.blend(a)))
        description["mii_anims"].append({"id": a, "name": names.get(a) or a})
    own = {a.get("id"): a for a in project.get("obj_anims", [])}
    for a in dict.fromkeys(_event_anims(e, "model_anim", "anim")):
        if anims.blend(a).exists():
            files.append((f"animations/{a}.blend", anims.blend(a)))
        description["obj_anims"].append({"id": a, "name": own.get(a, {}).get("name") or a,
                                         "model": own.get(a, {}).get("model")})
    return _write(path, description, "event.json", files)


def _unique(base, used):
    ident, n = base, 2
    while ident in used:
        ident, n = f"{base}{n}", n + 1
    return ident


def _read(path, name, kind):
    try:
        z = zipfile.ZipFile(path)
        description = json.loads(z.read(name).decode("utf-8"))
    except (OSError, KeyError, ValueError, zipfile.BadZipFile):
        raise ValueError("that file isn't a Party Mod Editor " + ("event" if kind == "event" else "board"))
    if description.get("kind") != kind:
        raise ValueError("that file isn't a Party Mod Editor " + ("event" if kind == "event" else "board"))
    if description.get("format", 1) > FORMAT:
        raise ValueError("that file was made with a newer version of the editor: update it first")
    return z, description


def _safe(name):
    """A file name from the zip without folders (nothing may be written outside our folders)."""
    clean = PurePosixPath(name).name
    if not clean or clean in (".", "..") or re.search(r'[<>:"|?*\\]', clean):
        raise ValueError(f"bad file name in the archive: {name}")
    return clean


def _extract(z, arc, target):
    target.parent.mkdir(parents=True, exist_ok=True)
    with z.open(arc) as src, open(target, "wb") as dst:
        shutil.copyfileobj(src, dst)


def _add_model(z, old, info, project):
    """Copies a model of the archive into the project under a free id; returns the id."""
    used = set(project.setdefault("models", {})) | {custom_events.BUILTIN_BALL}
    new = _unique(models.identifier(old), used)
    folder = HERE / "models" / new
    if folder.exists():
        folder.rename(folder.with_name(f"{new}-backup-{time.strftime('%Y%m%d-%H%M%S')}"))
    source = None
    for arc in z.namelist():
        parts = PurePosixPath(arc).parts
        if len(parts) >= 3 and parts[0] == "models" and parts[1] == old:
            name = _safe(arc)
            if parts[2] == "source":
                _extract(z, arc, folder / name)
                if name == (info or {}).get("source"):
                    source = folder / name
            elif name.endswith(".brres"):
                _extract(z, arc, models.FOLDER / f"{new}.brres")
    if source is None:
        source = next(iter(sorted(folder.glob("*.fbx"))), None) if folder.exists() else None
    if not (models.FOLDER / f"{new}.brres").exists():
        if source is None:
            raise ValueError(f"the model {old} is missing from the file")
        models.convert(source, new)
    project["models"][new] = {"source": str(source) if source else ""}
    return new


def _add_anim(z, old, name, project, key="mii_anims", extra=None):
    if len(project.setdefault(key, [])) >= anims.MAX_ANIMS:
        raise ValueError(f"{anims.MAX_ANIMS} animations at most: delete one first")
    new = anims.new_id(project) if key == "mii_anims" else anims.new_model_id(project)
    target = anims.blend(new)
    if target.exists():
        deleted = anims.FOLDER / "deleted"
        deleted.mkdir(parents=True, exist_ok=True)
        target.rename(deleted / f"{new}-{time.strftime('%Y%m%d-%H%M%S')}.blend")
    arc = f"animations/{old}.blend"
    if arc in z.namelist():
        _extract(z, arc, target)
    project[key].append(dict(extra or {}, id=new, name=name))
    return new


def import_event(path):
    z, d = _read(path, "event.json", "event")
    with z:
        project = spaces.load_project()
        e = json.loads(json.dumps(d["event"]))
        if not isinstance(e, dict) or not isinstance(e.get("steps"), list):
            raise ValueError("that file isn't a Party Mod Editor event")
        if e.get("model") and e["model"] != custom_events.BUILTIN_BALL:
            e["model"] = _add_model(z, e["model"], d.get("models", {}).get(e["model"]), project)
        renamed = {a["id"]: _add_anim(z, a["id"], a.get("name") or a["id"], project) for a in d.get("mii_anims", [])}
        obj = {a["id"]: _add_anim(z, a["id"], a.get("name") or a["id"], project, "obj_anims",
                                  {"model": e.get("model") or a.get("model")}) for a in d.get("obj_anims", [])}
        _rename_steps(e["steps"], renamed, obj)
        events = project.setdefault("custom_events", [])
        e["id"] = custom_events.new_id(events)
        events.append(e)
    spaces.PROJECT.write_text(json.dumps(project, indent=1, ensure_ascii=False), encoding="utf-8")
    return {"ok": True, "id": e["id"], "name": e.get("name") or e["id"], "project": project}


def export_board(path):
    import build_mod
    project = spaces.load_project()
    files = []
    for ident in project.get("models", {}):
        files += _model_files(project, ident)
    for a in project.get("mii_anims", []) + project.get("obj_anims", []):
        if anims.blend(a["id"]).exists():
            files.append((f"animations/{a['id']}.blend", anims.blend(a["id"])))
    for png in sorted(textures.EDITED.glob("*.png")):
        files.append((f"textures/{png.name}", png))
    description = {"format": FORMAT, "kind": "board", "project": project,
                   "base": json.loads(build_mod.BASE_INFO.read_text(encoding="utf-8")).get("name")
                   if build_mod.BASE_INFO.exists() else None}
    return _write(path, description, "board.json", files)


def import_board(path):
    """Replaces the project with the board of the file; what was there is backed up first."""
    z, d = _read(path, "board.json", "board")
    with z:
        board = d.get("project")
        if not isinstance(board, dict):
            raise ValueError("that file isn't a Party Mod Editor board")
        stamp = time.strftime("%Y%m%d-%H%M%S")
        if spaces.PROJECT.exists():
            shutil.copy2(spaces.PROJECT, spaces.PROJECT.with_name(f"project.backup-{stamp}.json"))
        if textures.EDITED.exists() and any(textures.EDITED.iterdir()):
            textures.EDITED.rename(textures.EDITED.parent / f"edited-backup-{stamp}")
        textures.EDITED.mkdir(parents=True, exist_ok=True)
        for arc in z.namelist():
            if arc.startswith("textures/") and arc.lower().endswith(".png"):
                _extract(z, arc, textures.EDITED / _safe(arc))
        project = json.loads(json.dumps(board))
        old_models = project.get("models", {})
        project["models"], renamed = {}, {}
        for old, info in old_models.items():
            info = dict(info or {})
            info["source"] = PurePosixPath(str(info.get("source") or "").replace("\\", "/")).name or None
            renamed[old] = _add_model(z, old, info, project)
        for p in project.get("placed", []) + project.get("accessories", []):
            p["model"] = renamed.get(p.get("model"), p.get("model"))
        old_anims = project.get("mii_anims", [])
        project["mii_anims"] = []
        anim_names = {a["id"]: _add_anim(z, a["id"], a.get("name") or a["id"], project) for a in old_anims}
        old_obj = project.get("obj_anims", [])
        project["obj_anims"] = []
        obj_names = {a["id"]: _add_anim(z, a["id"], a.get("name") or a["id"], project, "obj_anims",
                                        {"model": renamed.get(a.get("model"), a.get("model"))}) for a in old_obj}
        for e in project.get("custom_events", []):
            if e.get("model") in renamed:
                e["model"] = renamed[e["model"]]
            _rename_steps(e.get("steps", []), anim_names, obj_names)
    spaces.PROJECT.write_text(json.dumps(project, indent=1, ensure_ascii=False), encoding="utf-8")
    return {"ok": True, "base": d.get("base"), "backup": stamp}
