"""Renombra los archivos de proyectos creados con los nombres antiguos (en espanol).

Se ejecuta solo al importarlo (editor.py, build_mod.py, blender.py y textures.py lo importan).
Si un archivo ya existe con el nombre nuevo, no toca el viejo.
"""
import json
from pathlib import Path

AQUI = Path(__file__).resolve().parent


def _mover(viejo: Path, nuevo: Path):
    if viejo.exists() and not nuevo.exists():
        nuevo.parent.mkdir(parents=True, exist_ok=True)
        viejo.rename(nuevo)


def _vaciar(carpeta: Path):
    """Borra la carpeta vieja si se ha quedado vacia."""
    try:
        carpeta.rmdir()
    except OSError:
        pass


def migrar(raiz: Path = AQUI):
    _mover(raiz / "proyecto.json", raiz / "project.json")
    for p in raiz.glob("proyecto.antes-*.json"):
        _mover(p, raiz / p.name.replace("proyecto.antes-", "project.backup-"))
    _mover(raiz / "eventos.json", raiz / "events.json")

    _mover(raiz / "tablero.blend", raiz / "board.blend")
    _mover(raiz / "tablero.blend1", raiz / "board.blend1")
    for p in raiz.glob("tablero.antes-*.blend"):
        _mover(p, raiz / p.name.replace("tablero.antes-", "board.backup-"))

    viejas = raiz / "texturas"
    if viejas.is_dir():
        nuevas = raiz / "textures"
        _mover(viejas / "originales", nuevas / "original")
        _mover(viejas / "editadas", nuevas / "edited")
        _mover(viejas / "indice.png", nuevas / "index.png")
        for p in viejas.glob("editadas-antes-*"):
            _mover(p, nuevas / p.name.replace("editadas-antes-", "edited-backup-"))
        _vaciar(viejas)

    viejos = raiz / "modelos"
    if viejos.is_dir():
        for p in viejos.iterdir():
            if p.name != "ejemplo":  # el de ejemplo ya viene como models/example
                _mover(p, raiz / "models" / p.name)
        _vaciar(viejos / "ejemplo")
        _vaciar(viejos)

    _mover(raiz / "files" / "disc" / "casillas_locas", raiz / "files" / "disc" / "party_mod")
    for viejo in ("eventos_generados.cpp", "modelos_generados.cpp"):  # se rehacen al crear el mod
        (raiz / viejo).unlink(missing_ok=True)

    # Rutas de los modelos importados que apuntaban a las carpetas viejas
    proyecto = raiz / "project.json"
    if proyecto.exists():
        texto = proyecto.read_text(encoding="utf-8")
        nuevo = (texto.replace("/modelos/ejemplo/arbol.fbx", "/models/example/tree.fbx")
                      .replace("/modelos/", "/models/"))
        if nuevo != texto:
            json.loads(nuevo)  # que siga siendo JSON valido
            proyecto.write_text(nuevo, encoding="utf-8")


migrar()
