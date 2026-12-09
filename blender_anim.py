"""Runs inside Blender (anims.py calls it). Two jobs:

  blender --background --python blender_anim.py -- rig  skeleton.json out.blend [start.json]
      makes a .blend with the Mii's skeleton (the "Mii" armature) and a simple mannequin to pose.
      start.json (optional): the frames of a game animation to start from.
  blender --background file.blend --python blender_anim.py -- bake out.json
      reads the animation back: every bone's local position and rotation in every frame, the way the
      game stores them (CHR0: game units, degrees, X then Y then Z).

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
    bones = json.load(open(skeleton_path, encoding="utf-8"))["bones"]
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

    mannequin(arm, bones, world)
    if start_path:
        apply_frames(arm, json.load(open(start_path, encoding="utf-8")))
    bpy.ops.wm.save_as_mainfile(filepath=out_path)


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
