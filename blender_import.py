"""Runs INSIDE Blender (started by blender.py): creates board.blend."""
import sys
from pathlib import Path

import bpy
from mathutils import Matrix

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.dont_write_bytecode = True
import geometry  # noqa: E402

raw = Path(sys.argv[sys.argv.index("--") + 1]).read_bytes()
# Wii: Y is up. Blender: Z is up. It is also scaled down 100 times.
TO_BLENDER = Matrix(((0.01, 0, 0, 0), (0, 0, -0.01, 0), (0, 0.01, 0, 0), (0, 0, 0, 1)))
TYPES = {0: "normal", 1: "forward", 2: "back", 3: "duel", 4: "special", 5: "dinosaur",
         6: "tornado", 7: "skull", 8: "ufo"}

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
materials = {}


def collection(name):
    if name not in bpy.data.collections:
        scene.collection.children.link(bpy.data.collections.new(name))
    return bpy.data.collections[name]


def material(textures):
    # the first "colour" texture (the t3xx ones are shadows)
    name = next((t for t in textures if t.startswith("mr001_t") and not t.startswith(("mr001_t3", "mr001_t004"))),
                textures[0] if textures else None)
    if name not in materials:
        mat = bpy.data.materials.new(name or "no texture")
        path = HERE / "textures" / "edited" / f"{name}.png"
        if not path.exists():
            path = HERE / "textures" / "original" / f"{name}.png"
        if path.exists():
            mat.use_nodes = True
            nodes = mat.node_tree.nodes
            bsdf = next(n for n in nodes if n.type == "BSDF_PRINCIPLED")
            image = nodes.new("ShaderNodeTexImage")
            image.image = bpy.data.images.load(str(path))
            mat.node_tree.links.new(image.outputs["Color"], bsdf.inputs["Base Color"])
            mat.node_tree.links.new(image.outputs["Alpha"], bsdf.inputs["Alpha"])
            bsdf.inputs["Roughness"].default_value = 1.0
        materials[name] = mat
    return materials[name]


pieces, skipped = geometry.pieces(raw)
for p in pieces:
    faces, uvs, indices, slots, seen = [], [], [], [], set()
    for part in p["parts"]:
        mat = material(part["textures"])
        if mat not in slots:
            slots.append(mat)
        for tri in part["faces"]:
            tri = tri[::-1]
            vertices = [c[0] for c in tri]
            if len(set(vertices)) < 3 or frozenset(vertices) in seen:
                continue
            seen.add(frozenset(vertices))
            faces.append(vertices)
            indices.append(slots.index(mat))
            for _, u in tri:
                uv = part["uv"][u] if part["uv"] and u is not None else (0, 0)
                uvs.append((uv[0], 1 - uv[1] if len(uv) > 1 else 0))
    name = p["bone"] + (f" (x{p['repeated']})" if p["repeated"] > 1 else "")
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(p["verts"], [], faces)
    for mat in slots:
        mesh.materials.append(mat)
    layer = mesh.uv_layers.new()
    for i, uv in enumerate(uvs):
        layer.data[i].uv = uv
    for face, index in zip(mesh.polygons, indices):
        face.material_index = index
    obj = bpy.data.objects.new(name, mesh)
    m = p["matrix"]
    obj.matrix_world = TO_BLENDER @ Matrix((m[0:4], m[4:8], m[8:12], (0, 0, 0, 1)))
    collection(p["model"]).objects.link(obj)
    bpy.context.view_layer.update()
    obj["piece"] = p["id"]
    obj["repeated"] = p["repeated"]
    obj["initial"] = [x for row in obj.matrix_basis for x in row]

for name, kind, pos in geometry.spaces(raw):
    if kind in TYPES:
        marker = bpy.data.objects.new(f"{name} {TYPES[kind]}", None)
        marker.empty_display_type = "SPHERE"
        marker.empty_display_size = 0.6
        marker.location = TO_BLENDER @ Matrix.Translation(pos).to_translation()
        marker.hide_select = True
        collection("Spaces (only to find your way)").objects.link(marker)

# sky, clouds and helper pieces: they cover the board, so they start hidden (show them with the screen icon in the Outliner)
for name in ("m001_02", "m001_05", "m001_06", "m001_10", "m001_41", "m001_42", "m001_77", "m001_78"):
    if name in bpy.data.collections:
        bpy.data.collections[name].hide_viewport = True
        bpy.data.collections[name].hide_render = True

for screen in bpy.data.screens:
    for area in screen.areas:
        if area.type == "VIEW_3D":
            view = area.spaces.active
            view.clip_end = 100000
            view.shading.type = "MATERIAL"
            view.region_3d.view_distance = 200

bpy.ops.wm.save_as_mainfile(filepath=str(HERE / "board.blend"), relative_remap=True)
print(f"RESULT: {len(pieces)} editable pieces, {skipped} not editable")
