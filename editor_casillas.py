"""Casillas del tablero: leerlas y aplicar los cambios de proyecto.json (tipo, valor, posicion, caminos).

Cada casilla es un hueso del modelo (m001_77 isla, m001_78 cueva) con datos de usuario (ms_type...).
Sus hijos "connect" senalan la siguiente casilla: el juego une cada uno con la casilla mas cercana.
"""
import json
import struct
from pathlib import Path

from modelo import Brres

AQUI = Path(__file__).resolve().parent
PROYECTO = AQUI / "proyecto.json"

NOMBRES = {0: "Normal", 1: "Avanzar", 2: "Retroceder", 3: "Duelo", 4: "Especial", 5: "Dinosaurio",
           6: "Tornado", 7: "Calavera", 8: "Ovni", 9: "Paso", 10: "Camino", 11: "Erupcion"}
DATOS_NORMALES = {"ms_type", "camera", "area", "bg", "plus", "minus", "minigame", "cave"}


# --- matrices 3x4 (filas) ---
def mul(a, b):
    r = [0.0] * 12
    for i in range(3):
        for j in range(4):
            r[i * 4 + j] = sum(a[i * 4 + k] * b[k * 4 + j] for k in range(3)) + (a[i * 4 + 3] if j == 3 else 0)
    return r


def punto(a, p):
    return [a[i * 4] * p[0] + a[i * 4 + 1] * p[1] + a[i * 4 + 2] * p[2] + a[i * 4 + 3] for i in range(3)]


def inversa(a):
    m = [a[0:3], a[4:7], a[8:11]]
    det = (m[0][0] * (m[1][1] * m[2][2] - m[1][2] * m[2][1]) - m[0][1] * (m[1][0] * m[2][2] - m[1][2] * m[2][0])
           + m[0][2] * (m[1][0] * m[2][1] - m[1][1] * m[2][0]))
    c = [[(m[(j + 1) % 3][(i + 1) % 3] * m[(j + 2) % 3][(i + 2) % 3]
           - m[(j + 1) % 3][(i + 2) % 3] * m[(j + 2) % 3][(i + 1) % 3]) / det for j in range(3)] for i in range(3)]
    t = [a[3], a[7], a[11]]
    r = []
    for i in range(3):
        r += c[i] + [-sum(c[i][k] * t[k] for k in range(3))]
    return r


class Hueso:
    def __init__(self, b, o, nombre):
        self.o, self.nombre = o, nombre
        padre = b.s32(o + 0x5C)
        self.padre = o + padre if padre else None
        self.mundo = list(struct.unpack_from(">12f", b.d, o + 0x70))
        self.datos = {}
        if b.s32(o + 0x6C):
            for clave, e in b.grupo(o + b.s32(o + 0x6C) + 4):
                valores, cuantos, tipo = e + b.s32(e + 4), b.u32(e + 8), b.u32(e + 12)
                if tipo == 0:
                    self.datos[clave] = ("int", valores, [b.s32(valores + 4 * i) for i in range(cuantos)])
                elif tipo == 1:
                    self.datos[clave] = ("float", valores, None)
                else:
                    self.datos[clave] = ("str", valores, bytes(b.d[valores:b.d.index(b"\0", valores)]).decode("latin-1"))


def leer(raw):
    """nombre -> casilla (dict). Posiciones en coordenadas del juego."""
    b = Brres(raw)
    casillas = {}
    for m in b.modelos():
        lista = b.seccion(m, 1)
        if not any(n == "masu_data" for n, _ in lista):
            continue
        zona = "cueva" if any(n == "ms_cave" for n, _ in lista) else "isla"
        huesos = {o: Hueso(b, o, n) for n, o in lista}
        espacios = {o: h for o, h in huesos.items() if "ms_type" in h.datos}
        for o, h in espacios.items():
            tipo = h.datos["ms_type"][2][0]
            extra = set(h.datos) - DATOS_NORMALES
            opciones = []
            if tipo in (0, 1, 2, 3, 5, 6, 7, 8) and not extra:
                opciones = [0, 5, 6, 7, 8] + [1] * ("plus" in h.datos) + [2] * ("minus" in h.datos) \
                    + [3] * ("minigame" in h.datos)
            valor = next((h.datos[k][2][0] for k in ("plus", "minus") if k in h.datos and h.datos[k][0] == "int"), None)
            casillas[h.nombre] = {
                "nombre": h.nombre, "zona": zona, "tipo": tipo, "opciones": sorted(set(opciones)),
                "valor": valor, "eventos": sorted(extra), "pos": [h.mundo[3], h.mundo[7], h.mundo[11]],
                "conexiones": [{"nombre": c.nombre, "pos": [c.mundo[3], c.mundo[7], c.mundo[11]]}
                               for c in huesos.values() if c.padre == o],
                "_o": o, "_modelo": m,
            }
        for c in casillas.values():
            if c["_modelo"] != m:
                continue
            for k in c["conexiones"]:
                k["destino"] = min((d for d in casillas.values() if d["_modelo"] == m and d is not c),
                                   key=lambda d: sum((x - y) ** 2 for x, y in zip(d["pos"], k["pos"])))["nombre"]
    return casillas


def publico(casillas):
    return [{k: v for k, v in c.items() if not k.startswith("_")} for c in casillas.values()]


def cargar_proyecto():
    if PROYECTO.exists():
        return json.loads(PROYECTO.read_text(encoding="utf-8"))
    return {"casillas": {}, "conexiones": {}}


def _escribir_hueso(raw, b, o, mundo):
    """Pone un hueso en la matriz de mundo dada: traslacion local, matriz e inversa."""
    padre = b.s32(o + 0x5C)
    padre_mundo = list(struct.unpack_from(">12f", raw, o + padre + 0x70)) if padre else \
        [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0]
    local = punto(inversa(padre_mundo), [mundo[3], mundo[7], mundo[11]])
    struct.pack_into(">3f", raw, o + 0x38, *local)
    struct.pack_into(">12f", raw, o + 0x70, *mundo)
    struct.pack_into(">12f", raw, o + 0xA0, *inversa(mundo))


def aplicar(raw, proyecto=None, avisar=print):
    """Escribe en el bytearray los cambios del proyecto. Lanza ValueError si algo no se puede."""
    proyecto = proyecto or cargar_proyecto()
    b = Brres(raw)
    casillas = leer(bytes(raw))
    cambios = proyecto.get("casillas", {})
    movidas = set()
    for nombre, c in cambios.items():
        if nombre not in casillas:
            raise ValueError(f"no existe la casilla {nombre}")
        cas = casillas[nombre]
        h = Hueso(b, cas["_o"], nombre)
        if "tipo" in c and c["tipo"] != cas["tipo"]:
            if c["tipo"] not in cas["opciones"]:
                raise ValueError(f"{nombre}: no puede ser {NOMBRES.get(c['tipo'], c['tipo'])}")
            struct.pack_into(">i", raw, h.datos["ms_type"][1], c["tipo"])
            avisar(f"{nombre}: {NOMBRES[cas['tipo']]} -> {NOMBRES[c['tipo']]}")
        if c.get("valor") is not None and c["valor"] != cas["valor"]:
            clave = "plus" if "plus" in h.datos else "minus"
            if cas["valor"] is None or not 1 <= int(c["valor"]) <= 20:
                raise ValueError(f"{nombre}: el numero tiene que estar entre 1 y 20")
            struct.pack_into(">i", raw, h.datos[clave][1], int(c["valor"]))
        if "pos" in c and max(abs(x - y) for x, y in zip(c["pos"], cas["pos"])) > 0.05:
            mundo = list(h.mundo)
            mundo[3], mundo[7], mundo[11] = c["pos"]
            _escribir_hueso(raw, b, cas["_o"], mundo)
            movidas.add(nombre)
            avisar(f"{nombre}: movida")
    # los caminos: cada "connect" se pone encima de su casilla de destino
    final = {n: cambios.get(n, {}).get("pos", c["pos"]) for n, c in casillas.items()}
    pedidas = proyecto.get("conexiones", {})
    for nombre, cas in casillas.items():
        padre_mundo = list(struct.unpack_from(">12f", raw, cas["_o"] + 0x70))
        for k in cas["conexiones"]:
            destino = pedidas.get(k["nombre"], k["destino"])
            if destino not in casillas or casillas[destino]["_modelo"] != cas["_modelo"] or destino == nombre:
                raise ValueError(f"{nombre}: no se puede conectar con {destino}")
            if destino == k["destino"] and nombre not in movidas and destino not in movidas:
                continue
            o = next(o for n, o in b.seccion(cas["_modelo"], 1) if n == k["nombre"])
            mundo = list(struct.unpack_from(">12f", raw, o + 0x70))
            mundo[3], mundo[7], mundo[11] = final[destino]
            _escribir_hueso(raw, b, o, mundo)
            if destino != k["destino"]:
                avisar(f"{nombre}: ahora va a {destino}")
    # comprobacion: el juego une cada connect con la casilla mas cercana
    final_leido = leer(bytes(raw))
    for nombre, cas in final_leido.items():
        for k in cas["conexiones"]:
            quiero = pedidas.get(k["nombre"], casillas[nombre]["conexiones"][
                [x["nombre"] for x in casillas[nombre]["conexiones"]].index(k["nombre"])]["destino"])
            if k["destino"] != quiero:
                raise ValueError(f"{nombre}: el camino acaba en {k['destino']} y no en {quiero}; "
                                 "hay dos casillas demasiado juntas")
    ciclo = buscar_ciclo(final_leido)
    if ciclo:
        raise ValueError("el camino da vueltas en circulo (" + " → ".join(ciclo) +
                         "): el juego se quedaria en negro. Cambia la siguiente casilla de alguna de ellas")


def buscar_ciclo(casillas):
    """Un recorrido que vuelve a una casilla por la que ya ha pasado, o None."""
    siguientes = {n: [k["destino"] for k in c["conexiones"]] for n, c in casillas.items()}
    estado = {}
    for inicio in siguientes:
        if estado.get(inicio):
            continue
        pila = [(inicio, iter(siguientes[inicio]))]
        camino = [inicio]
        estado[inicio] = 1
        while pila:
            nodo, hijos = pila[-1]
            hijo = next(hijos, None)
            if hijo is None:
                estado[nodo] = 2
                pila.pop()
                camino.pop()
            elif estado.get(hijo) == 1:
                return camino[camino.index(hijo):] + [hijo]
            elif not estado.get(hijo):
                estado[hijo] = 1
                pila.append((hijo, iter(siguientes.get(hijo, []))))
                camino.append(hijo)
    return None
