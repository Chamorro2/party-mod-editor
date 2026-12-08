"""Une Blender con el mod.

  python blender.py      crea tablero.blend a partir de tu disco (y lo abre)

Despues de editar y guardar en Blender:  python hacer_mod.py
"""
import json
import subprocess
import sys
import tempfile
from pathlib import Path

import modelo

AQUI = Path(__file__).resolve().parent
BLEND = AQUI / "tablero.blend"


def programa():
    versiones = sorted(Path(r"C:\Program Files\Blender Foundation").glob("Blender*/blender.exe"))
    if not versiones:
        sys.exit("No encuentro Blender.")
    return str(versiones[-1])


def aplicar(raw):
    """Pasa al modelo (bytearray) las piezas cambiadas en tablero.blend."""
    if not BLEND.exists():
        return 0
    with tempfile.TemporaryDirectory() as tmp:
        salida = Path(tmp) / "v.json"
        r = subprocess.run([programa(), "--background", str(BLEND), "--disable-autoexec", "--python-exit-code", "1",
                            "--python", str(AQUI / "blender_exportar.py"), "--", str(salida)],
                           capture_output=True, text=True, errors="replace")
        if r.returncode or not salida.exists():
            sys.exit(f"Blender ha fallado:\n{r.stdout[-3000:]}{r.stderr[-3000:]}")
        datos = json.loads(salida.read_text(encoding="utf-8"))
    for aviso in datos["avisos"]:
        print("aviso:", aviso)
    originales = {p["id"]: p for p in modelo.piezas(bytes(raw))[0]}
    cambios = {}
    for clave, nuevos in datos["vertices"].items():
        antes = originales[clave]["verts"]
        if len(nuevos) != len(antes) or any(abs(a - b) > 0.02 for v, w in zip(nuevos, antes) for a, b in zip(v, w)):
            cambios[clave] = nuevos
    n = modelo.aplicar(raw, cambios)
    print(f"Blender: {n} piezas cambiadas")
    return n


def crear():
    import hacer_mod
    import texturas

    if BLEND.exists():
        sys.exit(f"{BLEND} ya existe y no lo piso. Para empezar de cero, cambiale el nombre.")
    raw = hacer_mod.mapa_base()[0]
    if not texturas.ORIGINALES.exists():
        texturas.exportar(raw)
    with tempfile.TemporaryDirectory() as tmp:
        copia = Path(tmp) / "map.brres"
        copia.write_bytes(raw)
        r = subprocess.run([programa(), "--background", "--factory-startup", "--python-exit-code", "1",
                            "--python", str(AQUI / "blender_importar.py"), "--", str(copia)],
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
