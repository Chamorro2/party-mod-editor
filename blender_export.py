"""Runs INSIDE Blender (started by blender.py): reads the vertices of board.blend."""
import json
import sys
from pathlib import Path

import bpy
from mathutils import Matrix, Vector

# Files made by older versions use the Spanish property names
PIECE, REPEATED, INITIAL = ("piece", "pieza"), ("repeated", "repetida"), ("initial", "inicial")


def prop(obj, names):
    return next((obj[n] for n in names if n in obj), None)


output = Path(sys.argv[sys.argv.index("--") + 1])
vertices, warnings = {}, []
for obj in bpy.data.objects:
    piece = prop(obj, PIECE)
    if obj.type != "MESH" or piece is None:
        continue
    initial = list(prop(obj, INITIAL))
    initial = Matrix([initial[i:i + 4] for i in range(0, 16, 4)])
    moved = any(abs(a - b) > 1e-4 for ra, rb in zip(obj.matrix_basis, initial) for a, b in zip(ra, rb))
    if moved and prop(obj, REPEATED) > 1:
        warnings.append(f"{obj.name}: it is a repeated piece; move it in Edit Mode (Tab), not as a whole")
        moved = False
    adjust = initial.inverted_safe() @ obj.matrix_basis if moved else None
    if obj.mode == "EDIT":
        obj.update_from_editmode()
    points = [Vector(v.co) for v in obj.data.vertices]
    if adjust:
        points = [adjust @ p for p in points]
    if piece in vertices:
        warnings.append(f"{obj.name}: there is a copy of this piece; copies don't reach the game")
        continue
    vertices[piece] = [list(p) for p in points]
output.write_text(json.dumps({"vertices": vertices, "warnings": warnings}), encoding="utf-8")
