"""Upgrades projects made with older versions, which used Spanish file names and JSON keys.

It runs by itself on import (editor.py, build_mod.py, blender.py and textures.py import it).
It never overwrites: if a file with the new name already exists, the old one is left alone.
"""
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent

# Old key -> new key, for each part of project.json
TOP_KEYS = {"casillas": "spaces", "conexiones": "links", "nuevas": "added", "modelos": "models",
            "colocados": "placed", "lianas": "vines", "precipicios": "cliffs", "puentes": "bridges"}
ITEM_KEYS = {
    "spaces": {"tipo": "type", "valor": "value"},
    "added": {"nombre": "name", "plantilla": "template", "destino": "target"},
    "models": {"origen": "source"},
    "placed": {"modelo": "model", "giro": "rotation", "escala": "scale"},
    "vines": {"casilla": "space"},
    "cliffs": {"casilla": "space"},
    "bridges": {"casilla": "space"},
}
MOD_KEYS = {"nombre": "name", "autor": "author", "descripcion": "description"}
BASE_KEYS = {"nombre": "name", "origen": "source", "fecha": "date", "compresion": "compression"}


def _rename(d, keys):
    return {keys.get(k, k): v for k, v in d.items()}


def upgrade_project(p):
    """The same project with English keys. Projects that are already new come back unchanged."""
    p = _rename(p, TOP_KEYS)
    for part, keys in ITEM_KEYS.items():
        items = p.get(part)
        if isinstance(items, dict):  # spaces and models: name -> data
            p[part] = {n: _rename(v, keys) if isinstance(v, dict) else v for n, v in items.items()}
        elif isinstance(items, list):
            p[part] = [_rename(v, keys) if isinstance(v, dict) else v for v in items]
    if isinstance(p.get("mod"), dict):
        p["mod"] = _rename(p["mod"], MOD_KEYS)
    for m in (p.get("models") or {}).values():  # imported models that pointed at the old folders
        if isinstance(m, dict) and isinstance(m.get("source"), str):
            m["source"] = m["source"].replace("/modelos/ejemplo/arbol.fbx", "/models/example/tree.fbx") \
                                     .replace("/modelos/", "/models/")
    return p


def _move(old: Path, new: Path):
    if old.exists() and not new.exists():
        new.parent.mkdir(parents=True, exist_ok=True)
        old.rename(new)


def _remove_if_empty(folder: Path):
    try:
        folder.rmdir()
    except OSError:
        pass


def _upgrade_json(path: Path, upgrade):
    if not path.exists():
        return
    text = path.read_text(encoding="utf-8")
    new = json.dumps(upgrade(json.loads(text)), indent=1, ensure_ascii=False)
    if json.loads(new) != json.loads(text):
        path.write_text(new, encoding="utf-8")


def upgrade(root: Path = HERE):
    # --- file names ---
    _move(root / "proyecto.json", root / "project.json")
    for p in root.glob("proyecto.antes-*.json"):
        _move(p, root / p.name.replace("proyecto.antes-", "project.backup-"))
    _move(root / "tablero.blend", root / "board.blend")
    _move(root / "tablero.blend1", root / "board.blend1")
    for p in root.glob("tablero.antes-*.blend"):
        _move(p, root / p.name.replace("tablero.antes-", "board.backup-"))

    old_textures = root / "texturas"
    if old_textures.is_dir():
        textures = root / "textures"
        _move(old_textures / "originales", textures / "original")
        _move(old_textures / "editadas", textures / "edited")
        _move(old_textures / "indice.png", textures / "index.png")
        for p in old_textures.glob("editadas-antes-*"):
            _move(p, textures / p.name.replace("editadas-antes-", "edited-backup-"))
        _remove_if_empty(old_textures)

    old_models = root / "modelos"
    if old_models.is_dir():
        for p in old_models.iterdir():
            if p.name != "ejemplo":  # the example now ships as models/example
                _move(p, root / "models" / p.name)
        _remove_if_empty(old_models / "ejemplo")
        _remove_if_empty(old_models)

    _move(root / "files" / "disc" / "casillas_locas", root / "files" / "disc" / "party_mod")
    _move(root / "cache" / "ventana", root / "cache" / "window")  # the editor window's profile (keeps the language)
    for old in ("eventos_generados.cpp", "modelos_generados.cpp", "cache/escena.json"):  # rebuilt when needed
        (root / old).unlink(missing_ok=True)

    # --- JSON keys ---
    for p in [root / "project.json", *root.glob("project.backup-*.json")]:
        _upgrade_json(p, upgrade_project)
    _upgrade_json(root / "base" / "base.json", lambda d: _rename(d, BASE_KEYS))

    # Vines used to live in eventos.json / events.json: move them into project.json
    for old in (root / "eventos.json", root / "events.json"):
        if not old.exists():
            continue
        vines = json.loads(old.read_text(encoding="utf-8")).get("lianas", [])
        project_file = root / "project.json"
        project = json.loads(project_file.read_text(encoding="utf-8")) if project_file.exists() else {}
        if vines and "vines" not in project:
            project["vines"] = [_rename(v, ITEM_KEYS["vines"]) for v in vines]
            project_file.write_text(json.dumps(project, indent=1, ensure_ascii=False), encoding="utf-8")
        old.unlink()


upgrade()
