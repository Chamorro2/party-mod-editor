"""Lee y escribe la geometria (MDL0) de mr001/map.brres. Solo usa la libreria estandar."""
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

    def texto(self, o):
        return bytes(self.d[o:o + self.u32(o - 4)]).decode("latin-1")

    def grupo(self, o):
        for i in range(1, self.u32(o + 4) + 1):
            e = o + 8 + i * 16
            yield self.texto(o + self.s32(e + 8)), o + self.s32(e + 12)

    def modelos(self):
        m = self.d.find(b"MDL0")
        while m >= 0:
            if self.u32(m + 8) == 11:
                yield m
            m = self.d.find(b"MDL0", m + 4)

    def seccion(self, m, i):
        off = self.s32(m + 0x10 + 4 * i)
        return list(self.grupo(m + off)) if off else []

    def numeros(self, cabecera, componentes):
        """Un bloque de vertices o de UV como lista de tuplas."""
        tipo, divisor, paso = self.u32(cabecera + 0x18), self.d[cabecera + 0x1C], self.d[cabecera + 0x1D]
        letra = "BbHhf"[tipo]
        escala = 1 if tipo == 4 else 1 / (1 << divisor)
        inicio = cabecera + self.s32(cabecera + 8)
        return [tuple(v * escala for v in struct.unpack_from(f">{componentes}{letra}", self.d, inicio + i * paso))
                for i in range(self.u16(cabecera + 0x1E))]


def caras(b, obj, normales_por_vertice=1):
    """Triangulos de un objeto: listas de esquinas (indice de vertice, indice de uv o None)."""
    lo, hi = b.u32(obj + 0x0C), b.u32(obj + 0x10)
    campos = []  # (que es, bytes)
    campos += [("mtx", 1)] * bin(lo & 0x1FF).count("1")
    tipos = [("pos", lo >> 9 & 3), ("nrm", lo >> 11 & 3), ("c0", lo >> 13 & 3), ("c1", lo >> 15 & 3)]
    tipos += [(f"uv{i}", hi >> 2 * i & 3) for i in range(8)]
    for que, t in tipos:
        if t == 1:
            raise ValueError("datos directos")
        if t:
            campos += [(que, t - 1)] * (normales_por_vertice if que == "nrm" else 1)
    pos = obj + 0x24 + b.s32(obj + 0x2C)
    fin = pos + b.u32(obj + 0x28)
    triangulos = []
    while pos < fin:
        orden = b.d[pos]
        pos += 1
        if orden == 0:
            continue
        if orden in (0x20, 0x28, 0x30, 0x38):
            pos += 4
            continue
        forma = orden & 0xF8
        if forma not in (0x80, 0x90, 0x98, 0xA0):
            raise ValueError(f"orden desconocida {orden:#x}")
        n = b.u16(pos)
        pos += 2
        v = []
        for _ in range(n):
            esquina = {}
            for que, largo in campos:
                esquina[que] = int.from_bytes(b.d[pos:pos + largo], "big")
                pos += largo
            v.append((esquina["pos"], esquina.get("uv0")))
        if forma == 0x90:
            triangulos += [v[i:i + 3] for i in range(0, n - 2, 3)]
        elif forma == 0x98:
            triangulos += [[v[i], v[i + 1], v[i + 2]] if i % 2 == 0 else [v[i + 1], v[i], v[i + 2]]
                           for i in range(n - 2)]
        elif forma == 0xA0:
            triangulos += [[v[0], v[i], v[i + 1]] for i in range(1, n - 1)]
        else:
            for i in range(0, n - 3, 4):
                triangulos += [[v[i], v[i + 1], v[i + 2]], [v[i], v[i + 2], v[i + 3]]]
    return triangulos


def materiales_de_objetos(b, m):
    """indice de objeto -> texturas de su material."""
    capas = []
    for _, mat in b.seccion(m, 8):
        base = mat + b.s32(mat + 0x30)
        capas.append([b.texto(base + i * 0x34 + b.s32(base + i * 0x34)) for i in range(b.u32(mat + 0x2C))])
    res = {}
    for nombre, o in b.seccion(m, 0):
        if not nombre.startswith("Draw"):
            continue
        while b.d[o] == 4:
            res[b.u16(o + 3)] = capas[b.u16(o + 1)]  # (material, objeto)
            o += 8
    return res


def piezas(raw):
    """Las piezas editables del escenario. Devuelve (piezas, objetos que no se pueden editar)."""
    b = Brres(raw)
    res, saltados = {}, 0
    for m in b.modelos():
        huesos = b.seccion(m, 1)
        if not huesos:
            continue
        modelo = huesos[0][0]
        por_nodo = {b.u32(o + 0x10): (n, o) for n, o in huesos}
        vsets, uvsets = b.seccion(m, 2), b.seccion(m, 5)
        texturas = materiales_de_objetos(b, m)
        for i, (_, obj) in enumerate(b.seccion(m, 10)):
            nodo = b.s32(obj + 8)
            if nodo not in por_nodo:
                saltados += 1  # piezas con esqueleto (cuerdas, etc.)
                continue
            vi, ui = b.s16(obj + 0x48), b.s16(obj + 0x50)
            vcab = vsets[vi][1]
            comps = 3 if b.u32(vcab + 0x14) else 2
            try:
                tris = caras(b, obj)
                assert all(c[0] < b.u16(vcab + 0x1E) for t in tris for c in t)
            except (ValueError, KeyError, IndexError, AssertionError):
                try:
                    tris = caras(b, obj, 3)
                except (ValueError, KeyError, IndexError):
                    saltados += 1
                    continue
            clave = (m, vi, nodo)
            if clave not in res:
                hueso, ho = por_nodo[nodo]
                res[clave] = {
                    "modelo": modelo, "hueso": hueso, "vset": vi, "nodo": nodo,
                    "matriz": struct.unpack_from(">12f", raw, ho + 0x70),
                    "verts": [v + (0.0,) * (3 - comps) for v in b.numeros(vcab, comps)],
                    "componentes": comps, "cabecera": vcab, "partes": [],
                }
            uv = b.numeros(uvsets[ui][1], 2 if b.u32(uvsets[ui][1] + 0x14) else 1) if ui >= 0 else None
            res[clave]["partes"].append({"caras": tris, "uv": uv, "texturas": texturas.get(i, [])})
    lista = list(res.values())
    veces = {}
    for p in lista:
        veces[p["cabecera"]] = veces.get(p["cabecera"], 0) + 1
    for p in lista:
        p["repetida"] = veces[p["cabecera"]]
        p["id"] = f"{p['modelo']}|{p['vset']}|{p['nodo']}"
    return lista, saltados


def casillas(raw):
    """(nombre, tipo, posicion en el mundo) de cada casilla."""
    b = Brres(raw)
    for m in b.modelos():
        huesos = b.seccion(m, 1)
        if not any(n == "masu_data" for n, _ in huesos):
            continue
        for nombre, o in huesos:
            if b.s32(o + 0x6C):
                datos = dict(b.grupo(o + b.s32(o + 0x6C) + 4))
                if "ms_type" in datos:
                    e = datos["ms_type"]
                    mat = struct.unpack_from(">12f", raw, o + 0x70)
                    yield nombre, b.s32(e + b.s32(e + 4)), (mat[3], mat[7], mat[11])


def aplicar(raw, cambios):
    """cambios: id de pieza -> lista de vertices nuevos. Escribe en el bytearray."""
    b = Brres(raw)
    lista, _ = piezas(bytes(raw))
    hechas = {}
    for p in lista:
        nuevos = cambios.get(p["id"])
        if nuevos is None:
            continue
        cab, comps = p["cabecera"], p["componentes"]
        if len(nuevos) != len(p["verts"]):
            raise SystemExit(f"{p['hueso']}: tiene {len(nuevos)} vertices y tenia {len(p['verts'])}. "
                             "En Blender no se pueden anadir ni borrar vertices.")
        if cab in hechas:
            if hechas[cab] != nuevos:
                print(f"aviso: {p['hueso']} es una pieza repetida y la has cambiado de dos formas; vale la primera")
            continue
        hechas[cab] = nuevos
        tipo, divisor, paso = b.u32(cab + 0x18), raw[cab + 0x1C], raw[cab + 0x1D]
        inicio = cab + b.s32(cab + 8)
        for i, v in enumerate(nuevos):
            if tipo == 4:
                struct.pack_into(f">{comps}f", raw, inicio + i * paso, *v[:comps])
            else:
                struct.pack_into(f">{comps}{'BbHh'[tipo]}", raw, inicio + i * paso,
                                 *(round(x * (1 << divisor)) for x in v[:comps]))
        for k in range(comps):  # caja que usa el juego para saber si la pieza se ve
            struct.pack_into(">f", raw, cab + 0x20 + 4 * k, min(v[k] for v in nuevos))
            struct.pack_into(">f", raw, cab + 0x2C + 4 * k, max(v[k] for v in nuevos))
    return len(hechas)
