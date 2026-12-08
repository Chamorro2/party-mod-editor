"""Se ejecuta DENTRO de Blender (lo lanza hacer_mod.py): saca los vertices de tablero.blend."""
import json
import sys
from pathlib import Path

import bpy
from mathutils import Matrix, Vector

salida = Path(sys.argv[sys.argv.index("--") + 1])
vertices, avisos = {}, []
for objeto in bpy.data.objects:
    if objeto.type != "MESH" or "pieza" not in objeto:
        continue
    inicial = list(objeto["inicial"])
    inicial = Matrix([inicial[i:i + 4] for i in range(0, 16, 4)])
    movida = any(abs(a - b) > 1e-4 for fa, fb in zip(objeto.matrix_basis, inicial) for a, b in zip(fa, fb))
    if movida and objeto["repetida"] > 1:
        avisos.append(f"{objeto.name}: es una pieza repetida; muevela en modo edicion (Tab), no entera")
        movida = False
    ajuste = inicial.inverted_safe() @ objeto.matrix_basis if movida else None
    if objeto.mode == "EDIT":
        objeto.update_from_editmode()
    puntos = [Vector(v.co) for v in objeto.data.vertices]
    if ajuste:
        puntos = [ajuste @ p for p in puntos]
    if objeto["pieza"] in vertices:
        avisos.append(f"{objeto.name}: hay una copia de esta pieza; las copias no pasan al juego")
        continue
    vertices[objeto["pieza"]] = [list(p) for p in puntos]
salida.write_text(json.dumps({"vertices": vertices, "avisos": avisos}), encoding="utf-8")
