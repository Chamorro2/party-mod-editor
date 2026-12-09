"""Reads and writes the geometry (MDL0) of mr001/map.brres. Uses the standard library only."""
import struct


class Brres:
    def __init__(self, d):
        self.d = d

    def u32(self, o):
        return struct.unpack_from(">I", self.d, o)[0]

    def s32(self, o):
        return struct.unpack_from(">i", self.d, o)[0]

    def s16(self, o):
        return struct.unpack_from(">h", self.d, o)[0]

    def u16(self, o):
        return struct.unpack_from(">H", self.d, o)[0]

    def text(self, o):
        return bytes(self.d[o:o + self.u32(o - 4)]).decode("latin-1")

    def group(self, o):
        for i in range(1, self.u32(o + 4) + 1):
            e = o + 8 + i * 16
            yield self.text(o + self.s32(e + 8)), o + self.s32(e + 12)

    def models(self):
        m = self.d.find(b"MDL0")
        while m >= 0:
            if self.u32(m + 8) == 11:
                yield m
            m = self.d.find(b"MDL0", m + 4)

    def section(self, m, i):
        off = self.s32(m + 0x10 + 4 * i)
        return list(self.group(m + off)) if off else []

    def numbers(self, header, components):
        """A vertex or UV block as a list of tuples."""
        kind, divisor, stride = self.u32(header + 0x18), self.d[header + 0x1C], self.d[header + 0x1D]
        letter = "BbHhf"[kind]
        scale = 1 if kind == 4 else 1 / (1 << divisor)
        start = header + self.s32(header + 8)
        return [tuple(v * scale for v in struct.unpack_from(f">{components}{letter}", self.d, start + i * stride))
                for i in range(self.u16(header + 0x1E))]


def faces(b, obj, normals_per_vertex=1):
    """Triangles of an object: lists of corners (vertex index, uv index or None)."""
    lo, hi = b.u32(obj + 0x0C), b.u32(obj + 0x10)
    fields = []  # (what it is, bytes)
    fields += [("mtx", 1)] * bin(lo & 0x1FF).count("1")
    kinds = [("pos", lo >> 9 & 3), ("nrm", lo >> 11 & 3), ("c0", lo >> 13 & 3), ("c1", lo >> 15 & 3)]
    kinds += [(f"uv{i}", hi >> 2 * i & 3) for i in range(8)]
    for what, t in kinds:
        if t == 1:
            raise ValueError("direct data")
        if t:
            fields += [(what, t - 1)] * (normals_per_vertex if what == "nrm" else 1)
    pos = obj + 0x24 + b.s32(obj + 0x2C)
    end = pos + b.u32(obj + 0x28)
    triangles = []
    while pos < end:
        command = b.d[pos]
        pos += 1
        if command == 0:
            continue
        if command in (0x20, 0x28, 0x30, 0x38):
            pos += 4
            continue
        shape = command & 0xF8
        if shape not in (0x80, 0x90, 0x98, 0xA0):
            raise ValueError(f"unknown command {command:#x}")
        n = b.u16(pos)
        pos += 2
        v = []
        for _ in range(n):
            corner = {}
            for what, length in fields:
                corner[what] = int.from_bytes(b.d[pos:pos + length], "big")
                pos += length
            v.append((corner["pos"], corner.get("uv0")))
        if shape == 0x90:
            triangles += [v[i:i + 3] for i in range(0, n - 2, 3)]
        elif shape == 0x98:
            triangles += [[v[i], v[i + 1], v[i + 2]] if i % 2 == 0 else [v[i + 1], v[i], v[i + 2]]
                          for i in range(n - 2)]
        elif shape == 0xA0:
            triangles += [[v[0], v[i], v[i + 1]] for i in range(1, n - 1)]
        else:
            for i in range(0, n - 3, 4):
                triangles += [[v[i], v[i + 1], v[i + 2]], [v[i], v[i + 2], v[i + 3]]]
    return triangles


def object_materials(b, m):
    """object index -> textures of its material."""
    layers = []
    for _, mat in b.section(m, 8):
        base = mat + b.s32(mat + 0x30)
        layers.append([b.text(base + i * 0x34 + b.s32(base + i * 0x34)) for i in range(b.u32(mat + 0x2C))])
    res = {}
    for name, o in b.section(m, 0):
        if not name.startswith("Draw"):
            continue
        while b.d[o] == 4:
            res[b.u16(o + 3)] = layers[b.u16(o + 1)]  # (material, object)
            o += 8
    return res


def pieces(raw):
    """The editable pieces of the scenery. Returns (pieces, number of objects that can't be edited)."""
    b = Brres(raw)
    res, skipped = {}, 0
    for m in b.models():
        bones = b.section(m, 1)
        if not bones:
            continue
        model = bones[0][0]
        by_node = {b.u32(o + 0x10): (n, o) for n, o in bones}
        vsets, uvsets = b.section(m, 2), b.section(m, 5)
        textures = object_materials(b, m)
        for i, (_, obj) in enumerate(b.section(m, 10)):
            node = b.s32(obj + 8)
            if node not in by_node:
                skipped += 1  # skinned pieces (ropes, etc.)
                continue
            vi, ui = b.s16(obj + 0x48), b.s16(obj + 0x50)
            vheader = vsets[vi][1]
            comps = 3 if b.u32(vheader + 0x14) else 2
            try:
                tris = faces(b, obj)
                assert all(c[0] < b.u16(vheader + 0x1E) for t in tris for c in t)
            except (ValueError, KeyError, IndexError, AssertionError):
                try:
                    tris = faces(b, obj, 3)
                except (ValueError, KeyError, IndexError):
                    skipped += 1
                    continue
            key = (m, vi, node)
            if key not in res:
                bone, bo = by_node[node]
                res[key] = {
                    "model": model, "bone": bone, "vset": vi, "node": node,
                    "matrix": struct.unpack_from(">12f", raw, bo + 0x70),
                    "verts": [v + (0.0,) * (3 - comps) for v in b.numbers(vheader, comps)],
                    "components": comps, "header": vheader, "parts": [],
                }
            uv = b.numbers(uvsets[ui][1], 2 if b.u32(uvsets[ui][1] + 0x14) else 1) if ui >= 0 else None
            res[key]["parts"].append({"faces": tris, "uv": uv, "textures": textures.get(i, [])})
    result = list(res.values())
    times = {}
    for p in result:
        times[p["header"]] = times.get(p["header"], 0) + 1
    for p in result:
        p["repeated"] = times[p["header"]]
        p["id"] = f"{p['model']}|{p['vset']}|{p['node']}"
    return result, skipped


def spaces(raw):
    """(name, type, world position) of each space."""
    b = Brres(raw)
    for m in b.models():
        bones = b.section(m, 1)
        if not any(n == "masu_data" for n, _ in bones):
            continue
        for name, o in bones:
            if b.s32(o + 0x6C):
                data = dict(b.group(o + b.s32(o + 0x6C) + 4))
                if "ms_type" in data:
                    e = data["ms_type"]
                    mat = struct.unpack_from(">12f", raw, o + 0x70)
                    yield name, b.s32(e + b.s32(e + 4)), (mat[3], mat[7], mat[11])


def apply(raw, changes):
    """changes: piece id -> list of new vertices. Writes into the bytearray."""
    b = Brres(raw)
    result, _ = pieces(bytes(raw))
    done = {}
    for p in result:
        new = changes.get(p["id"])
        if new is None:
            continue
        header, comps = p["header"], p["components"]
        if len(new) != len(p["verts"]):
            raise SystemExit(f"{p['bone']}: it has {len(new)} vertices and it had {len(p['verts'])}. "
                             "You can't add or delete vertices in Blender.")
        if header in done:
            if done[header] != new:
                print(f"warning: {p['bone']} is a repeated piece and you changed it in two ways; the first one wins")
            continue
        done[header] = new
        kind, divisor, stride = b.u32(header + 0x18), raw[header + 0x1C], raw[header + 0x1D]
        start = header + b.s32(header + 8)
        for i, v in enumerate(new):
            if kind == 4:
                struct.pack_into(f">{comps}f", raw, start + i * stride, *v[:comps])
            else:
                struct.pack_into(f">{comps}{'BbHh'[kind]}", raw, start + i * stride,
                                 *(round(x * (1 << divisor)) for x in v[:comps]))
        for k in range(comps):  # bounding box the game uses to know whether the piece is visible
            struct.pack_into(">f", raw, header + 0x20 + 4 * k, min(v[k] for v in new))
            struct.pack_into(">f", raw, header + 0x2C + 4 * k, max(v[k] for v in new))
    return len(done)
