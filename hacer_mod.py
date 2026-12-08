"""Crea e instala el mod del proyecto (casillas de proyecto.json, texturas y tablero.blend).

Lo usa el editor (Party Mod Editor.bat). A mano:   python hacer_mod.py
Necesita el Mod SDK (carpeta ../sdk) y tu disco PAL de Wii Party.
"""
import json
import os
import struct
import subprocess
import sys
import tempfile
import time
from pathlib import Path

AQUI = Path(__file__).resolve().parent
SDK = AQUI.parent / "sdk" / "WiiParty-ModSDK-0.2.0"


CONFIG_APP = Path(os.environ.get("APPDATA", AQUI)) / "party-mod-editor" / "config.json"  # la app de Rust lo comparte
CONFIG_VIEJA = CONFIG_APP.parent.parent / "casillas-locas" / "config.json"  # nombre antiguo
if not CONFIG_APP.exists() and CONFIG_VIEJA.exists():
    CONFIG_APP.parent.mkdir(parents=True, exist_ok=True)
    CONFIG_APP.write_bytes(CONFIG_VIEJA.read_bytes())


def id_disco(ruta):
    """El codigo del juego (SUPP01 = Wii Party europeo) de una ISO, WBFS, RVZ/WIA o CISO."""
    with open(ruta, "rb") as f:
        cab = f.read(0x8100)
    if cab[:4] == b"WBFS":
        ini = 0x200
    elif cab[:3] in (b"RVZ", b"WIA"):
        ini = 0x58  # la cabecera del disco va copiada dentro de la de WIA/RVZ
    elif cab[:4] == b"CISO":
        ini = 0x8000
    else:
        ini = 0
    return cab[ini:ini + 6].decode("ascii", "replace")


def disco_elegido():
    """El disco que eligio el usuario en la app (o en el editor), si sigue existiendo."""
    ruta = os.environ.get("PARTY_MOD_DISC") or os.environ.get("CASILLAS_DISCO")
    if not ruta and CONFIG_APP.exists():
        ruta = json.loads(CONFIG_APP.read_text(encoding="utf-8")).get("disco")
    return ruta if ruta and Path(ruta).is_file() else None


def guardar_disco(ruta):
    if id_disco(ruta) != "SUPP01":
        raise ValueError(f"ese disco es {id_disco(ruta)!r}: tiene que ser Wii Party europeo (SUPP01)")
    CONFIG_APP.parent.mkdir(parents=True, exist_ok=True)
    datos = json.loads(CONFIG_APP.read_text(encoding="utf-8")) if CONFIG_APP.exists() else {}
    datos["disco"] = str(ruta)
    CONFIG_APP.write_text(json.dumps(datos, ensure_ascii=False, indent=1), encoding="utf-8")


def disco():
    elegido = disco_elegido()
    if elegido:
        return elegido
    ajustes = Path(os.environ["APPDATA"]) / "dev.wiiparty.launcher" / "settings.json"
    if not ajustes.exists():
        sys.exit("No sé dónde está tu disco de Wii Party: elígelo en la app (o en Crear mod > Tu disco).")

    def buscar(x):
        if isinstance(x, dict):
            x = list(x.values())
        if isinstance(x, list):
            for v in x:
                yield from buscar(v)
        elif isinstance(x, str) and "(Europe)" in x and Path(x).is_file():
            yield x

    for ruta in buscar(json.loads(ajustes.read_text(encoding="utf-8"))):
        return ruta
    sys.exit("No encuentro tu disco europeo en los ajustes del launcher.")


def original():
    tool = Path(os.environ["LOCALAPPDATA"]) / "Wii Party Launcher/tools/dolphin/Dolphin/DolphinTool.exe"
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run([str(tool), "extract", "-i", disco(), "-s", "mr001/map.brres.lz",
                        "-o", str(Path(tmp) / "x"), "-q"], check=True)
        return next(Path(tmp).rglob("map.brres.lz")).read_bytes()


BASE = AQUI / "base"  # mapa modificado elegido en el editor (si no hay, se usa el del disco)
BASE_MAPA = BASE / "map.brres"
BASE_INFO = BASE / "base.json"
DISCOS = (".iso", ".rvz", ".wbfs", ".ciso", ".gcz", ".wia")


def mapa_base():
    """(modelo descomprimido, tipo de compresion) del mapa del que se parte."""
    if BASE_MAPA.exists():
        return BASE_MAPA.read_bytes(), json.loads(BASE_INFO.read_text(encoding="utf-8"))["compresion"]
    comprimido = original()
    return descomprimir(comprimido), comprimido[0]


def leer_mapa(ruta):
    """El modelo descomprimido de un archivo: map.brres.lz, map.brres o un disco (ISO, RVZ...)."""
    ruta = Path(ruta)
    if ruta.suffix.lower() in DISCOS:
        tool = Path(os.environ["LOCALAPPDATA"]) / "Wii Party Launcher/tools/dolphin/Dolphin/DolphinTool.exe"
        with tempfile.TemporaryDirectory() as tmp:
            r = subprocess.run([str(tool), "extract", "-i", str(ruta), "-s", "mr001/map.brres.lz",
                                "-o", str(Path(tmp) / "x"), "-q"], capture_output=True,
                               creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            encontrado = next(Path(tmp).rglob("map.brres.lz"), None)
            if r.returncode or not encontrado:
                raise ValueError("en ese disco no encuentro mr001/map.brres.lz (¿es Wii Party?)")
            datos = encontrado.read_bytes()
    else:
        datos = ruta.read_bytes()
    if datos[:1] and datos[0] in (0x10, 0x11):
        try:
            datos = descomprimir(datos)
        except Exception:
            raise ValueError("el archivo parece comprimido pero no se puede descomprimir")
    if datos[:4] != b"bres":
        raise ValueError("ese archivo no es un mapa (.brres)")
    return datos


def descomprimir(data):
    tipo, size, pos = data[0], int.from_bytes(data[1:4], "little"), 4
    if size == 0:
        size, pos = int.from_bytes(data[4:8], "little"), 8
    assert tipo in (0x10, 0x11), f"compresion desconocida {tipo:#x}"
    out = bytearray()
    while len(out) < size:
        flags = data[pos]
        pos += 1
        for bit in range(8):
            if len(out) >= size:
                break
            if not flags & (0x80 >> bit):
                out.append(data[pos])
                pos += 1
                continue
            a = data[pos] >> 4
            if tipo == 0x10:
                n, e = a + 3, 0
            elif a == 0:
                n, e = ((data[pos] & 0xF) << 4 | data[pos + 1] >> 4) + 0x11, 1
            elif a == 1:
                n, e = ((data[pos] & 0xF) << 12 | data[pos + 1] << 4 | data[pos + 2] >> 4) + 0x111, 2
            else:
                n, e = a + 1, 0
            dist = ((data[pos + e] & 0xF) << 8 | data[pos + e + 1]) + 1
            pos += e + 2
            for _ in range(n):
                out.append(out[-dist])
    return bytes(out)


def comprimir(raw, tipo):
    """LZ10 o LZ11, el mismo formato que el archivo original."""
    maximo = 18 if tipo == 0x10 else 0x1000
    out = bytearray([tipo]) + len(raw).to_bytes(3, "little")
    vistos = {}
    i, total = 0, len(raw)
    while i < total:
        marca = len(out)
        out.append(0)
        for bit in range(8):
            if i >= total:
                break
            largo, dist = 0, 0
            for j in reversed(vistos.get(raw[i:i + 3], ())):
                if i - j > 0x1000:
                    break
                n, tope = 0, min(maximo, total - i)
                while n < tope and raw[j + n] == raw[i + n]:
                    n += 1
                if n > largo:
                    largo, dist = n, i - j
                    if n == tope:
                        break
            paso = largo if largo >= 3 else 1
            for k in range(i, i + paso):
                lista = vistos.setdefault(raw[k:k + 3], [])
                lista.append(k)
                if len(lista) > 32:
                    del lista[0]
            if largo < 3:
                out.append(raw[i])
            else:
                out[marca] |= 0x80 >> bit
                d = dist - 1
                if tipo == 0x10:
                    out += bytes([(largo - 3) << 4 | d >> 8, d & 0xFF])
                elif largo <= 0x10:
                    out += bytes([(largo - 1) << 4 | d >> 8, d & 0xFF])
                elif largo <= 0x110:
                    n = largo - 0x11
                    out += bytes([n >> 4, (n & 0xF) << 4 | d >> 8, d & 0xFF])
                else:
                    n = largo - 0x111
                    out += bytes([0x10 | n >> 12, n >> 4 & 0xFF, (n & 0xF) << 4 | d >> 8, d & 0xFF])
            i += paso
    return bytes(out)


def casillas(d):
    """nombre de casilla -> posicion en el archivo de su numero ms_type (isla principal)."""
    s32 = lambda o: struct.unpack_from(">i", d, o)[0]
    texto = lambda o: bytes(d[o:o + s32(o - 4)]).decode("latin-1")

    def grupo(o):
        for i in range(1, s32(o + 4) + 1):
            e = o + 8 + i * 16
            yield texto(o + s32(e + 8)), o + s32(e + 12)

    mdl = d.find(b"MDL0")
    while mdl >= 0:
        if s32(mdl + 0x14):
            huesos = dict(grupo(mdl + s32(mdl + 0x14)))
            if "ms_mount" in huesos:
                res = {}
                for nombre, o in huesos.items():
                    if not s32(o + 0x6C):
                        continue
                    datos = dict(grupo(o + s32(o + 0x6C) + 4))
                    if "ms_type" in datos:
                        e = datos["ms_type"]
                        res[nombre] = (e + s32(e + 4), set(datos))
                return res
        mdl = d.find(b"MDL0", mdl + 4)
    sys.exit("No encuentro las casillas en el modelo.")


def slug(texto):
    """'Ana' + 'Crazy spaces' -> 'ana.crazy-spaces' (lo que pide el id de wpmod.json)."""
    import re
    return re.sub(r"[^a-z0-9]+", "-", texto.lower()).strip("-") or "mod"


def especificacion_mod(proyecto):
    """wpmod.json = el que ya hay (o wpmod.plantilla.json) + los datos de "Tu mod" del proyecto."""
    ruta = AQUI / "wpmod.json"
    if not ruta.exists():
        ruta = AQUI / "wpmod.plantilla.json"
    especificacion = json.loads(ruta.read_text(encoding="utf-8"))
    mod = proyecto.get("mod") or {}
    if mod.get("nombre"):
        autor = mod.get("autor") or "anonymous"
        especificacion["id"] = f"{slug(autor)}.{slug(mod['nombre'])}"
        especificacion["name"] = {"en": mod["nombre"], "es": mod["nombre"]}
        especificacion["authors"] = [autor]
        texto = mod.get("descripcion") or mod["nombre"]
        especificacion["description"] = {"en": texto, "es": texto}
    if mod.get("version"):
        especificacion["version"] = mod["version"]
    return especificacion


def main():
    base, compresion = mapa_base()
    raw = bytearray(base)
    if BASE_MAPA.exists():
        print(f"mapa base: {json.loads(BASE_INFO.read_text(encoding='utf-8'))['nombre']}")
    import editor_casillas  # proyecto.json: tipos, posiciones y caminos
    import nuevas_casillas  # casillas anadidas en el editor

    try:
        proyecto = editor_casillas.cargar_proyecto()
        raw = bytearray(nuevas_casillas.anadir(bytes(raw), proyecto))
        if proyecto.get("nuevas"):
            print(f"casillas nuevas: {len(proyecto['nuevas'])}")
        editor_casillas.aplicar(raw, proyecto)
    except ValueError as e:
        sys.exit(f"Casillas: {e}")

    import texturas  # PNG de texturas/editadas/

    texturas.aplicar(raw)

    import blender  # piezas deformadas en tablero.blend, si existe

    blender.aplicar(raw)

    nuevo_lz = comprimir(bytes(raw), compresion)
    assert descomprimir(nuevo_lz) == bytes(raw), "la compresion ha fallado"
    destino = AQUI / "files/disc/mr001/map.brres.lz"
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_bytes(nuevo_lz)
    print(f"map.brres.lz: {len(nuevo_lz)} bytes")

    # Modelos nuevos: sus archivos y, si hay alguno colocado, el codigo C++ que los pone
    import modelos

    try:
        archivos_modelos, codigo = modelos.generar(editor_casillas.cargar_proyecto())
    except ValueError as e:
        sys.exit(f"Modelos: {e}")

    # Eventos extra (lianas de eventos.json): mas codigo C++ en el mismo mod
    import eventos

    try:
        codigo_eventos = eventos.generar(editor_casillas.leer(bytes(raw)), editor_casillas.cargar_proyecto())
    except ValueError as e:
        sys.exit(f"Eventos: {e}")
    if codigo_eventos:
        if codigo:
            codigo["mr001"]["sources"] += codigo_eventos["mr001"]["sources"]
            codigo["mr001"]["hooks"].update(codigo_eventos["mr001"]["hooks"])
        else:
            codigo = codigo_eventos
    especificacion = especificacion_mod(editor_casillas.cargar_proyecto())
    especificacion["patches"] = [{"type": "files", "files": [
        {"disc": "/mr001/map.brres.lz", "file": "disc/mr001/map.brres.lz"}] + archivos_modelos}]
    especificacion.pop("code", None)
    if codigo:
        especificacion["code"] = codigo
        print(f"modelos colocados: {sum(1 for _ in editor_casillas.cargar_proyecto().get('colocados', []))}")
    (AQUI / "wpmod.json").write_text(json.dumps(especificacion, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    # Empaquetar con el SDK (compila el codigo si lo hay)
    sys.path.insert(0, str(SDK))
    import wpmod

    tablas = wpmod.setup()
    informe = wpmod.wpcheck.Report()
    wpmod.spec_checks(AQUI, especificacion, informe)
    if codigo and not informe.errors:
        wpmod.ensure_compiler()
    if informe.errors:
        sys.exit(wpmod.show(informe, "wpmod.json"))
    paquete = wpmod.build(AQUI, False, None)
    if wpmod.show(wpmod.check_built(paquete, tablas, None, informe), paquete.name):
        sys.exit(1)
    instalar(paquete)


def instalar(paquete):
    """PartyLauncher usa su propia copia del mod: sin esto los cambios no llegan al juego.
    Se abre con el paquete, igual que hace play.py del SDK."""
    if os.environ.get("SIN_INSTALAR"):
        print("(sin instalar)")
        return
    tareas = subprocess.run(["tasklist", "/fi", "imagename eq wp-launcher.exe"],
                            capture_output=True, text=True, errors="replace").stdout
    if "wp-launcher.exe" in tareas:
        sys.exit("\nNO INSTALADO: cierra PartyLauncher y vuelve a ejecutar esto.")
    programa = Path(os.environ["LOCALAPPDATA"]) / "Wii Party Launcher/wp-launcher.exe"
    informe = Path(os.environ["APPDATA"]) / "dev.wiiparty.launcher/play.log"
    desde = time.time() - 1
    subprocess.Popen([str(programa), "--log", str(paquete)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                     creationflags=subprocess.DETACHED_PROCESS)
    for _ in range(300):
        if informe.is_file() and informe.stat().st_mtime >= desde:
            print("PartyLauncher:", informe.read_text(encoding="utf-8", errors="replace").strip())
            return
        time.sleep(0.1)
    print("PartyLauncher no ha confirmado la instalacion.")


if __name__ == "__main__":
    main()
