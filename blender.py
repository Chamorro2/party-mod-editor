"""Une Blender con el mod.

  python blender.py      crea board.blend a partir de tu disco (y lo abre)

Despues de editar y guardar en Blender:  python build_mod.py
"""
import json
import subprocess
import sys
import tempfile
from pathlib import Path

import legacy  # noqa: F401  (pasa los nombres de archivo antiguos a los nuevos)
import geometry

AQUI = Path(__file__).resolve().parent
BLEND = AQUI / "board.blend"


def programa():
    versiones = sorted(Path(r"C:\Program Files\Blender Foundation").glob("Blender*/blender.exe"))
    if not versiones:
        sys.exit("No encuentro Blender.")
    return str(versiones[-1])


def aplicar(raw):
    """Pasa al modelo (bytearray) las piezas cambiadas en board.blend."""
    if not BLEND.exists():
        return 0
    with tempfile.TemporaryDirectory() as tmp:
        salida = Path(tmp) / "v.json"
        r = subprocess.run([programa(), "--background", str(BLEND), "--disable-autoexec", "--python-exit-code", "1",
                            "--python", str(AQUI / "blender_export.py"), "--", str(salida)],
                           capture_output=True, text=True, errors="replace")
        if r.returncode or not salida.exists():
            sys.exit(f"Blender ha fallado:\n{r.stdout[-3000:]}{r.stderr[-3000:]}")
        datos = json.loads(salida.read_text(encoding="utf-8"))
    for aviso in datos["avisos"]:
        print("aviso:", aviso)
    originales = {p["id"]: p for p in geometry.piezas(bytes(raw))[0]}
    cambios = {}
    for clave, nuevos in datos["vertices"].items():
        antes = originales[clave]["verts"]
        if len(nuevos) != len(antes) or any(abs(a - b) > 0.02 for v, w in zip(nuevos, antes) for a, b in zip(v, w)):
            cambios[clave] = nuevos
    n = geometry.aplicar(raw, cambios)
    print(f"Blender: {n} piezas cambiadas")
    return n


def crear():
    import build_mod
    import textures

    if BLEND.exists():
        sys.exit(f"{BLEND} ya existe y no lo piso. Para empezar de cero, cambiale el nombre.")
    raw = build_mod.mapa_base()[0]
    if not textures.ORIGINALES.exists():
        textures.exportar(raw)
    with tempfile.TemporaryDirectory() as tmp:
        copia = Path(tmp) / "map.brres"
        copia.write_bytes(raw)
        r = subprocess.run([programa(), "--background", "--factory-startup", "--python-exit-code", "1",
                            "--python", str(AQUI / "blender_import.py"), "--", str(copia)],
                           capture_output=True, text=True, errors="replace")
    if r.returncode or not BLEND.exists():
        sys.exit(f"Blender ha fallado:\n{r.stdout[-3000:]}{r.stderr[-3000:]}")
    print(next((l for l in r.stdout.splitlines() if l.startswith("RESULTADO")), ""))
    print(f"Creado {BLEND}")


if __name__ == "__main__":
    sys.dont_write_bytecode = True
    crear()
    if "--sin-abrir" not in sys.argv:
        subprocess.Popen([programa(), str(BLEND)])
