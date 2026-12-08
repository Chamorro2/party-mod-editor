"""Se ejecuta DENTRO de Blender (lo lanza abrir_en_blender.py): crea tablero.blend."""
import sys
from pathlib import Path

import bpy
from mathutils import Matrix

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
sys.dont_write_bytecode = True
import modelo

raw = Path(sys.argv[sys.argv.index("--") + 1]).read_bytes()
# Wii: Y hacia arriba. Blender: Z hacia arriba. Ademas se reduce 100 veces.
A_BLENDER = Matrix(((0.01, 0, 0, 0), (0, 0, -0.01, 0), (0, 0.01, 0, 0), (0, 0, 0, 1)))
TIPOS = {0: "normal", 1: "avanzar", 2: "retroceder", 3: "duelo", 4: "especial", 5: "dinosaurio",
         6: "tornado", 7: "calavera", 8: "ovni"}

bpy.ops.wm.read_factory_settings(use_empty=True)
escena = bpy.context.scene
materiales = {}


def coleccion(nombre):
    if nombre not in bpy.data.collections:
        escena.collection.children.link(bpy.data.collections.new(nombre))
    return bpy.data.collections[nombre]


def material(texturas):
    # la primera textura "de color" (las t3xx son sombras)
    nombre = next((t for t in texturas if t.startswith("mr001_t") and not t.startswith(("mr001_t3", "mr001_t004"))),
                  texturas[0] if texturas else None)
    if nombre not in materiales:
        mat = bpy.data.materials.new(nombre or "sin textura")
        ruta = AQUI / "texturas" / "editadas" / f"{nombre}.png"
        if not ruta.exists():
            ruta = AQUI / "texturas" / "originales" / f"{nombre}.png"
        if ruta.exists():
            mat.use_nodes = True
            nodos = mat.node_tree.nodes
            bsdf = next(n for n in nodos if n.type == "BSDF_PRINCIPLED")
            imagen = nodos.new("ShaderNodeTexImage")
            imagen.image = bpy.data.images.load(str(ruta))
            mat.node_tree.links.new(imagen.outputs["Color"], bsdf.inputs["Base Color"])
            mat.node_tree.links.new(imagen.outputs["Alpha"], bsdf.inputs["Alpha"])
            bsdf.inputs["Roughness"].default_value = 1.0
        materiales[nombre] = mat
    return materiales[nombre]


piezas, saltados = modelo.piezas(raw)
for p in piezas:
    caras, uvs, indices, huecos, vistas = [], [], [], [], set()
    for parte in p["partes"]:
        mat = material(parte["texturas"])
        if mat not in huecos:
            huecos.append(mat)
        for tri in parte["caras"]:
            tri = tri[::-1]
            vertices = [c[0] for c in tri]
            if len(set(vertices)) < 3 or frozenset(vertices) in vistas:
                continue
            vistas.add(frozenset(vertices))
            caras.append(vertices)
            indices.append(huecos.index(mat))
            for _, u in tri:
                uv = parte["uv"][u] if parte["uv"] and u is not None else (0, 0)
                uvs.append((uv[0], 1 - uv[1] if len(uv) > 1 else 0))
    nombre = p["hueso"] + (f" (x{p['repetida']})" if p["repetida"] > 1 else "")
    malla = bpy.data.meshes.new(nombre)
    malla.from_pydata(p["verts"], [], caras)
    for mat in huecos:
        malla.materials.append(mat)
    capa = malla.uv_layers.new()
    for i, uv in enumerate(uvs):
        capa.data[i].uv = uv
    for cara, indice in zip(malla.polygons, indices):
        cara.material_index = indice
    objeto = bpy.data.objects.new(nombre, malla)
    m = p["matriz"]
    objeto.matrix_world = A_BLENDER @ Matrix((m[0:4], m[4:8], m[8:12], (0, 0, 0, 1)))
    coleccion(p["modelo"]).objects.link(objeto)
    bpy.context.view_layer.update()
    objeto["pieza"] = p["id"]
    objeto["repetida"] = p["repetida"]
    objeto["inicial"] = [x for fila in objeto.matrix_basis for x in fila]

for nombre, tipo, pos in modelo.casillas(raw):
    if tipo in TIPOS:
        punto = bpy.data.objects.new(f"{nombre} {TIPOS[tipo]}", None)
        punto.empty_display_type = "SPHERE"
        punto.empty_display_size = 0.6
        punto.location = A_BLENDER @ Matrix.Translation(pos).to_translation()
        punto.hide_select = True
        coleccion("Casillas (solo para orientarte)").objects.link(punto)

# cielo, nubes y piezas auxiliares: tapan el tablero, quedan ocultas (se muestran con el icono de pantalla del Outliner)
for nombre in ("m001_02", "m001_05", "m001_06", "m001_10", "m001_41", "m001_42", "m001_77", "m001_78"):
    if nombre in bpy.data.collections:
        bpy.data.collections[nombre].hide_viewport = True
        bpy.data.collections[nombre].hide_render = True

for pantalla in bpy.data.screens:
    for area in pantalla.areas:
        if area.type == "VIEW_3D":
            vista = area.spaces.active
            vista.clip_end = 100000
            vista.shading.type = "MATERIAL"
            vista.region_3d.view_distance = 200

bpy.ops.wm.save_as_mainfile(filepath=str(AQUI / "tablero.blend"), relative_remap=True)
print(f"RESULTADO: {len(piezas)} piezas editables, {saltados} sin editar")
