"""New spaces: copies a board space (bone + its "connect", mesh and material) inside map.brres.

project.json:
  "added": [{"name": "msh73", "template": "msh5", "pos": [x, y, z], "target": "msh6"}, ...]
The type and the path of each new space go in "spaces" and "links", like the others.

How it works without breaking anything: nothing original moves. Everything new (bones, meshes, materials,
names and the enlarged dictionaries) is written at the end of the file, and the model points there (the
format's offsets are relative, so they can point past the end of the model).
"""
import re
import struct

from geometry import Brres
from spaces import Bone, _write_bone

MAX_NEW = 40


# --- nw4r dictionaries (patricia tree) ---
def _bit(name, ref):
    i = ref >> 3
    return (name[i] >> (ref & 7)) & 1 if i < len(name) else 0


def _difference(a, b):
    """The highest bit where two names differ."""
    for i in range(max(len(a), len(b)) - 1, -1, -1):
        x = (a[i] if i < len(a) else 0) ^ (b[i] if i < len(b) else 0)
        if x:
            return (i << 3) | (x.bit_length() - 1)
    raise ValueError("repeated name")


def patricia_tree(names):
    """List of (ref, left, right) for entry 0 (root) and each name, in order."""
    nb = [b""] + [n.encode("latin-1") for n in names]
    e = [[0xFFFF, 0, 0]]
    for k in range(1, len(nb)):
        new = nb[k]
        prev, cur = 0, e[0][1]
        while e[prev][0] > e[cur][0]:
            prev, cur = cur, (e[cur][2] if _bit(new, e[cur][0]) else e[cur][1])
        ref = _difference(new, nb[cur])
        prev, cur = 0, e[0][1]
        while e[prev][0] > e[cur][0] and e[cur][0] > ref:
            prev, cur = cur, (e[cur][2] if _bit(new, e[cur][0]) else e[cur][1])
        e.append([ref, cur, k] if _bit(new, ref) else [ref, k, cur])
        if prev == 0:
            e[0][1] = k
        elif _bit(new, e[prev][0]):
            e[prev][2] = k
        else:
            e[prev][1] = k
    return e


class Writer:
    """The file with a new area at the end, aligned to 32 bytes."""

    def __init__(self, raw):
        self.d = bytearray(raw)
        self.names = {}

    def align(self, a=32):
        self.d += bytes(-len(self.d) % a)

    def put(self, data, a=32):
        self.align(a)
        o = len(self.d)
        self.d += data
        return o

    def name(self, text):
        """A brres-style name (length in front). Returns the offset of the text."""
        if text not in self.names:
            t = text.encode("latin-1")
            self.align(4)
            self.d += struct.pack(">I", len(t)) + t + b"\0"
            self.names[text] = len(self.d) - len(t) - 1
        return self.names[text]

    def rel(self, field, base, target):
        struct.pack_into(">i", self.d, field, target - base)

    def dictionary(self, entries):
        """entries: [(name, offset of the data)] -> offset of the new dictionary."""
        e = patricia_tree([n for n, _ in entries])
        g = self.put(bytes(8 + 16 * len(e)), 4)
        struct.pack_into(">II", self.d, g, 8 + 16 * len(e), len(entries))
        for i, (ref, left, right) in enumerate(e):
            struct.pack_into(">HHHH", self.d, g + 8 + 16 * i, ref, 0, left, right)
        for i, (n, data) in enumerate(entries, 1):
            self.rel(g + 8 + 16 * i + 8, g, self.name(n))
            self.rel(g + 8 + 16 * i + 12, g, data)
        return g


def copy_block(w, source, length, fields):
    """Copies a block to the end; fields (offset, base) that point outside it are fixed."""
    new = w.put(bytes(w.d[source:source + length]))
    for field, base in fields:
        value = struct.unpack_from(">i", w.d, source + field)[0]
        if value == 0:
            continue
        target = source + base + value
        if not source <= target < source + length:
            w.rel(new + field, new + base, target)
    return new


def _user_data_fields(b, bone):
    """Fields with offsets inside a bone's user data (relative to the bone)."""
    ud = bone + b.s32(bone + 0x6C)
    g = ud + 4
    fields = []
    for i in range(1, b.u32(g + 4) + 1):
        ent = g + 8 + 16 * i
        fields += [(ent + 8 - bone, g - bone), (ent + 12 - bone, g - bone)]
        v = g + b.s32(ent + 12)
        fields += [(v + 4 - bone, v - bone), (v + 0x10 - bone, v - bone)]
    return fields


def add(raw, project):
    """Returns the file with the project's new spaces (or the same one if there are none)."""
    added = project.get("added", [])
    if not added:
        return raw
    if len(added) > MAX_NEW:
        raise ValueError(f"{MAX_NEW} new spaces at most")
    b = Brres(raw)
    w = Writer(raw)
    by_model = {}
    for nv in added:
        for m in b.models():
            if any(n == nv["template"] for n, _ in b.section(m, 1)) and any(n == "masu_data" for n, _ in b.section(m, 1)):
                by_model.setdefault(m, []).append(nv)
                break
        else:
            raise ValueError(f"space {nv['template']} doesn't exist, so it can't be copied")
    every = {n for m in b.models() for i in (1, 8, 10) for n, _ in b.section(m, i)}
    for nv in added:
        if nv["name"] in every:
            raise ValueError(f"there is already something called {nv['name']}")
        every.add(nv["name"])
    links = {}
    for m, items in by_model.items():
        links.update(_add_to_model(w, Brres(w.d), m, items))
    struct.pack_into(">I", w.d, 8, len(w.d))  # size of the brres
    # position of each new space, and its "connect" on top of the space it goes to
    b = Brres(w.d)
    for m, items in by_model.items():
        bones = dict(b.section(m, 1))
        for nv in items:
            if nv.get("pos"):
                _move(w.d, b, bones[nv["name"]], nv["pos"])
        for nv in items:
            target = bones.get(nv.get("target"))
            if target is None or "ms_type" not in Bone(b, target, "").data:
                raise ValueError(f"{nv['name']}: it can't go to {nv.get('target')}")
            _move(w.d, b, bones[links[nv["name"]]], struct.unpack_from(">12f", w.d, target + 0x70)[3::4])
    return bytes(w.d)


def create(original, project, after):
    """Puts a new space between 'after' and the space it went to. Returns its name."""
    import spaces

    board = add(original, project)
    board_spaces = spaces.read(board)
    a = board_spaces.get(after)
    if a is None:
        raise ValueError(f"space {after} doesn't exist")
    if not a["options"] or after not in copyable(board):
        raise ValueError("this space can't be copied: pick a normal space with a single path")
    added = project.setdefault("added", [])
    if len(added) >= MAX_NEW:
        raise ValueError(f"{MAX_NEW} new spaces at most")
    link = a["links"][0]
    wanted = project.setdefault("links", {})
    b = wanted.get(link["name"], link["target"])
    pos = lambda n: project.get("spaces", {}).get(n, {}).get("pos") or board_spaces[n]["pos"]
    pa, pb = pos(after), pos(b)
    # halfway, a little to one side so it can be seen
    dx, dz = pb[0] - pa[0], pb[2] - pa[2]
    length = max((dx * dx + dz * dz) ** 0.5, 1)
    centre = [(x + y) / 2 for x, y in zip(pa, pb)]
    side = min(160.0, length * 0.5)
    new_pos = [round(centre[0] - dz / length * side, 1), round(centre[1], 1), round(centre[2] + dx / length * side, 1)]
    template = next((nv["template"] for nv in added if nv["name"] == after), after)
    name = free_name(original, project, template)
    added.append({"name": name, "template": template, "pos": new_pos, "target": b})
    wanted[link["name"]] = name
    if 0 in a["options"]:
        project.setdefault("spaces", {})[name] = {"type": 0}
    return name


def delete(original, project, name):
    """Removes a new space; the spaces that went to it now go where it went."""
    import spaces

    added = project.get("added", [])
    nv = next((x for x in added if x["name"] == name), None)
    if nv is None:
        raise ValueError("only new spaces can be deleted")
    board_spaces = spaces.read(add(original, project))
    wanted = project.setdefault("links", {})
    own = board_spaces[name]["links"][0]["name"]
    following = wanted.pop(own, nv["target"])
    added.remove(nv)
    project.get("spaces", {}).pop(name, None)
    for c in board_spaces.values():  # whoever went to it
        for k in c["links"]:
            if wanted.get(k["name"], k["target"]) == name:
                wanted[k["name"]] = following
    for x in added:
        if x["target"] == name:
            x["target"] = following


def _move(raw, b, o, pos):
    world = list(struct.unpack_from(">12f", raw, o + 0x70))
    world[3], world[7], world[11] = pos
    _write_bone(raw, b, o, world)


def copyable(raw):
    """Spaces that can be copied: with their own material and a single path."""
    b = Brres(raw)
    res = set()
    for m in b.models():
        bones = b.section(m, 1)
        if not any(n == "masu_data" for n, _ in bones):
            continue
        draws, o = [], dict(b.section(m, 0))["DrawXlu"]
        while raw[o] == 4:
            draws.append(struct.unpack_from(">HHHB", raw, o + 1))
            o += 8
        uses = {}
        for e in draws:
            uses[e[0]] = uses.get(e[0], 0) + 1
        own = {e[2] for e in draws if uses[e[0]] == 1}
        children = {}
        for n, o in bones:
            if b.s32(o + 0x5C):
                children[o + b.s32(o + 0x5C)] = children.get(o + b.s32(o + 0x5C), 0) + 1
        for n, o in bones:
            if b.u32(o + 0x0C) in own and children.get(o) == 1:
                res.add(n)
    return res


def free_name(raw, project, template):
    """Name for a new space copied from 'template' (msh + a free number in its zone)."""
    b = Brres(raw)
    used = {n for m in b.models() for i in (1, 8, 10) for n, _ in b.section(m, i)}
    used |= {nv["name"] for nv in project.get("added", [])}
    number = lambda n: int(n[3:]) if re.fullmatch(r"msh\d+", n) else 0
    every = {number(n) for n in used} - {0}
    # the island uses msh1-72 and the cave msh101-108: each zone keeps its own numbering
    zone = [x for x in every if (x >= 100) == (number(template) >= 100)]
    n = max(zone) + 1
    while n in every:
        n += 1
    return f"msh{n}"


def _unique(name, used):
    """The name, or with _2, _3... if it already exists."""
    n, i = name, 2
    while n in used:
        n, i = f"{name}_{i}", i + 1
    return n


def _add_to_model(w, b, m, items):
    raw = w.d
    sec = lambda i: b.section(m, i)
    bones = sec(1)
    bone_at = dict(bones)
    info = m + 0x10 + 14 * 4 + 4
    drawn = b.u32(info + 0x1C)
    table = info + b.s32(info + 0x24)
    mtx_to_bone = list(struct.unpack_from(f">{b.u32(table)}i", raw, table + 4))
    draw_list = dict(sec(0))["DrawXlu"]
    node_tree = dict(sec(0))["NodeTree"]
    draws = []
    o = draw_list
    while raw[o] == 4:
        draws.append(list(struct.unpack_from(">HHHB", raw, o + 1)))
        o += 8
    nodes = []
    o = node_tree
    while raw[o] == 2:
        nodes.append(list(struct.unpack_from(">HH", raw, o + 1)))
        o += 5
    materials, objects, shaders = sec(8), sec(10), sec(9)
    k = len(items)
    # the matrices that are drawn go first: the rest move k places
    shift = lambda mtx: mtx + k if mtx >= drawn else mtx
    for n, o in bones:
        struct.pack_into(">I", raw, o + 0x10, shift(b.u32(o + 0x10)))
    nodes = [[h, shift(p)] for h, p in nodes]
    new_mtx = mtx_to_bone[:drawn] + [None] * k + mtx_to_bone[drawn:]
    n_bones, n_mats, n_objs = len(bones), len(materials), len(objects)
    extra_bones, extra_mats, extra_objs, extra_shaders = [], [], [], []
    links = {}
    # links of each texture: (material, layer), relative to the start of its list
    textures = {n: [[t + v for v in struct.unpack_from(">ii", raw, t + 4 + 8 * i)] for i in range(b.u32(t))]
                for n, t in sec(11)}
    for j, nv in enumerate(items):
        tpl = bone_at[nv["template"]]
        entry = next((e for e in draws if e[2] == b.u32(tpl + 0x0C)), None)
        if entry is None or sum(e[0] == entry[0] for e in draws) != 1:
            raise ValueError(f"{nv['template']} can't be copied (it has no material of its own)")
        children = [(n, o) for n, o in bones if b.s32(o + 0x5C) and o + b.s32(o + 0x5C) == tpl]
        if len(children) != 1:
            raise ValueError(f"{nv['template']} can't be copied (it has {len(children)} paths)")
        number = nv["name"][3:]
        idx_b, idx_c = n_bones + 2 * j, n_bones + 2 * j + 1
        mtx_b, mtx_c = drawn + j, len(new_mtx)
        new_mtx[mtx_b] = idx_b
        new_mtx.append(idx_c)
        # bone of the space (with its user data) and its "connect"
        h = copy_block(w, tpl, b.u32(tpl), [(4, 0), (8, 0), (0x5C, 0)] + _user_data_fields(b, tpl))
        cn, co = children[0]
        c = copy_block(w, co, b.u32(co), [(4, 0), (8, 0)])
        link = _unique(re.sub(r"\d+$", "", cn) + number, [n for n, _ in bones + extra_bones])
        w.rel(h + 8, h, w.name(nv["name"]))
        w.rel(c + 8, c, w.name(link))
        struct.pack_into(">II", raw, h + 0x0C, idx_b, mtx_b)
        struct.pack_into(">II", raw, c + 0x0C, idx_c, mtx_c)
        parent = tpl + b.s32(tpl + 0x5C)
        w.rel(c + 0x5C, c, h)
        w.rel(h + 0x60, h, c)
        for field in (0x60, 0x64, 0x68):
            struct.pack_into(">i", raw, c + field, 0)
        # at the end of the parent's list of siblings
        last = parent + b.s32(parent + 0x60)
        while b.s32(last + 0x64):
            last += b.s32(last + 0x64)
        w.rel(last + 0x64, last, h)
        w.rel(h + 0x68, h, last)
        struct.pack_into(">i", raw, h + 0x64, 0)
        b = Brres(raw)
        extra_bones += [(nv["name"], h), (link, c)]
        links[nv["name"]] = link
        nodes += [[idx_b, b.u32(parent + 0x10)], [idx_c, mtx_b]]
        # its own material (the game changes its texture depending on the type)
        mat = dict((i, o) for i, (_, o) in enumerate(materials))[entry[0]]
        layers = mat + b.s32(mat + 0x30)
        fields = [(4, 0), (8, 0), (0x28, 0)]
        for i in range(b.u32(mat + 0x2C)):
            fields += [(layers - mat + i * 0x34, layers - mat + i * 0x34),
                       (layers - mat + i * 0x34 + 4, layers - mat + i * 0x34)]
        mt = copy_block(w, mat, b.u32(mat), fields)
        mat_name = _unique(re.sub(r"\d+$", "", materials[entry[0]][0]) + number,
                           [n for n, _ in materials + extra_mats])
        w.rel(mt + 8, mt, w.name(mat_name))
        struct.pack_into(">I", raw, mt + 0x0C, n_mats + j)
        for i in range(b.u32(mat + 0x2C)):
            layer = layers + i * 0x34
            tex = b.text(layer + b.s32(layer))
            textures.setdefault(tex, []).append([mt, mt + (layer - mat)])
        extra_mats.append((mat_name, mt))
        extra_shaders.append((mat_name, mat + b.s32(mat + 0x28)))
        # the mesh (it shares the vertices with the template)
        ob = objects[entry[1]][1]
        no = copy_block(w, ob, b.u32(ob), [(4, 0), (0x38, 0)])
        obj_name = f"polygon{n_objs + j}"
        w.rel(no + 0x38, no, w.name(obj_name))
        struct.pack_into(">i", raw, no + 8, mtx_b)
        struct.pack_into(">I", raw, no + 0x3C, n_objs + j)
        extra_objs.append((obj_name, no))
        draws.append([n_mats + j, n_objs + j, idx_b, entry[3]])
        b = Brres(raw)
    for _, o in extra_bones + extra_mats + extra_objs:  # their "model" is this one
        w.rel(o + 4, o, m)
    # new sections
    nt = w.put(b"".join(b"\x02" + struct.pack(">HH", *x) for x in nodes) + b"\x01", 4)
    dx = w.put(b"".join(b"\x04" + struct.pack(">HHHB", *x) for x in draws) + b"\x01", 4)
    sec0 = [(n, {"NodeTree": nt, "DrawXlu": dx}.get(n, o)) for n, o in sec(0)]
    new_sections = {0: sec0, 1: bones + extra_bones, 8: materials + extra_mats,
                    9: shaders + extra_shaders, 10: objects + extra_objs}
    texture_links = []
    for n, users in textures.items():
        t = w.put(bytes(4 + 8 * len(users)), 4)
        struct.pack_into(">I", raw, t, len(users))
        for i, (a, c) in enumerate(users):
            struct.pack_into(">ii", raw, t + 4 + 8 * i, a - t, c - t)
        texture_links.append((n, t))
    new_sections[11] = texture_links
    for i, entries in new_sections.items():
        w.rel(m + 0x10 + 4 * i, m, w.dictionary(entries))
    tb = w.put(struct.pack(f">I{len(new_mtx)}i", len(new_mtx), *new_mtx), 4)
    w.rel(info + 0x24, info, tb)
    struct.pack_into(">I", raw, info + 0x1C, drawn + k)
    return links
