"""Runs inside Blender (anims.py calls it). Four jobs:

  blender --background --python blender_anim.py -- rig  skeleton.json out.blend [start.json]
      makes a .blend with the Mii's skeleton (the "Mii" armature) and a simple mannequin to pose.
      start.json (optional): the frames of a game animation to start from.
  blender --background file.blend --python blender_anim.py -- bake out.json
      reads the animation back: every bone's local position and rotation in every frame, the way the
      game stores them (CHR0: game units, degrees, X then Y then Z).
  blender --background --python blender_anim.py -- model model.fbx out.blend
      makes a .blend with an imported model (the "Model" object) to animate in Object Mode.
  blender --background file.blend --python blender_anim.py -- model_bake out.json
      reads its movement back: offset, rotation and size per frame (up to 600 frames).

Axes: the game is Y-up and its bones point along their X; Blender is Z-up and bones point along Y.
C turns game space into Blender space and S turns a Blender bone's axes into the game bone's.
The armature is in metres: 1 m = 100 game units (as for the models).
"""
import json
import math
import sys

import bpy
from mathutils import Euler, Matrix, Vector

C = Matrix.Rotation(math.radians(90), 4, "X")
S = Matrix(((0, 1, 0, 0), (-1, 0, 0, 0), (0, 0, 1, 0), (0, 0, 0, 1)))
UNIT = 0.01
ARMATURE = "Mii"
MODEL = "Model"


def model_rig(fbx_path, out_path):
    """A .blend with an imported model as one object, "Model", to animate in Object Mode."""
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    scene = bpy.context.scene
    scene.render.fps = 60
    scene.frame_start, scene.frame_end = 0, 60
    scene.unit_settings.system = "METRIC"
    bpy.ops.import_scene.fbx(filepath=fbx_path)
    meshes = [o for o in scene.objects if o.type == "MESH"]
    if not meshes:
        raise SystemExit("the model has no meshes")
    bpy.ops.object.select_all(action="DESELECT")
    for o in meshes:
        o.select_set(True)
    bpy.context.view_layer.objects.active = meshes[0]
    bpy.ops.object.parent_clear(type="CLEAR_KEEP_TRANSFORM")
    if len(meshes) > 1:
        bpy.ops.object.join()
    ob = bpy.context.view_layer.objects.active
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    for o in list(scene.objects):
        if o != ob:
            bpy.data.objects.remove(o)
    ob.name = MODEL
    ob.rotation_mode = "XYZ"
    ob.keyframe_insert("location", frame=0)
    ob.keyframe_insert("rotation_euler", frame=0)
    ob.keyframe_insert("scale", frame=0)
    bpy.ops.wm.save_as_mainfile(filepath=out_path)


def model_bake(out_path):
    """The movement of "Model": per frame, its offset from the first frame in game units and space (Y up),
    its rotation (degrees, X Y Z) and its size (times the first one)."""
    scene = bpy.context.scene
    ob = bpy.data.objects.get(MODEL) or next((o for o in scene.objects if o.type == "MESH"), None)
    if ob is None:
        raise SystemExit("no model in the file")
    Ci = C.inverted()
    start, end = scene.frame_start, scene.frame_end
    act = ob.animation_data.action if ob.animation_data else None
    if act:  # up to the last keyframe, even past the scene's end
        end = max(end, int(math.ceil(act.frame_range[1])))
    frames, first, last = [], None, None
    for f in range(start, min(end, start + 599) + 1):
        scene.frame_set(f)
        m = ob.matrix_world
        loc = Ci @ m.translation
        rot = (Ci.to_3x3() @ m.to_3x3().normalized() @ C.to_3x3()).to_euler("XYZ", *([last] if last else []))
        last = rot
        size = sum(m.to_scale()) / 3
        if first is None:
            first = (loc.copy(), size or 1.0)
        d = (loc - first[0]) / UNIT
        frames.append([round(d.x, 2), round(d.y, 2), round(d.z, 2)] + [round(math.degrees(a), 2) for a in rot]
                      + [round(size / first[1], 4)])
    json.dump({"fps": scene.render.fps, "frames": frames}, open(out_path, "w"))


def local_matrix(t, r):
    """A bone's local matrix (game units) from its translation and XYZ rotation in degrees."""
    m = Euler([math.radians(a) for a in r], "XYZ").to_matrix().to_4x4()
    m.translation = Vector(t)
    return m


def scaled(m):
    m = m.copy()
    m.translation = m.translation * UNIT
    return m


def rig(skeleton_path, out_path, start_path=None):
    rig_data = json.load(open(skeleton_path, encoding="utf-8"))
    bones = rig_data["bones"]
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    scene = bpy.context.scene
    scene.render.fps = 60
    scene.frame_start, scene.frame_end = 0, 60
    scene.unit_settings.system = "METRIC"

    world = {}
    for b in bones:
        parent = world.get(b["parent"], Matrix.Identity(4))
        world[b["name"]] = parent @ local_matrix(b["translate"], b["rotate"])
    children = {}
    for b in bones:
        if b["parent"]:
            children.setdefault(b["parent"], []).append(b["name"])

    data = bpy.data.armatures.new(ARMATURE)
    arm = bpy.data.objects.new(ARMATURE, data)
    scene.collection.objects.link(arm)
    data.display_type = "STICK"
    arm.show_in_front = True
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode="EDIT")
    for b in bones:
        eb = data.edit_bones.new(b["name"])
        length = max([(world[c].translation - world[b["name"]].translation).length
                      for c in children.get(b["name"], [])] + [0])
        eb.head, eb.tail = (0, 0, 0), (0, 1, 0)
        eb.length = max(length, 6.0) * UNIT
        eb.matrix = C @ scaled(world[b["name"]]) @ S
        if b["parent"]:
            eb.parent = data.edit_bones[b["parent"]]
    bpy.ops.object.mode_set(mode="OBJECT")
    for pb in arm.pose.bones:
        pb.rotation_mode = "XYZ"

    if rig_data.get("body"):
        real_body(arm, rig_data["body"])
    else:
        mannequin(arm, bones, world)
    if start_path:
        apply_frames(arm, json.load(open(start_path, encoding="utf-8")))
    bpy.ops.wm.save_as_mainfile(filepath=out_path)


COLOURS = {"wear00": (0.85, 0.25, 0.3, 1), "pants": (0.2, 0.25, 0.45, 1), "skin00": (1.0, 0.8, 0.62, 1)}


def real_body(arm, data):
    """The Mii's own body (from the disc), skinned to the bones, plus a ball for the head (the head is made
    from each player's Mii, so it isn't in the file)."""
    import bmesh
    mesh = bpy.data.meshes.new("Mii body")
    ob = bpy.data.objects.new("Mii body", mesh)
    bpy.context.scene.collection.objects.link(ob)
    bm = bmesh.new()
    weights = []
    for k, part in enumerate(data["parts"]):
        mat = bpy.data.materials.new(part["name"])
        mat.diffuse_color = COLOURS.get(part["name"], (0.9, 0.9, 0.9, 1))
        mesh.materials.append(mat)
        cache = {}
        for tri in part["tris"]:
            vs = []
            for x, y, z, w in tri:
                key = (round(x, 2), round(y, 2), round(z, 2))
                if key not in cache:
                    cache[key] = bm.verts.new(C @ Vector((x * UNIT, y * UNIT, z * UNIT)))
                    weights.append(w)
                vs.append(cache[key])
            if len(set(vs)) == 3:
                try:
                    f = bm.faces.new(vs)
                    f.material_index = k
                    f.smooth = True
                except ValueError:
                    pass  # the same triangle twice
    head = bmesh.ops.create_uvsphere(bm, u_segments=20, v_segments=12, radius=17 * UNIT)
    neck = arm.matrix_world @ arm.data.bones["head"].head_local
    bmesh.ops.translate(bm, verts=head["verts"], vec=neck + Vector((0, 0, 14 * UNIT)))
    head_mat = len(mesh.materials)
    mat = bpy.data.materials.new("head")
    mat.diffuse_color = COLOURS["skin00"]
    mesh.materials.append(mat)
    for f in {f for v in head["verts"] for f in v.link_faces}:
        f.material_index = head_mat
        f.smooth = True
    weights += [[["head", 1.0]]] * len(head["verts"])
    bm.verts.index_update()
    bm.to_mesh(mesh)
    bm.free()
    for i, w in enumerate(weights):
        for name, value in w:
            if name in arm.data.bones:
                (ob.vertex_groups.get(name) or ob.vertex_groups.new(name=name)).add([i], value, "ADD")
    mod = ob.modifiers.new("Mii", "ARMATURE")
    mod.object = arm
    ob.parent = arm
    ob.hide_select = True


def mannequin(arm, bones, world):
    """A simple doll skinned to the bones (a box per limb, a ball for the head) to see the poses."""
    import bmesh
    bm = bmesh.new()
    groups = []
    thick = {"spine1": 9, "spine2": 10, "L_leg1": 5, "R_leg1": 5, "L_leg2": 4, "R_leg2": 4, "L_foot1": 3.5,
             "R_foot1": 3.5, "L_arm1": 3.5, "R_arm1": 3.5, "L_arm2": 3, "R_arm2": 3, "L_hand": 3, "R_hand": 3}
    for b in bones:
        name = b["name"]
        if name not in thick and name != "head":
            continue
        bone = arm.data.bones[name]
        m = arm.matrix_world @ bone.matrix_local  # its Y runs along the bone
        if name == "head":
            geom = bmesh.ops.create_uvsphere(bm, u_segments=16, v_segments=10, radius=13 * UNIT)
            centre = m.translation + Vector((0, 0, 13 * UNIT))  # above the neck
            verts = geom["verts"]
            bmesh.ops.translate(bm, verts=verts, vec=centre)
        else:
            w = thick[name] * UNIT
            geom = bmesh.ops.create_cube(bm, size=1.0)
            verts = geom["verts"]
            start = m.translation
            kids = [c for c in bone.children if not c.name.startswith(("L_collar", "R_collar", "head"))]
            if kids:  # towards its child (right-side bones point away from it)
                end = arm.matrix_world @ kids[0].head_local
            else:
                end = start + m.to_3x3() @ Vector((0, bone.length, 0)) * (-1 if name.startswith("R_") else 1)
            d = end - start
            box = Matrix.Diagonal((w * 2, max(d.length, 0.02), w * 2, 1))
            box.translation = (0, max(d.length, 0.02) / 2, 0)
            turn = Vector((0, 1, 0)).rotation_difference(d.normalized()).to_matrix().to_4x4()
            turn.translation = start
            bmesh.ops.transform(bm, matrix=turn @ box, verts=verts)
        groups.append((name, verts))
    bm.verts.index_update()
    mesh = bpy.data.meshes.new("Doll")
    index_groups = [(n, [v.index for v in vs]) for n, vs in groups]
    bm.to_mesh(mesh)
    bm.free()
    doll = bpy.data.objects.new("Doll", mesh)
    bpy.context.scene.collection.objects.link(doll)
    for name, idx in index_groups:
        vg = doll.vertex_groups.get(name) or doll.vertex_groups.new(name=name)
        vg.add(idx, 1.0, "REPLACE")
    mod = doll.modifiers.new("Mii", "ARMATURE")
    mod.object = arm
    doll.parent = arm
    doll.hide_select = True
    mat = bpy.data.materials.new("Doll")
    mat.diffuse_color = (0.95, 0.6, 0.75, 1)
    mesh.materials.append(mat)


def game_locals(arm):
    """{bone: (translation in game units, rotation XYZ in degrees)} of the current frame."""
    out = {}
    for pb in arm.pose.bones:
        if pb.parent:
            m = S @ pb.parent.matrix.inverted() @ pb.matrix @ S.inverted()
        else:
            m = C.inverted() @ pb.matrix @ S.inverted()
        out[pb.name] = m
    return out


def apply_frames(arm, anim):
    """Keys a game animation ({"frames": n, "bones": {name: [[tx,ty,tz,rx,ry,rz], ...]}}) on the rig."""
    scene = bpy.context.scene
    n = anim["frames"]
    scene.frame_end = n - 1
    for f in range(n):
        scene.frame_set(f)
        for name in [b.name for b in arm.data.bones]:  # parents first
            pb = arm.pose.bones[name]
            track = anim["bones"].get(name)
            if not track:
                continue
            v = track[min(f, len(track) - 1)]
            local = scaled(local_matrix(v[:3], v[3:]))
            want = S.inverted() @ local @ S  # bone-to-parent, in Blender bone axes
            if pb.parent:
                pose = pb.parent.matrix @ want
            else:
                pose = C @ local @ S
            pb.matrix = pose
            bpy.context.view_layer.update()
            pb.keyframe_insert("location", frame=f)
            pb.keyframe_insert("rotation_euler", frame=f)


def bake(out_path):
    arm = bpy.data.objects.get(ARMATURE)
    if arm is None:
        raise SystemExit("there is no 'Mii' armature in this file")
    scene = bpy.context.scene
    start, end = scene.frame_start, scene.frame_end
    bones = {pb.name: [] for pb in arm.pose.bones}
    last = {}
    for f in range(start, end + 1):
        scene.frame_set(f)
        for name, m in game_locals(arm).items():
            e = m.to_euler("XYZ", last[name]) if name in last else m.to_euler("XYZ")
            last[name] = e
            t = m.translation / UNIT
            bones[name].append([round(t.x, 4), round(t.y, 4), round(t.z, 4),
                                round(math.degrees(e.x), 4), round(math.degrees(e.y), 4), round(math.degrees(e.z), 4)])
    json.dump({"frames": end - start + 1, "fps": scene.render.fps, "bones": bones}, open(out_path, "w"))
    print("RESULT", end - start + 1, "frames")


if __name__ == "__main__":
    args = sys.argv[sys.argv.index("--") + 1:]
    if args[0] == "rig":
        rig(*args[1:])
    elif args[0] == "bake":
        bake(args[1])
    elif args[0] == "model":
        model_rig(*args[1:])
    elif args[0] == "model_bake":
        model_bake(args[1])
