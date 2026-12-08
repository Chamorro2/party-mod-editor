"""Party Mod Editor: servidor local + ventana (Edge en modo app). Lo abre "Party Mod Editor.bat"."""
import io
import json
import os
import subprocess
import sys
import threading
import time
import traceback
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlparse

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
sys.dont_write_bytecode = True
CACHE = AQUI / "cache"
CACHE.mkdir(exist_ok=True)
REGISTRO = CACHE / "editor.log"
if sys.stdout is None:  # pythonw: sin consola
    sys.stdout = sys.stderr = open(REGISTRO, "a", encoding="utf-8", buffering=1)

import editor_casillas
import blender
import eventos
import hacer_mod
import modelo
import modelos
import nuevas_casillas
import texturas
from PIL import Image

PUERTO = 8765
# cielo, nubes, interior del volcan y las piezas de las casillas (se dibujan aparte)
OCULTOS = {"m001_02", "m001_05", "m001_06", "m001_10", "m001_41", "m001_42", "m001_77", "m001_78"}
ultimo_latido = time.time()
despedida = 0.0  # cuando la ventana avisa de que se cierra
construyendo = threading.Lock()


def original():
    """El modelo del que se parte: el mapa modificado elegido (base/) o el del disco (copia en cache/)."""
    if hacer_mod.BASE_MAPA.exists():
        return hacer_mod.BASE_MAPA.read_bytes()
    copia = CACHE / "map.brres"
    if not copia.exists():
        copia.write_bytes(hacer_mod.descomprimir(hacer_mod.original()))
    return copia.read_bytes()


def firma_base():
    return hacer_mod.BASE_MAPA.stat().st_mtime_ns if hacer_mod.BASE_MAPA.exists() else 0


RAW = original()
FIRMA = firma_base()
if not texturas.ORIGINALES.exists():
    texturas.exportar(RAW)
texturas.EDITADAS.mkdir(parents=True, exist_ok=True)
TABLA_TEX = texturas.lista(RAW)


def al_dia():
    """Si han cambiado el mapa base (otro programa, p. ej. la IA), vuelve a leerlo."""
    global RAW, FIRMA, TABLA_TEX
    if firma_base() != FIRMA:
        RAW, FIRMA = original(), firma_base()
        TABLA_TEX = texturas.lista(RAW)


def info_base():
    if not hacer_mod.BASE_MAPA.exists():
        return None
    return json.loads(hacer_mod.BASE_INFO.read_text(encoding="utf-8"))


def info_disco():
    try:
        ruta = hacer_mod.disco()
    except SystemExit:
        return None
    return {"nombre": Path(ruta).name, "ruta": ruta, "elegido": hacer_mod.disco_elegido() is not None}


def elegir_disco():
    import tkinter
    from tkinter import filedialog

    raiz = tkinter.Tk()
    raiz.withdraw()
    raiz.attributes("-topmost", True)
    ruta = filedialog.askopenfilename(parent=raiz, title="Elige tu disco de Wii Party (europeo, SUPP01)",
                                      filetypes=[("Discos de Wii", "*.iso *.rvz *.wbfs *.wia *.ciso"), ("Todos", "*.*")])
    raiz.destroy()
    if not ruta:
        return {"cancelado": True}
    hacer_mod.guardar_disco(ruta)
    return {"ok": True, "disco": info_disco()}


def problemas_con(raw):
    """Lo que del proyecto actual no encaja en otro mapa (vacio si todo encaja)."""
    res = []
    casillas = editor_casillas.leer(raw)
    if not casillas:
        raise ValueError("ese mapa no tiene casillas: no es el tablero de la isla (mr001)")
    proyecto = editor_casillas.cargar_proyecto()
    try:
        tablero = bytearray(nuevas_casillas.anadir(raw, proyecto))
        editor_casillas.aplicar(tablero, proyecto, avisar=lambda *_: None)
        eventos.comprobar(editor_casillas.leer(bytes(tablero)), proyecto.get("lianas", []),
                          proyecto.get("precipicios", []), proyecto.get("puentes", []))
    except (ValueError, KeyError, IndexError) as e:
        res.append(f"Tus cambios de casillas no encajan en ese mapa ({e}).")
    tabla = texturas.lista(raw)
    malas = []
    for png in texturas.EDITADAS.glob("*.png"):
        if png.stem not in tabla or Image.open(png).size != tuple(tabla[png.stem][1:3]):
            malas.append(png.stem)
    if malas:
        res.append(f"Texturas cambiadas que no existen igual en ese mapa: {', '.join(sorted(malas))}.")
    if blender.BLEND.exists():
        res.append("tablero.blend (Blender) se hizo con el otro mapa: si se usara, desharía las formas del mapa nuevo.")
    return res


pendiente = {}  # el mapa elegido que espera a que el usuario confirme


def elegir_base():
    """Abre la ventana de Windows para elegir el mapa modificado y mira si encaja con el proyecto."""
    import tkinter
    from tkinter import filedialog

    raiz = tkinter.Tk()
    raiz.withdraw()
    raiz.attributes("-topmost", True)
    ruta = filedialog.askopenfilename(
        parent=raiz, title="Elige el mapa modificado (map.brres.lz, map.brres o un disco ISO/RVZ)",
        filetypes=[("Mapas y discos", "*.lz *.brres *.iso *.rvz *.wbfs *.ciso *.gcz *.wia"), ("Todos", "*.*")])
    raiz.destroy()
    if not ruta:
        return {"cancelado": True}
    return preparar_base(ruta)


def preparar_base(ruta):
    raw = hacer_mod.leer_mapa(ruta)
    pendiente.clear()
    pendiente.update(raw=raw, nombre=Path(ruta).name, origen=str(ruta))
    problemas = problemas_con(raw)
    if problemas:
        return {"problemas": problemas, "nombre": Path(ruta).name}
    return usar_base(False)


def quitar_base():
    pendiente.clear()
    pendiente.update(raw=None, nombre="original")
    problemas = problemas_con(hacer_mod.descomprimir(hacer_mod.original()))
    if problemas:
        return {"problemas": problemas, "nombre": "el mapa original"}
    return usar_base(False)


def usar_base(apartar):
    """Cambia el mapa base al pendiente. Con apartar=True guarda una copia de lo que no encaja y lo quita."""
    global RAW, FIRMA, TABLA_TEX
    if not pendiente:
        raise ValueError("no hay ningun mapa elegido")
    raw = pendiente["raw"]
    if apartar:
        problemas = problemas_con(raw if raw is not None else hacer_mod.descomprimir(hacer_mod.original()))
        sello = time.strftime("%Y%m%d-%H%M%S")
        proyecto = editor_casillas.cargar_proyecto()
        if any(p.startswith("Tus cambios") for p in problemas):
            editor_casillas.PROYECTO.with_name(f"proyecto.antes-{sello}.json").write_text(
                json.dumps(proyecto, indent=1, ensure_ascii=False), encoding="utf-8")
            for k in ("casillas", "conexiones", "nuevas", "lianas", "precipicios", "puentes"):
                proyecto.pop(k, None)
            editor_casillas.PROYECTO.write_text(json.dumps(proyecto, indent=1, ensure_ascii=False), encoding="utf-8")
        tabla = texturas.lista(raw if raw is not None else hacer_mod.descomprimir(hacer_mod.original()))
        for png in list(texturas.EDITADAS.glob("*.png")):
            if png.stem not in tabla or Image.open(png).size != tuple(tabla[png.stem][1:3]):
                apartadas = texturas.EDITADAS.parent / f"editadas-antes-{sello}"
                apartadas.mkdir(exist_ok=True)
                png.rename(apartadas / png.name)
        if blender.BLEND.exists():
            blender.BLEND.rename(blender.BLEND.with_name(f"tablero.antes-{sello}.blend"))
    if raw is None:
        if hacer_mod.BASE.exists():
            hacer_mod.BASE_MAPA.unlink(missing_ok=True)
            hacer_mod.BASE_INFO.unlink(missing_ok=True)
    else:
        hacer_mod.BASE.mkdir(exist_ok=True)
        hacer_mod.BASE_INFO.write_text(json.dumps({
            "nombre": pendiente["nombre"], "origen": pendiente["origen"], "fecha": time.strftime("%Y-%m-%d %H:%M"),
            "compresion": hacer_mod.original()[0]}, ensure_ascii=False, indent=1), encoding="utf-8")
        hacer_mod.BASE_MAPA.write_bytes(raw)
    pendiente.clear()
    # todo lo que salia del mapa anterior se vuelve a sacar
    (CACHE / "escena.json").unlink(missing_ok=True)
    import shutil
    shutil.rmtree(texturas.ORIGINALES, ignore_errors=True)
    RAW, FIRMA = original(), firma_base()
    texturas.exportar(RAW)
    TABLA_TEX = texturas.lista(RAW)
    return {"ok": True, "base": info_base()}


def escena():
    """Triangulos del tablero agrupados por textura, en coordenadas del juego."""
    archivo = CACHE / "escena.json"
    if archivo.exists():
        return archivo.read_bytes()
    grupos = {}
    for p in modelo.piezas(RAW)[0]:
        if p["modelo"] in OCULTOS:
            continue
        m = p["matriz"]
        mundo = [[m[0] * x + m[1] * y + m[2] * z + m[3], m[4] * x + m[5] * y + m[6] * z + m[7],
                  m[8] * x + m[9] * y + m[10] * z + m[11]] for x, y, z in p["verts"]]
        for parte in p["partes"]:
            tex = next((t for t in parte["texturas"] if t.startswith("mr001_t") and not t.startswith(("mr001_t3", "mr001_t004"))),
                       "mr001_t000")  # (solo luces: agua)
            g = grupos.setdefault(tex, {"tex": tex, "pos": [], "uv": []})
            for tri in parte["caras"]:
                for v, u in tri:
                    g["pos"] += [round(c, 1) for c in mundo[v]]
                    uv = parte["uv"][u] if parte["uv"] and u is not None else (0, 0)
                    g["uv"] += [round(uv[0], 4), round(uv[1] if len(uv) > 1 else 0, 4)]
    datos = json.dumps(list(grupos.values()), separators=(",", ":")).encode()
    archivo.write_bytes(datos)
    return datos


def casillas3d():
    """La forma de cada casilla (en sus coordenadas, sin mover) para dibujarla como en el juego."""
    tablero = nuevas_casillas.anadir(RAW, editor_casillas.cargar_proyecto())
    res = {}
    for p in modelo.piezas(tablero)[0]:
        if p["modelo"] not in ("m001_77", "m001_78") or not all(q["uv"] for q in p["partes"]):
            continue  # las tmsh (camino) no tienen dibujo
        m = p["matriz"]
        pos, uv = [], []
        for parte in p["partes"]:
            for tri in parte["caras"]:
                for v, u in tri:
                    pos += [round(c, 2) for c in p["verts"][v]]
                    t = parte["uv"][u] if parte["uv"] and u is not None else (0, 0)
                    uv += [round(t[0], 4), round(t[1] if len(t) > 1 else 0, 4)]
        # giro del hueso (sin la posicion: el editor pone la casilla donde este ahora)
        res[p["hueso"]] = {"giro": [m[0], m[1], m[2], m[4], m[5], m[6], m[8], m[9], m[10]], "pos": pos, "uv": uv}
    return res


TEX_CASILLAS = CACHE / "casillas_tex"


def textura_casilla(nombre):
    """Las imagenes de los tipos de casilla (mr001_t500..t514, archivos sueltos del disco), en PNG."""
    png = TEX_CASILLAS / f"{nombre}.png"
    if not png.exists():
        import tempfile
        TEX_CASILLAS.mkdir(exist_ok=True)
        tool = Path(os.environ["LOCALAPPDATA"]) / "Wii Party Launcher/tools/dolphin/Dolphin/DolphinTool.exe"
        with tempfile.TemporaryDirectory() as tmp:
            subprocess.run([str(tool), "extract", "-i", hacer_mod.disco(), "-s", "mr001/pictures", "-o", tmp, "-q"],
                           check=True, creationflags=subprocess.CREATE_NO_WINDOW)
            for lz in Path(tmp).rglob("mr001_t5*.brtex.lz"):
                datos = hacer_mod.descomprimir(lz.read_bytes())
                for n, (ini, w, h, f, _) in texturas.lista(datos).items():
                    img = texturas.decodificar(datos[ini:ini + texturas.tamano(w, h, f)], w, h, f)
                    img.save(TEX_CASILLAS / f"{n}.png")
    return png.read_bytes()


def cambio():
    """Marca de la ultima vez que se guardo proyecto.json (el editor o la IA por MCP)."""
    try:
        return str(editor_casillas.PROYECTO.stat().st_mtime_ns)
    except FileNotFoundError:
        return ""


def estado():
    proyecto = editor_casillas.cargar_proyecto()
    proyecto["lianas"] = eventos.lianas_de(proyecto)
    proyecto.setdefault("precipicios", [])
    proyecto.setdefault("puentes", [])
    tablero = nuevas_casillas.anadir(RAW, proyecto)
    casillas = editor_casillas.publico(editor_casillas.leer(tablero))
    nuevas, copiables = {nv["nombre"] for nv in proyecto.get("nuevas", [])}, nuevas_casillas.copiables(tablero)
    for c in casillas:
        c["nueva"], c["copiable"] = c["nombre"] in nuevas, c["nombre"] in copiables and bool(c["opciones"])
    return {
        "casillas": casillas,
        "cambio": cambio(),
        "base": info_base(),
        "disco": info_disco(),
        "maximo_casillas": nuevas_casillas.MAXIMO,
        "nombres": editor_casillas.NOMBRES,
        "proyecto": proyecto,
        "texturas": [{"nombre": n, "ancho": t[1], "alto": t[2], "editada": (texturas.EDITADAS / f"{n}.png").exists()}
                     for n, t in sorted(TABLA_TEX.items())],
        "blender": (AQUI / "tablero.blend").exists(),
        "maximo_modelos": modelos.MAXIMO,
        "liana": {"maximo": eventos.MAXIMO, "distancia": eventos.DISTANCIA, "altura": eventos.ALTURA,
                  "pasos": eventos.PASOS_LIBRES},
        "precipicio": {"maximo": eventos.MAXIMO_PRECIPICIOS, "pasos": eventos.PASOS_PRECIPICIO},
        "puente": {"maximo": eventos.MAXIMO_PUENTES, "vano": eventos.VANO, "antes": eventos.ANTES,
                   "despues": eventos.DESPUES},
    }


def importar_modelo():
    """Abre la ventana de Windows para elegir el archivo, lo convierte y lo anade al proyecto."""
    import tkinter
    from tkinter import filedialog

    raiz = tkinter.Tk()
    raiz.withdraw()
    raiz.attributes("-topmost", True)
    ruta = filedialog.askopenfilename(parent=raiz, title="Elige el modelo exportado de Blender",
                                      initialdir=str(AQUI / "modelos"),
                                      filetypes=[("Modelos FBX", "*.fbx"), ("Todos", "*.*")])
    raiz.destroy()
    if not ruta:
        return {"cancelado": True}
    proyecto = editor_casillas.cargar_proyecto()
    usados = proyecto.setdefault("modelos", {})
    base = ident = modelos.identificador(ruta)
    n = 2
    while ident in usados and usados[ident].get("origen") != ruta:
        ident, n = f"{base}{n}", n + 1
    modelos.convertir(ruta, ident)
    usados[ident] = {"origen": ruta}
    editor_casillas.PROYECTO.write_text(json.dumps(proyecto, indent=1, ensure_ascii=False), encoding="utf-8")
    return {"ident": ident, "proyecto": proyecto}


def borrar_modelo(ident):
    proyecto = editor_casillas.cargar_proyecto()
    proyecto.get("modelos", {}).pop(ident, None)
    proyecto["colocados"] = [c for c in proyecto.get("colocados", []) if c.get("modelo") != ident]
    (modelos.CARPETA / f"{ident}.brres").unlink(missing_ok=True)
    editor_casillas.PROYECTO.write_text(json.dumps(proyecto, indent=1, ensure_ascii=False), encoding="utf-8")
    return {"proyecto": proyecto}


def guardar_proyecto(proyecto):
    tablero = bytearray(nuevas_casillas.anadir(RAW, proyecto))
    editor_casillas.aplicar(tablero, proyecto, avisar=lambda *_: None)  # comprueba antes de guardar
    eventos.comprobar(editor_casillas.leer(bytes(tablero)), proyecto.get("lianas", []),
                      proyecto.get("precipicios", []), proyecto.get("puentes", []))
    if len(proyecto.get("colocados", [])) > modelos.MAXIMO:
        raise ValueError(f"como mucho {modelos.MAXIMO} modelos colocados")
    editor_casillas.PROYECTO.write_text(json.dumps(proyecto, indent=1, ensure_ascii=False), encoding="utf-8")
    if "lianas" in proyecto:  # ya estan en proyecto.json
        eventos.CONFIG.unlink(missing_ok=True)


def construir():
    with construyendo:
        r = subprocess.run([sys.executable.replace("pythonw", "python"), "-B", str(AQUI / "hacer_mod.py")],
                           cwd=AQUI, capture_output=True, text=True, errors="replace",
                           creationflags=subprocess.CREATE_NO_WINDOW)
    salida = "\n".join(l for l in (r.stdout + r.stderr).splitlines() if not l.startswith("aviso:"))
    return {"ok": r.returncode == 0 and "installed" in salida, "salida": salida}


class Peticion(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def responder(self, cuerpo, tipo="application/json", codigo=200):
        if isinstance(cuerpo, (dict, list)):
            cuerpo = json.dumps(cuerpo, ensure_ascii=False).encode()
        self.send_response(codigo)
        self.send_header("Content-Type", tipo)
        self.send_header("Content-Length", str(len(cuerpo)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(cuerpo)

    def cuerpo(self):
        return self.rfile.read(int(self.headers.get("Content-Length", 0)))

    def manejar(self, metodo):
        global ultimo_latido, despedida
        ruta = unquote(urlparse(self.path).path)
        try:
            al_dia()
            if metodo == "GET" and ruta == "/":
                return self.responder((AQUI / "app" / "index.html").read_bytes(), "text/html; charset=utf-8")
            if metodo == "GET" and ruta == "/i18n.js":
                return self.responder((AQUI / "app" / "i18n.js").read_bytes(), "text/javascript; charset=utf-8")
            if metodo == "GET" and ruta == "/api/estado":
                return self.responder(estado())
            if metodo == "GET" and ruta == "/api/escena":
                return self.responder(escena())
            if metodo == "GET" and ruta.startswith("/tex/"):
                nombre = Path(ruta).stem
                if nombre not in TABLA_TEX:
                    return self.responder({"error": "no existe"}, codigo=404)
                png = texturas.EDITADAS / f"{nombre}.png"
                if "original" in self.path or not png.exists():
                    png = texturas.ORIGINALES / f"{nombre}.png"
                return self.responder(png.read_bytes(), "image/png")
            if metodo == "POST" and ruta == "/api/latido":
                ultimo_latido = time.time()
                return self.responder({})
            if metodo == "POST" and ruta == "/api/adios":
                despedida = time.time() + 0.001
                return self.responder({})
            if metodo == "GET" and ruta == "/api/casillas3d":
                return self.responder(casillas3d())
            if metodo == "GET" and ruta.startswith("/tex-casilla/"):
                nombre = Path(ruta).stem
                if nombre not in {f"mr001_t{i}" for i in range(500, 515)}:
                    return self.responder({"error": "no existe"}, codigo=404)
                return self.responder(textura_casilla(nombre), "image/png")
            if metodo == "GET" and ruta == "/api/cambio":
                return self.responder({"cambio": cambio()})
            if metodo == "POST" and ruta == "/api/proyecto":
                base = dict(p.split("=", 1) for p in urlparse(self.path).query.split("&") if "=" in p).get("base")
                if base is not None and base != cambio():  # alguien (la IA) lo ha cambiado mientras tanto
                    return self.responder({"ok": False, "conflicto": True,
                                           "error": "el proyecto ha cambiado desde fuera (IA)"})
                guardar_proyecto(json.loads(self.cuerpo()))
                return self.responder({"ok": True, "cambio": cambio()})
            if ruta.startswith("/api/textura/"):
                nombre = ruta.rsplit("/", 1)[1]
                if nombre not in TABLA_TEX:
                    return self.responder({"error": "no existe"}, codigo=404)
                destino = texturas.EDITADAS / f"{nombre}.png"
                if metodo == "DELETE":
                    destino.unlink(missing_ok=True)
                    return self.responder({"ok": True})
                img = Image.open(io.BytesIO(self.cuerpo())).convert("RGBA")
                img.resize(TABLA_TEX[nombre][1:3], Image.LANCZOS).save(destino)
                return self.responder({"ok": True})
            if metodo == "POST" and ruta in ("/api/casilla/nueva", "/api/casilla/borrar"):
                datos = json.loads(self.cuerpo())
                proyecto = datos["proyecto"]
                if ruta.endswith("nueva"):
                    nombre = nuevas_casillas.crear(RAW, proyecto, datos["casilla"])
                else:
                    nombre = None
                    nuevas_casillas.borrar(RAW, proyecto, datos["casilla"])
                    for k in ("lianas", "precipicios", "puentes"):
                        proyecto[k] = [l for l in proyecto.get(k, []) if l["casilla"] != datos["casilla"]]
                guardar_proyecto(proyecto)
                return self.responder({"ok": True, "nombre": nombre})
            if metodo == "POST" and ruta == "/api/modelo/importar":
                return self.responder(importar_modelo())
            if ruta.startswith("/api/modelo/"):
                ident = ruta.rsplit("/", 1)[1]
                if ident not in editor_casillas.cargar_proyecto().get("modelos", {}):
                    return self.responder({"error": "no existe"}, codigo=404)
                if metodo == "DELETE":
                    return self.responder(borrar_modelo(ident))
                return self.responder(modelos.vista(ident))
            if metodo == "POST" and ruta == "/api/disco/elegir":
                return self.responder(elegir_disco())
            if metodo == "POST" and ruta == "/api/base/elegir":
                return self.responder(elegir_base())
            if metodo == "POST" and ruta == "/api/base/quitar":
                return self.responder(quitar_base())
            if metodo == "POST" and ruta == "/api/base/usar":  # confirmado: aparta lo que no encaja
                return self.responder(usar_base(True))
            if metodo == "POST" and ruta == "/api/construir":
                return self.responder(construir())
            return self.responder({"error": "no encontrado"}, codigo=404)
        except ValueError as e:
            return self.responder({"error": str(e)}, codigo=400)
        except Exception as e:
            traceback.print_exc()
            return self.responder({"error": f"{type(e).__name__}: {e}"}, codigo=500)

    def do_GET(self):
        self.manejar("GET")

    def do_POST(self):
        self.manejar("POST")

    def do_DELETE(self):
        self.manejar("DELETE")


def abrir_ventana():
    url = f"http://127.0.0.1:{PUERTO}/"
    for edge in (Path(os.environ.get("ProgramFiles(x86)", "")) / "Microsoft/Edge/Application/msedge.exe",
                 Path(os.environ.get("ProgramFiles", "")) / "Microsoft/Edge/Application/msedge.exe"):
        if edge.exists():
            subprocess.Popen([str(edge), f"--app={url}", "--window-size=1400,900",
                              f"--user-data-dir={CACHE / 'ventana'}"])
            return
    webbrowser.open(url)


def vigilar(servidor):
    """Se cierra solo cuando la ventana lleva un rato cerrada.

    Al cerrar la ventana llega /api/adios y se cierra a los 15 s (si no vuelve). Si no llega, espera
    10 minutos sin latidos: con la ventana en segundo plano Windows los retrasa hasta un minuto.
    """
    while True:
        time.sleep(5)
        espera = 15 if despedida > ultimo_latido else 600
        if time.time() - ultimo_latido > espera and not construyendo.locked():
            servidor.shutdown()
            return


if __name__ == "__main__":
    escena()
    try:
        servidor = ThreadingHTTPServer(("127.0.0.1", PUERTO), Peticion)
    except OSError:  # ya estaba abierto
        if "--sin-ventana" not in sys.argv:
            abrir_ventana()
        sys.exit()
    print(time.strftime("%H:%M:%S"), "editor en marcha")
    if "--sin-ventana" not in sys.argv:
        abrir_ventana()
    threading.Thread(target=vigilar, args=(servidor,), daemon=True).start()
    servidor.serve_forever()
