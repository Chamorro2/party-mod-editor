"""Casillas nuevas: copia una casilla del tablero (hueso + su "connect", malla y material) dentro de map.brres.

proyecto.json:
  "nuevas": [{"nombre": "msh73", "plantilla": "msh5"}, ...]
La posicion, el tipo y el camino de cada casilla nueva van en "casillas" y "conexiones", como las demas.

Como se hace sin romper nada: lo original no se mueve. Todo lo nuevo (huesos, mallas, materiales, nombres y
los diccionarios ampliados) se escribe al final del archivo, y el modelo apunta alli (las direcciones del
formato son relativas, asi que pueden apuntar mas alla del final del modelo).
"""
import re
import struct

from editor_casillas import Hueso, _escribir_hueso
from modelo import Brres

MAXIMO = 40


# --- diccionarios de nw4r (arbol patricia) ---
def _bit(nombre, ref):
    i = ref >> 3
    return (nombre[i] >> (ref & 7)) & 1 if i < len(nombre) else 0


def _diferencia(a, b):
    """El bit mas alto en el que se diferencian dos nombres."""
    for i in range(max(len(a), len(b)) - 1, -1, -1):
        x = (a[i] if i < len(a) else 0) ^ (b[i] if i < len(b) else 0)
        if x:
            return (i << 3) | (x.bit_length() - 1)
    raise ValueError("nombre repetido")


def arbol(nombres):
    """Lista de (ref, izquierda, derecha) para la entrada 0 (raiz) y cada nombre, en orden."""
    nb = [b""] + [n.encode("latin-1") for n in nombres]
    e = [[0xFFFF, 0, 0]]
    for k in range(1, len(nb)):
        nuevo = nb[k]
        prev, cur = 0, e[0][1]
        while e[prev][0] > e[cur][0]:
            prev, cur = cur, (e[cur][2] if _bit(nuevo, e[cur][0]) else e[cur][1])
        ref = _diferencia(nuevo, nb[cur])
        prev, cur = 0, e[0][1]
        while e[prev][0] > e[cur][0] and e[cur][0] > ref:
            prev, cur = cur, (e[cur][2] if _bit(nuevo, e[cur][0]) else e[cur][1])
        e.append([ref, cur, k] if _bit(nuevo, ref) else [ref, k, cur])
        if prev == 0:
            e[0][1] = k
        elif _bit(nuevo, e[prev][0]):
            e[prev][2] = k
        else:
            e[prev][1] = k
    return e


class Escritor:
    """El archivo con una zona nueva al final, alineada a 32 bytes."""

    def __init__(self, raw):
        self.d = bytearray(raw)
        self.nombres = {}

    def alinear(self, a=32):
        self.d += bytes(-len(self.d) % a)

    def poner(self, datos, a=32):
        self.alinear(a)
        o = len(self.d)
        self.d += datos
        return o

    def nombre(self, texto):
        """Un nombre al estilo brres (longitud delante). Devuelve la direccion del texto."""
        if texto not in self.nombres:
            t = texto.encode("latin-1")
            self.alinear(4)
            self.d += struct.pack(">I", len(t)) + t + b"\0"
            self.nombres[texto] = len(self.d) - len(t) - 1
        return self.nombres[texto]

    def rel(self, campo, base, destino):
        struct.pack_into(">i", self.d, campo, destino - base)

    def diccionario(self, entradas):
        """entradas: [(nombre, direccion de los datos)] -> direccion del diccionario nuevo."""
        e = arbol([n for n, _ in entradas])
        g = self.poner(bytes(8 + 16 * len(e)), 4)
        struct.pack_into(">II", self.d, g, 8 + 16 * len(e), len(entradas))
        for i, (ref, izq, der) in enumerate(e):
            struct.pack_into(">HHHH", self.d, g + 8 + 16 * i, ref, 0, izq, der)
        for i, (n, datos) in enumerate(entradas, 1):
            self.rel(g + 8 + 16 * i + 8, g, self.nombre(n))
            self.rel(g + 8 + 16 * i + 12, g, datos)
        return g


def copiar(w, origen, largo, campos):
    """Copia un bloque al final; los campos (desplazamiento, base) que apuntan fuera se corrigen."""
    nuevo = w.poner(bytes(w.d[origen:origen + largo]))
    for campo, base in campos:
        valor = struct.unpack_from(">i", w.d, origen + campo)[0]
        if valor == 0:
            continue
        destino = origen + base + valor
        if not origen <= destino < origen + largo:
            w.rel(nuevo + campo, nuevo + base, destino)
    return nuevo


def _campos_datos_usuario(b, hueso):
    """Campos con direcciones dentro de los datos de usuario de un hueso (relativos al hueso)."""
    ud = hueso + b.s32(hueso + 0x6C)
    g = ud + 4
    campos = []
    for i in range(1, b.u32(g + 4) + 1):
        ent = g + 8 + 16 * i
        campos += [(ent + 8 - hueso, g - hueso), (ent + 12 - hueso, g - hueso)]
        v = g + b.s32(ent + 12)
        campos += [(v + 4 - hueso, v - hueso), (v + 0x10 - hueso, v - hueso)]
    return campos


def anadir(raw, proyecto):
    """Devuelve el archivo con las casillas nuevas del proyecto (o el mismo si no hay)."""
    nuevas = proyecto.get("nuevas", [])
    if not nuevas:
        return raw
    if len(nuevas) > MAXIMO:
        raise ValueError(f"como mucho {MAXIMO} casillas nuevas")
    b = Brres(raw)
    w = Escritor(raw)
    por_modelo = {}
    for nv in nuevas:
        for m in b.modelos():
            if any(n == nv["plantilla"] for n, _ in b.seccion(m, 1)) and any(n == "masu_data" for n, _ in b.seccion(m, 1)):
                por_modelo.setdefault(m, []).append(nv)
                break
        else:
            raise ValueError(f"no existe la casilla {nv['plantilla']} para copiarla")
    todos = {n for m in b.modelos() for i in (1, 8, 10) for n, _ in b.seccion(m, i)}
    for nv in nuevas:
        if nv["nombre"] in todos:
            raise ValueError(f"ya hay algo que se llama {nv['nombre']}")
        todos.add(nv["nombre"])
    conexiones = {}
    for m, lista in por_modelo.items():
        conexiones.update(_anadir_modelo(w, Brres(w.d), m, lista))
    struct.pack_into(">I", w.d, 8, len(w.d))  # tamano del brres
    # posicion de cada casilla nueva, y su "connect" encima de la casilla a la que va
    b = Brres(w.d)
    for m, lista in por_modelo.items():
        huesos = dict(b.seccion(m, 1))
        for nv in lista:
            if nv.get("pos"):
                _mover(w.d, b, huesos[nv["nombre"]], nv["pos"])
        for nv in lista:
            destino = huesos.get(nv.get("destino"))
            if destino is None or "ms_type" not in Hueso(b, destino, "").datos:
                raise ValueError(f"{nv['nombre']}: no puede ir a {nv.get('destino')}")
            _mover(w.d, b, huesos[conexiones[nv["nombre"]]], struct.unpack_from(">12f", w.d, destino + 0x70)[3::4])
    return bytes(w.d)


def crear(original, proyecto, despues):
    """Pone una casilla nueva entre 'despues' y la casilla a la que iba. Devuelve su nombre."""
    import editor_casillas

    tablero = anadir(original, proyecto)
    casillas = editor_casillas.leer(tablero)
    a = casillas.get(despues)
    if a is None:
        raise ValueError(f"no existe la casilla {despues}")
    if not a["opciones"] or despues not in copiables(tablero):
        raise ValueError("esta casilla no se puede copiar: elige una casilla normal con un solo camino")
    nuevas = proyecto.setdefault("nuevas", [])
    if len(nuevas) >= MAXIMO:
        raise ValueError(f"como mucho {MAXIMO} casillas nuevas")
    conexion = a["conexiones"][0]
    pedidas = proyecto.setdefault("conexiones", {})
    b = pedidas.get(conexion["nombre"], conexion["destino"])
    pos = lambda n: proyecto.get("casillas", {}).get(n, {}).get("pos") or casillas[n]["pos"]
    pa, pb = pos(despues), pos(b)
    # a mitad de camino, un poco hacia un lado para que se vea
    dx, dz = pb[0] - pa[0], pb[2] - pa[2]
    largo = max((dx * dx + dz * dz) ** 0.5, 1)
    centro = [(x + y) / 2 for x, y in zip(pa, pb)]
    lado = min(160.0, largo * 0.5)
    nueva_pos = [round(centro[0] - dz / largo * lado, 1), round(centro[1], 1), round(centro[2] + dx / largo * lado, 1)]
    plantilla = next((nv["plantilla"] for nv in nuevas if nv["nombre"] == despues), despues)
    nombre = nombre_libre(original, proyecto, plantilla)
    nuevas.append({"nombre": nombre, "plantilla": plantilla, "pos": nueva_pos, "destino": b})
    pedidas[conexion["nombre"]] = nombre
    if 0 in a["opciones"]:
        proyecto.setdefault("casillas", {})[nombre] = {"tipo": 0}
    return nombre


def borrar(original, proyecto, nombre):
    """Quita una casilla nueva; las que iban a ella pasan a ir a donde iba ella."""
    import editor_casillas

    nuevas = proyecto.get("nuevas", [])
    nv = next((x for x in nuevas if x["nombre"] == nombre), None)
    if nv is None:
        raise ValueError("solo se pueden borrar las casillas nuevas")
    casillas = editor_casillas.leer(anadir(original, proyecto))
    pedidas = proyecto.setdefault("conexiones", {})
    suya = casillas[nombre]["conexiones"][0]["nombre"]
    siguiente = pedidas.pop(suya, nv["destino"])
    nuevas.remove(nv)
    proyecto.get("casillas", {}).pop(nombre, None)
    for c in casillas.values():  # quien iba a ella
        for k in c["conexiones"]:
            if pedidas.get(k["nombre"], k["destino"]) == nombre:
                pedidas[k["nombre"]] = siguiente
    for x in nuevas:
        if x["destino"] == nombre:
            x["destino"] = siguiente


def _mover(raw, b, o, pos):
    mundo = list(struct.unpack_from(">12f", raw, o + 0x70))
    mundo[3], mundo[7], mundo[11] = pos
    _escribir_hueso(raw, b, o, mundo)


def copiables(raw):
    """Casillas que se pueden copiar: con material propio y un solo camino."""
    b = Brres(raw)
    res = set()
    for m in b.modelos():
        huesos = b.seccion(m, 1)
        if not any(n == "masu_data" for n, _ in huesos):
            continue
        dib, o = [], dict(b.seccion(m, 0))["DrawXlu"]
        while raw[o] == 4:
            dib.append(struct.unpack_from(">HHHB", raw, o + 1))
            o += 8
        usos = {}
        for e in dib:
            usos[e[0]] = usos.get(e[0], 0) + 1
        propios = {e[2] for e in dib if usos[e[0]] == 1}
        hijos = {}
        for n, o in huesos:
            if b.s32(o + 0x5C):
                hijos[o + b.s32(o + 0x5C)] = hijos.get(o + b.s32(o + 0x5C), 0) + 1
        for n, o in huesos:
            if b.u32(o + 0x0C) in propios and hijos.get(o) == 1:
                res.add(n)
    return res


def nombre_libre(raw, proyecto, plantilla):
    """Nombre para una casilla nueva copiada de 'plantilla' (msh + numero libre de su zona)."""
    b = Brres(raw)
    usados = {n for m in b.modelos() for i in (1, 8, 10) for n, _ in b.seccion(m, i)}
    usados |= {nv["nombre"] for nv in proyecto.get("nuevas", [])}
    numero = lambda n: int(n[3:]) if re.fullmatch(r"msh\d+", n) else 0
    todos = {numero(n) for n in usados} - {0}
    # la isla usa msh1-72 y la cueva msh101-108: cada zona sigue su numeracion
    zona = [x for x in todos if (x >= 100) == (numero(plantilla) >= 100)]
    n = max(zona) + 1
    while n in todos:
        n += 1
    return f"msh{n}"


def _libre(nombre, usados):
    """El nombre, o con _2, _3... si ya existe."""
    n, i = nombre, 2
    while n in usados:
        n, i = f"{nombre}_{i}", i + 1
    return n


def _anadir_modelo(w, b, m, lista):
    raw = w.d
    sec = lambda i: b.seccion(m, i)
    huesos = sec(1)
    hueso_de = dict(huesos)
    por_indice = {b.u32(o + 0x0C): (n, o) for n, o in huesos}
    info = m + 0x10 + 14 * 4 + 4
    vistas = b.u32(info + 0x1C)
    tabla = info + b.s32(info + 0x24)
    mtx_a_hueso = list(struct.unpack_from(f">{b.u32(tabla)}i", raw, tabla + 4))
    dibujo = dict(sec(0))["DrawXlu"]
    arbol_nodos = dict(sec(0))["NodeTree"]
    dib = []
    o = dibujo
    while raw[o] == 4:
        dib.append(list(struct.unpack_from(">HHHB", raw, o + 1)))
        o += 8
    nodos = []
    o = arbol_nodos
    while raw[o] == 2:
        nodos.append(list(struct.unpack_from(">HH", raw, o + 1)))
        o += 5
    materiales, objetos, sombreados = sec(8), sec(10), sec(9)
    k = len(lista)
    # las matrices que se dibujan van primero: las demas se corren k puestos
    desplazar = lambda mtx: mtx + k if mtx >= vistas else mtx
    for n, o in huesos:
        struct.pack_into(">I", raw, o + 0x10, desplazar(b.u32(o + 0x10)))
    nodos = [[h, desplazar(p)] for h, p in nodos]
    mtx_nueva = mtx_a_hueso[:vistas] + [None] * k + mtx_a_hueso[vistas:]
    n_huesos, n_mats, n_objs = len(huesos), len(materiales), len(objetos)
    extra_huesos, extra_mats, extra_objs, extra_sombras = [], [], [], []
    conex = {}
    # enlaces de cada textura: (material, capa), relativos al principio de su lista
    texturas = {n: [[t + v for v in struct.unpack_from(">ii", raw, t + 4 + 8 * i)] for i in range(b.u32(t))]
                for n, t in sec(11)}
    for j, nv in enumerate(lista):
        pl = hueso_de[nv["plantilla"]]
        entrada = next((e for e in dib if e[2] == b.u32(pl + 0x0C)), None)
        if entrada is None or sum(e[0] == entrada[0] for e in dib) != 1:
            raise ValueError(f"{nv['plantilla']} no se puede copiar (no tiene material propio)")
        hijos = [(n, o) for n, o in huesos if b.s32(o + 0x5C) and o + b.s32(o + 0x5C) == pl]
        if len(hijos) != 1:
            raise ValueError(f"{nv['plantilla']} no se puede copiar (tiene {len(hijos)} caminos)")
        numero = nv["nombre"][3:]
        idx_h, idx_c = n_huesos + 2 * j, n_huesos + 2 * j + 1
        mtx_h, mtx_c = vistas + j, len(mtx_nueva)
        mtx_nueva[mtx_h] = idx_h
        mtx_nueva.append(idx_c)
        # hueso de la casilla (con sus datos de usuario) y su "connect"
        h = copiar(w, pl, b.u32(pl), [(4, 0), (8, 0), (0x5C, 0)] + _campos_datos_usuario(b, pl))
        cn, co = hijos[0]
        c = copiar(w, co, b.u32(co), [(4, 0), (8, 0)])
        conexion = _libre(re.sub(r"\d+$", "", cn) + numero, [n for n, _ in huesos + extra_huesos])
        w.rel(h + 8, h, w.nombre(nv["nombre"]))
        w.rel(c + 8, c, w.nombre(conexion))
        struct.pack_into(">II", raw, h + 0x0C, idx_h, mtx_h)
        struct.pack_into(">II", raw, c + 0x0C, idx_c, mtx_c)
        padre = pl + b.s32(pl + 0x5C)
        w.rel(c + 0x5C, c, h)
        w.rel(h + 0x60, h, c)
        for campo in (0x60, 0x64, 0x68):
            struct.pack_into(">i", raw, c + campo, 0)
        # al final de la lista de hermanos del padre
        ultimo = padre + b.s32(padre + 0x60)
        while b.s32(ultimo + 0x64):
            ultimo += b.s32(ultimo + 0x64)
        w.rel(ultimo + 0x64, ultimo, h)
        w.rel(h + 0x68, h, ultimo)
        struct.pack_into(">i", raw, h + 0x64, 0)
        b = Brres(raw)
        extra_huesos += [(nv["nombre"], h), (conexion, c)]
        conex[nv["nombre"]] = conexion
        nodos += [[idx_h, b.u32(padre + 0x10)], [idx_c, mtx_h]]
        # material propio (el juego le cambia la textura segun el tipo)
        mat = dict((i, o) for i, (_, o) in enumerate(materiales))[entrada[0]]
        capas = mat + b.s32(mat + 0x30)
        campos = [(4, 0), (8, 0), (0x28, 0)]
        for i in range(b.u32(mat + 0x2C)):
            campos += [(capas - mat + i * 0x34, capas - mat + i * 0x34), (capas - mat + i * 0x34 + 4, capas - mat + i * 0x34)]
        mt = copiar(w, mat, b.u32(mat), campos)
        nombre_mat = _libre(re.sub(r"\d+$", "", materiales[entrada[0]][0]) + numero,
                            [n for n, _ in materiales + extra_mats])
        w.rel(mt + 8, mt, w.nombre(nombre_mat))
        struct.pack_into(">I", raw, mt + 0x0C, n_mats + j)
        for i in range(b.u32(mat + 0x2C)):
            capa = capas + i * 0x34
            tex = b.texto(capa + b.s32(capa))
            texturas.setdefault(tex, []).append([mt, mt + (capa - mat)])
        extra_mats.append((nombre_mat, mt))
        extra_sombras.append((nombre_mat, mat + b.s32(mat + 0x28)))
        # la malla (comparte los vertices con la plantilla)
        ob = objetos[entrada[1]][1]
        no = copiar(w, ob, b.u32(ob), [(4, 0), (0x38, 0)])
        nombre_obj = f"polygon{n_objs + j}"
        w.rel(no + 0x38, no, w.nombre(nombre_obj))
        struct.pack_into(">i", raw, no + 8, mtx_h)
        struct.pack_into(">I", raw, no + 0x3C, n_objs + j)
        extra_objs.append((nombre_obj, no))
        dib.append([n_mats + j, n_objs + j, idx_h, entrada[3]])
        b = Brres(raw)
    for _, o in extra_huesos + extra_mats + extra_objs:  # su "modelo" es este
        w.rel(o + 4, o, m)
    # secciones nuevas
    nt = w.poner(b"".join(b"\x02" + struct.pack(">HH", *x) for x in nodos) + b"\x01", 4)
    dx = w.poner(b"".join(b"\x04" + struct.pack(">HHHB", *x) for x in dib) + b"\x01", 4)
    sec0 = [(n, {"NodeTree": nt, "DrawXlu": dx}.get(n, o)) for n, o in sec(0)]
    nuevas_sec = {0: sec0, 1: huesos + extra_huesos, 8: materiales + extra_mats,
                  9: sombreados + extra_sombras, 10: objetos + extra_objs}
    enlaces = []
    for n, lista_t in texturas.items():
        t = w.poner(bytes(4 + 8 * len(lista_t)), 4)
        struct.pack_into(">I", raw, t, len(lista_t))
        for i, (a, c) in enumerate(lista_t):
            struct.pack_into(">ii", raw, t + 4 + 8 * i, a - t, c - t)
        enlaces.append((n, t))
    nuevas_sec[11] = enlaces
    for i, entradas in nuevas_sec.items():
        w.rel(m + 0x10 + 4 * i, m, w.diccionario(entradas))
    tb = w.poner(struct.pack(f">I{len(mtx_nueva)}i", len(mtx_nueva), *mtx_nueva), 4)
    w.rel(info + 0x24, info, tb)
    struct.pack_into(">I", raw, info + 0x1C, vistas + k)
    return conex
