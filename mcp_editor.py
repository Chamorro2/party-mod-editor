"""Servidor MCP de Party Mod Editor: deja que una IA vea y cambie el tablero.

Usa los mismos archivos y comprobaciones que el editor (proyecto.json, sin caminos en circulo,
tipos permitidos, lianas...). Si el editor esta abierto, se actualiza solo al cambiar algo.

Se arranca por stdio (lo abre la IA, no hace falta abrirlo a mano):
    python mcp_editor.py
"""
import io
import json
import sys
import traceback
from pathlib import Path

# El protocolo va por stdout: todo lo demas (avisos, prints de los modulos) va a stderr
SALIDA = sys.stdout
sys.stdout = sys.stderr
sys.stdin.reconfigure(encoding="utf-8")
SALIDA.reconfigure(encoding="utf-8")

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
sys.dont_write_bytecode = True

import editor  # noqa: E402  (carga el tablero original de cache/)
import editor_casillas  # noqa: E402
import eventos  # noqa: E402
import nuevas_casillas  # noqa: E402

import os  # noqa: E402

if os.environ.get("EDITOR_PROYECTO"):  # para pruebas: trabajar sobre otra copia del proyecto
    editor_casillas.PROYECTO = Path(os.environ["EDITOR_PROYECTO"])
    eventos.CONFIG = editor_casillas.PROYECTO.with_name("eventos.json")

VERSION_PROTOCOLO = "2025-06-18"
NOMBRES = editor_casillas.NOMBRES


# ---------------------------------------------------------------------------
# El tablero tal como queda con el proyecto

def cargar():
    p = editor_casillas.cargar_proyecto()
    p["lianas"] = eventos.lianas_de(p)
    p.setdefault("precipicios", [])
    p.setdefault("puentes", [])
    for k, v in (("casillas", {}), ("conexiones", {}), ("nuevas", []), ("modelos", {}), ("colocados", [])):
        p.setdefault(k, v)
    return p


def tablero(p):
    """nombre -> casilla con tipo, valor, posicion y caminos ya cambiados por el proyecto."""
    base = editor_casillas.leer(nuevas_casillas.anadir(editor.RAW, p))
    nuevas = {nv["nombre"] for nv in p["nuevas"]}
    copiables = nuevas_casillas.copiables(nuevas_casillas.anadir(editor.RAW, p))
    lianas = {l["casilla"] for l in p["lianas"]}
    precipicios = {l["casilla"] for l in p["precipicios"]}
    puentes = {l["casilla"] for l in p["puentes"]}
    t = {}
    for n, c in base.items():
        cambio = p["casillas"].get(n, {})
        t[n] = {
            "nombre": n, "zona": c["zona"],
            "tipo": cambio.get("tipo", c["tipo"]), "tipo_original": c["tipo"],
            "valor": cambio.get("valor", c["valor"]),
            "pos": [round(v, 1) for v in cambio.get("pos", c["pos"])],
            "siguientes": [p["conexiones"].get(k["nombre"], k["destino"]) for k in c["conexiones"]],
            "salidas": [k["nombre"] for k in c["conexiones"]],
            "opciones": c["opciones"], "eventos": c["eventos"],
            "nueva": n in nuevas, "se_puede_copiar": n in copiables and bool(c["opciones"]),
            "liana": n in lianas, "precipicio": n in precipicios, "puente": n in puentes,
        }
    return t


def guardar(p):
    editor.guardar_proyecto(p)  # comprueba (caminos en circulo, lianas...) y escribe proyecto.json


def linea(c):
    tipo = NOMBRES.get(c["tipo"], c["tipo"])
    extra = []
    if c["valor"] is not None and c["tipo"] in (1, 2):
        extra.append(f"valor {c['valor']}")
    if c["tipo"] != c["tipo_original"]:
        extra.append(f"antes {NOMBRES.get(c['tipo_original'], c['tipo_original'])}")
    if c["eventos"]:
        extra.append("evento " + ",".join(c["eventos"]))
    if c["nueva"]:
        extra.append("nueva")
    if c["liana"]:
        extra.append("LIANA")
    if c["precipicio"]:
        extra.append("PRECIPICIO")
    if c["puente"]:
        extra.append("PUENTE")
    x, y, z = c["pos"]
    return (f"{c['nombre']}: {tipo} ({c['tipo']}) en ({x:.0f}, {y:.0f}, {z:.0f}) -> "
            f"{', '.join(c['siguientes']) or 'fin'}" + (f"  [{'; '.join(extra)}]" if extra else ""))


def casilla(t, nombre):
    if nombre not in t:
        raise ValueError(f"no existe la casilla {nombre}. Usa ver_tablero para ver los nombres")
    return t[nombre]


def recorrido(t, desde, cuantas):
    """Las casillas desde una, siguiendo el primer camino."""
    out, n = [], desde
    while n and len(out) < cuantas and n not in out:
        out.append(n)
        sig = t[n]["siguientes"]
        n = sig[0] if sig else None
    return out


# ---------------------------------------------------------------------------
# Herramientas

def h_ver_tablero(zona="isla", desde=None, cuantas=200):
    p = cargar()
    t = tablero(p)
    if desde:
        casilla(t, desde)
        nombres = recorrido(t, desde, int(cuantas))
    else:
        inicio = next((n for n in ("tmsh0",) if n in t), None)
        nombres = recorrido(t, inicio, 10_000) if inicio and zona == "isla" else []
        resto = sorted((n for n, c in t.items() if (zona == "todas" or c["zona"] == zona) and n not in nombres),
                       key=lambda n: (len(n), n))
        nombres = (nombres + resto)[: int(cuantas)]
    tipos = ", ".join(f"{k}={v}" for k, v in NOMBRES.items())
    cab = (f"Tipos: {tipos}. Casillas nuevas: {len(p['nuevas'])} de {nuevas_casillas.MAXIMO}. "
           f"Lianas extra: {len(p['lianas'])} de {eventos.MAXIMO}. "
           f"Precipicios extra: {len(p['precipicios'])} de {eventos.MAXIMO_PRECIPICIOS}. "
           f"Puentes extra: {len(p['puentes'])} de {eventos.MAXIMO_PUENTES}.\n"
           "Formato: nombre: tipo en (x, altura, z) -> siguientes  [notas]. tmsh* son puntos de camino grises.")
    return cab + "\n" + "\n".join(linea(t[n]) for n in nombres)


def h_ver_casilla(casilla_nombre):
    t = tablero(cargar())
    c = casilla(t, casilla_nombre)
    previas = [n for n, o in t.items() if casilla_nombre in o["siguientes"]]
    permitidos = ", ".join(f"{o} ({NOMBRES[o]})" for o in c["opciones"]) or "ninguno (no se puede cambiar)"
    texto = [linea(c), f"zona: {c['zona']}", f"vienen de: {', '.join(previas) or 'ninguna'}",
             f"tipos permitidos: {permitidos}",
             f"se le puede añadir una casilla detrás: {'si' if c['se_puede_copiar'] else 'no'}"]
    if c["zona"] == "isla" and not c["eventos"]:
        texto.append("delante: " + " -> ".join(recorrido(t, casilla_nombre, 8)[1:]))
    return "\n".join(texto)


def _tipo(valor):
    if isinstance(valor, int) or (isinstance(valor, str) and valor.strip().lstrip("-").isdigit()):
        return int(valor)
    for k, v in NOMBRES.items():
        if v.lower() == str(valor).strip().lower():
            return k
    raise ValueError(f"tipo desconocido: {valor}. Tipos: " + ", ".join(f"{k}={v}" for k, v in NOMBRES.items()))


def h_cambiar_tipo(casilla_nombre, tipo, valor=None):
    p = cargar()
    t = tablero(p)
    c = casilla(t, casilla_nombre)
    nuevo = _tipo(tipo)
    if nuevo not in c["opciones"]:
        raise ValueError(f"{casilla_nombre} no puede ser {NOMBRES.get(nuevo, nuevo)}. Permitidos: "
                         + (", ".join(NOMBRES[o] for o in c["opciones"]) or "ninguno"))
    d = p["casillas"].setdefault(casilla_nombre, {})
    d["tipo"] = nuevo
    if valor is not None:
        if nuevo not in (1, 2) or c["valor"] is None:
            raise ValueError("el valor solo vale para casillas de Avanzar o Retroceder que ya lo tenían")
        d["valor"] = max(1, min(20, int(valor)))
    guardar(p)
    return "Hecho. " + linea(tablero(p)[casilla_nombre])


def h_mover_casilla(casilla_nombre, x, z, altura=None):
    p = cargar()
    c = casilla(tablero(p), casilla_nombre)
    y = c["pos"][1] if altura is None else float(altura)
    p["casillas"].setdefault(casilla_nombre, {})["pos"] = [round(float(x), 1), round(y, 1), round(float(z), 1)]
    guardar(p)
    return ("Hecho. " + linea(tablero(p)[casilla_nombre]) +
            "\nOjo: la altura no se ajusta sola al suelo; en el editor, «Repartir este tramo» la apoya en el suelo.")


def h_cambiar_camino(casilla_nombre, destino, salida=0):
    p = cargar()
    t = tablero(p)
    c = casilla(t, casilla_nombre)
    casilla(t, destino)
    if not c["salidas"]:
        raise ValueError(f"{casilla_nombre} no tiene caminos de salida")
    salida = int(salida)
    if not 0 <= salida < len(c["salidas"]):
        raise ValueError(f"{casilla_nombre} tiene {len(c['salidas'])} salida(s): usa salida 0..{len(c['salidas']) - 1}")
    if t[destino]["zona"] != c["zona"]:
        raise ValueError("el camino no puede ir de la isla a la cueva ni al revés")
    p["conexiones"][c["salidas"][salida]] = destino
    guardar(p)  # rechaza los caminos en circulo
    return "Hecho. " + linea(tablero(p)[casilla_nombre])


def h_anadir_casilla(despues, tipo=None):
    p = cargar()
    nombre = nuevas_casillas.crear(editor.RAW, p, despues)
    if tipo is not None:
        p["casillas"].setdefault(nombre, {})["tipo"] = _tipo(tipo)
    guardar(p)
    t = tablero(p)
    return (f"Creada {nombre} entre {despues} y {t[nombre]['siguientes'][0]}.\n" + linea(t[nombre]) +
            "\nQueda a un lado del camino: muévela con mover_casilla, o en el editor con «Repartir este tramo».")


def h_borrar_casilla(casilla_nombre):
    p = cargar()
    nuevas_casillas.borrar(editor.RAW, p, casilla_nombre)
    for k in ("lianas", "precipicios", "puentes"):
        p[k] = [l for l in p[k] if l["casilla"] != casilla_nombre]
    guardar(p)
    return f"Borrada {casilla_nombre}; las casillas que iban a ella van ahora a la siguiente."


def h_restaurar_casilla(casilla_nombre):
    p = cargar()
    t = tablero(p)
    casilla(t, casilla_nombre)
    p["casillas"].pop(casilla_nombre, None)
    for k in t[casilla_nombre]["salidas"]:
        p["conexiones"].pop(k, None)
    guardar(p)
    return "Restaurada como en el original. " + linea(tablero(p)[casilla_nombre])


def h_poner_liana(casilla_nombre):
    p = cargar()
    t = tablero(p)
    c = casilla(t, casilla_nombre)
    if c["liana"]:
        return f"{casilla_nombre} ya tiene liana."
    p["lianas"].append({"casilla": casilla_nombre})
    guardar(p)  # comprueba el maximo, la zona y los eventos
    sig, n = casilla_nombre, 0
    for _ in range(eventos.PASOS_LIBRES):
        nexts = t[sig]["siguientes"]
        sig = nexts[0] if nexts else None
        if sig is None or t[sig]["tipo"] in (9, 10) or len(nexts) != 1:
            break
        n += 1
    aviso = "" if n >= eventos.PASOS_LIBRES else (
        f"\nAviso: delante solo hay {n} casillas normales seguidas; con un dado alto el jugador "
        f"acabaría en {sig or 'el final'}. Mejor una casilla con {eventos.PASOS_LIBRES} normales delante.")
    return f"Liana puesta en {casilla_nombre} ({len(p['lianas'])} de {eventos.MAXIMO})." + aviso


def h_quitar_liana(casilla_nombre):
    p = cargar()
    antes = len(p["lianas"])
    p["lianas"] = [l for l in p["lianas"] if l["casilla"] != casilla_nombre]
    if len(p["lianas"]) == antes:
        return f"{casilla_nombre} no tenía liana."
    guardar(p)
    return f"Liana quitada de {casilla_nombre}."


def h_poner_precipicio(casilla_nombre):
    p = cargar()
    t = tablero(p)
    c = casilla(t, casilla_nombre)
    if c["precipicio"]:
        return f"{casilla_nombre} ya tiene precipicio."
    p["precipicios"].append({"casilla": casilla_nombre})
    guardar(p)  # comprueba el maximo, la zona, los eventos y que no tenga ya una liana
    simple = {k: {"nombre": k, "tipo": v["tipo"], "conexiones": [{"destino": d} for d in v["siguientes"]]}
              for k, v in t.items()}
    n, para = eventos.camino_libre(simple, casilla_nombre, eventos.PASOS_PRECIPICIO)
    aviso = "" if n >= eventos.PASOS_PRECIPICIO else (
        f" Aviso: delante solo hay {n} casillas normales seguidas (mejor {eventos.PASOS_PRECIPICIO}).")
    return (f"Precipicio puesto en {casilla_nombre} ({len(p['precipicios'])} de {eventos.MAXIMO_PRECIPICIOS}). "
            "Al pasar, el jugador tira el dado para cruzar; si falla, cae a la cueva del volcan." + aviso)


def h_quitar_precipicio(casilla_nombre):
    p = cargar()
    antes = len(p["precipicios"])
    p["precipicios"] = [l for l in p["precipicios"] if l["casilla"] != casilla_nombre]
    if len(p["precipicios"]) == antes:
        return f"{casilla_nombre} no tenia precipicio."
    guardar(p)
    return f"Precipicio quitado de {casilla_nombre}."


def h_poner_puente(casilla_nombre):
    p = cargar()
    t = tablero(p)
    c = casilla(t, casilla_nombre)
    if c["puente"]:
        return f"{casilla_nombre} ya tiene puente."
    simple = {k: {"nombre": k, "pos": v["pos"], "conexiones": [{"destino": d} for d in v["siguientes"]]}
              for k, v in t.items()}
    ini, fin, otra, sig = eventos.puente(simple, casilla_nombre)
    p["puentes"].append({"casilla": casilla_nombre})
    p["casillas"].setdefault(sig, {})["pos"] = [round(v, 1) for v in otra]
    guardar(p)  # comprueba el maximo, la zona, los eventos y la casilla siguiente
    return (f"Puente puesto en {casilla_nombre} ({len(p['puentes'])} de {eventos.MAXIMO_PUENTES}). Mide lo mismo "
            f"que el original ({eventos.VANO:.0f}); {sig} se ha movido al otro lado, a "
            f"({otra[0]:.0f}, {otra[1]:.0f}, {otra[2]:.0f}). Al pasar, el jugador cruza el puente hasta {sig}.")


def h_quitar_puente(casilla_nombre):
    p = cargar()
    antes = len(p["puentes"])
    p["puentes"] = [l for l in p["puentes"] if l["casilla"] != casilla_nombre]
    if len(p["puentes"]) == antes:
        return f"{casilla_nombre} no tenia puente."
    guardar(p)
    return f"Puente quitado de {casilla_nombre} (la casilla siguiente se queda donde esta)."


def h_crear_mod():
    r = editor.construir()
    salida = r["salida"].strip().splitlines()
    if r["ok"]:
        return "Mod creado e instalado en PartyLauncher.\n" + "\n".join(salida[-6:])
    raise ValueError("No se ha podido crear o instalar el mod (¿PartyLauncher está abierto? Hay que cerrarlo).\n"
                     + "\n".join(salida[-15:]))


T_CASILLA = {"type": "string", "description": "Nombre de la casilla, p. ej. msh12 o tmsh2"}
HERRAMIENTAS = [
    ("ver_tablero", h_ver_tablero,
     "Lista las casillas del tablero de Wii Party (isla) con su tipo, posición, siguientes casillas, eventos, "
     "lianas y cuántas casillas nuevas/lianas quedan. Empieza siempre por aquí.",
     {"zona": {"type": "string", "enum": ["isla", "cueva", "todas"], "description": "Por defecto isla"},
      "desde": {"type": "string", "description": "Opcional: listar siguiendo el camino desde esta casilla"},
      "cuantas": {"type": "integer", "description": "Máximo de casillas a listar (por defecto 200)"}}, []),
    ("ver_casilla", h_ver_casilla,
     "Detalles de una casilla: tipos permitidos, de dónde vienen, qué hay delante y si se le puede añadir otra.",
     {"casilla": T_CASILLA}, ["casilla"]),
    ("cambiar_tipo", h_cambiar_tipo,
     "Cambia el tipo de una casilla (número o nombre: Normal, Avanzar, Retroceder, Duelo, Especial, Dinosaurio, "
     "Tornado, Calavera, Ovni). Solo los tipos permitidos de esa casilla.",
     {"casilla": T_CASILLA, "tipo": {"type": ["string", "integer"]},
      "valor": {"type": "integer", "description": "Opcional: casillas que avanza o retrocede (1-20)"}},
     ["casilla", "tipo"]),
    ("mover_casilla", h_mover_casilla,
     "Mueve una casilla a otra posición (x, z; altura opcional). Las casillas suelen estar a unas 280 unidades.",
     {"casilla": T_CASILLA, "x": {"type": "number"}, "z": {"type": "number"},
      "altura": {"type": "number", "description": "Opcional; si no, mantiene la altura actual"}},
     ["casilla", "x", "z"]),
    ("cambiar_camino", h_cambiar_camino,
     "Cambia a qué casilla lleva una salida de una casilla. Rechaza caminos en círculo (dejarían el juego en negro).",
     {"casilla": T_CASILLA, "destino": T_CASILLA,
      "salida": {"type": "integer", "description": "Qué salida si tiene varias (0 por defecto)"}},
     ["casilla", "destino"]),
    ("anadir_casilla", h_anadir_casilla,
     "Crea una casilla nueva entre esta casilla y la siguiente (copiándola). La casilla de origen debe ser normal "
     "y con un solo camino. Devuelve el nombre de la nueva.",
     {"despues": T_CASILLA, "tipo": {"type": ["string", "integer"], "description": "Opcional: tipo de la nueva"}},
     ["despues"]),
    ("borrar_casilla", h_borrar_casilla, "Borra una casilla creada con anadir_casilla (no las originales).",
     {"casilla": T_CASILLA}, ["casilla"]),
    ("restaurar_casilla", h_restaurar_casilla,
     "Deja una casilla como en el juego original (tipo, posición y caminos).", {"casilla": T_CASILLA}, ["casilla"]),
    ("poner_liana", h_poner_liana,
     "Pone en una casilla de la isla el reto de la liana (como tarzan1): al pasar, el jugador tira un dado y la "
     "liana lo lleva ese número de casillas hacia delante. Mejor con 6 casillas normales delante.",
     {"casilla": T_CASILLA}, ["casilla"]),
    ("quitar_liana", h_quitar_liana, "Quita la liana extra de una casilla.", {"casilla": T_CASILLA}, ["casilla"]),
    ("poner_precipicio", h_poner_precipicio,
     "Pone en una casilla de la isla el reto del precipicio (como cliff1): al pasar, el jugador tira el dado para "
     "cruzar el borde; si falla, cae a la cueva del volcan. Una casilla no puede tener liana y precipicio a la vez.",
     {"casilla": T_CASILLA}, ["casilla"]),
    ("quitar_precipicio", h_quitar_precipicio, "Quita el precipicio extra de una casilla.",
     {"casilla": T_CASILLA}, ["casilla"]),
    ("poner_puente", h_poner_puente,
     "Pone un puente colgante (como el de bridge1) que sale de esta casilla hacia la siguiente: al pasar, el jugador "
     "lo cruza andando. Mide siempre lo mismo que el original, asi que la casilla siguiente se mueve al otro lado. "
     "Va mejor en un punto gris (tmsh). La casilla tiene que tener una sola siguiente, sin eventos.",
     {"casilla": T_CASILLA}, ["casilla"]),
    ("quitar_puente", h_quitar_puente, "Quita el puente extra de una casilla.", {"casilla": T_CASILLA}, ["casilla"]),
    ("crear_mod", h_crear_mod,
     "Crea el mod con todos los cambios y lo instala en PartyLauncher (PartyLauncher debe estar cerrado). "
     "Tarda hasta un par de minutos.", {}, []),
]
POR_NOMBRE = {h[0]: h for h in HERRAMIENTAS}
# Los argumentos "casilla" se pasan a las funciones como casilla_nombre
RENOMBRAR = {"casilla": "casilla_nombre"}


def lista():
    return [{"name": n, "description": d,
             "inputSchema": {"type": "object", "properties": props, "required": req}}
            for n, _, d, props, req in HERRAMIENTAS]


def llamar(nombre, args):
    if nombre not in POR_NOMBRE:
        raise ValueError(f"herramienta desconocida: {nombre}")
    funcion = POR_NOMBRE[nombre][1]
    args = {RENOMBRAR.get(k, k): v for k, v in (args or {}).items()}
    return funcion(**args)


# ---------------------------------------------------------------------------
# Protocolo MCP (JSON-RPC, una linea por mensaje)

def enviar(mensaje):
    SALIDA.write(json.dumps(mensaje, ensure_ascii=False) + "\n")
    SALIDA.flush()


def atender(m):
    metodo, ident = m.get("method"), m.get("id")
    if ident is None:  # notificaciones (initialized, cancelled...)
        return None
    if metodo == "initialize":
        pedida = (m.get("params") or {}).get("protocolVersion") or VERSION_PROTOCOLO
        return {"protocolVersion": pedida, "capabilities": {"tools": {}},
                "serverInfo": {"name": "editor-wii-party", "version": "1.0.0"},
                "instructions": "Party Mod Editor: editor del tablero de la isla de Wii Party. Empieza con "
                                "ver_tablero. Los cambios se guardan en proyecto.json y el editor abierto se "
                                "actualiza solo; crear_mod los lleva al juego."}
    if metodo == "ping":
        return {}
    if metodo == "tools/list":
        return {"tools": lista()}
    if metodo == "tools/call":
        params = m.get("params") or {}
        try:
            editor.al_dia()
            texto, error = llamar(params.get("name"), params.get("arguments")), False
        except (ValueError, TypeError) as e:
            texto, error = f"Error: {e}", True
        except Exception as e:
            traceback.print_exc()
            texto, error = f"Error interno: {type(e).__name__}: {e}", True
        return {"content": [{"type": "text", "text": texto}], "isError": error}
    raise LookupError(metodo)


def main():
    for raw in sys.stdin:
        raw = raw.strip()
        if not raw:
            continue
        try:
            m = json.loads(raw)
        except json.JSONDecodeError:
            enviar({"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "JSON no válido"}})
            continue
        try:
            r = atender(m)
            if r is not None:
                enviar({"jsonrpc": "2.0", "id": m["id"], "result": r})
        except LookupError as e:
            enviar({"jsonrpc": "2.0", "id": m.get("id"), "error": {"code": -32601, "message": f"método desconocido: {e}"}})
        except Exception as e:
            traceback.print_exc()
            enviar({"jsonrpc": "2.0", "id": m.get("id"), "error": {"code": -32603, "message": str(e)}})


if __name__ == "__main__":
    main()
