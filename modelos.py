"""Modelos nuevos: convertir .fbx/.dae a .brres (RiiStudio) y generar el codigo que los coloca.

proyecto.json:
  "modelos":   {"arbol": {"origen": "C:/.../arbol.fbx"}}            modelos importados
  "colocados": [{"modelo": "arbol", "pos": [x, y, z], "giro": 0, "escala": 1}]
"""
import json
import re
import shutil
import subprocess
from pathlib import Path

import modelo

AQUI = Path(__file__).resolve().parent
RIISTUDIO = AQUI.parent / "herramientas" / "RiiStudio" / "rszst.exe"
CARPETA = AQUI / "files" / "disc" / "casillas_locas"   # en el disco del juego: /casillas_locas/
DISCO = "/casillas_locas"
CODIGO = AQUI / "modelos_generados.cpp"
MAXIMO = 40  # el kit vfx admite 48 por mod


def identificador(nombre):
    base = re.sub(r"[^a-z0-9_]", "_", Path(nombre).stem.lower()).strip("_")[:20] or "modelo"
    return base if base[0].isalpha() else "m_" + base


def convertir(origen, ident):
    """Convierte el archivo de Blender (.fbx o .dae) a files/disc/casillas_locas/<ident>.brres."""
    origen = Path(origen).resolve()
    if origen.suffix.lower() != ".fbx":
        raise ValueError("el modelo tiene que ser .fbx (en Blender: Archivo > Exportar > FBX)")
    if not RIISTUDIO.exists():
        raise ValueError(f"no encuentro RiiStudio en {RIISTUDIO}")
    CARPETA.mkdir(parents=True, exist_ok=True)
    destino = CARPETA / f"{ident}.brres"
    temporal = destino.with_suffix(".tmp.brres")
    # 1 metro de Blender = 100 unidades del juego. RiiStudio 5.11.5 aplica la escala dos veces:
    # medido con el arbol de ejemplo (4,5 m): --scale 1000 da 450 unidades.
    escala = "1000"
    r = subprocess.run([str(RIISTUDIO), "import-brres", str(origen), str(temporal), "--scale", escala,
                        "--mipmaps", "--merge-mats", "--auto-transparency", "--fuse-vertices",
                        "--model-name", ident], cwd=origen.parent, capture_output=True, text=True,
                       errors="replace", creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    if not temporal.exists():
        raise ValueError("RiiStudio no ha podido convertirlo:\n" + (r.stdout + r.stderr)[-1500:])
    raw = temporal.read_bytes()
    piezas, _ = modelo.piezas(raw)
    if not piezas:
        temporal.unlink()
        raise ValueError("el modelo convertido esta vacio (tiene esqueleto o no tiene caras?)")
    temporal.replace(destino)
    return destino


def vista(ident):
    """Triangulos del modelo (en sus coordenadas) y sus texturas, para el editor."""
    import texturas
    from PIL import Image
    import base64
    import io

    raw = (CARPETA / f"{ident}.brres").read_bytes()
    tabla = texturas.lista(raw)
    imagenes = {}
    for nombre, (pos, ancho, alto, formato, _) in tabla.items():
        try:
            img = texturas.decodificar(raw[pos:pos + texturas.tamano(ancho, alto, formato)], ancho, alto, formato)
        except KeyError:  # un formato que el editor no sabe leer: gris
            img = Image.new("RGBA", (ancho, alto), (160, 160, 160, 255))
        buf = io.BytesIO()
        img.save(buf, "PNG")
        imagenes[nombre] = "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()
    grupos = {}
    for p in modelo.piezas(raw)[0]:
        m = p["matriz"]
        mundo = [[m[0] * x + m[1] * y + m[2] * z + m[3], m[4] * x + m[5] * y + m[6] * z + m[7],
                  m[8] * x + m[9] * y + m[10] * z + m[11]] for x, y, z in p["verts"]]
        for parte in p["partes"]:
            tex = parte["texturas"][0] if parte["texturas"] else ""
            g = grupos.setdefault(tex, {"tex": tex, "pos": [], "uv": []})
            for tri in parte["caras"]:
                for v, u in tri:
                    g["pos"] += [round(c, 2) for c in mundo[v]]
                    uv = parte["uv"][u] if parte["uv"] and u is not None else (0, 0)
                    g["uv"] += [round(uv[0], 4), round(uv[1] if len(uv) > 1 else 0, 4)]
    return {"grupos": list(grupos.values()), "imagenes": imagenes}


def generar(proyecto):
    """Para el empaquetado: (archivos del parche "files", parte "code" de wpmod.json o None)."""
    colocados = [c for c in proyecto.get("colocados", []) if c.get("modelo") in proyecto.get("modelos", {})]
    if len(colocados) > MAXIMO:
        raise ValueError(f"como mucho {MAXIMO} modelos colocados (hay {len(colocados)})")
    usados = sorted({c["modelo"] for c in colocados})
    for ident in usados:
        if not (CARPETA / f"{ident}.brres").exists():
            raise ValueError(f"falta el archivo del modelo {ident}: vuelve a importarlo")
    archivos = [{"disc": f"{DISCO}/{i}.brres", "file": f"disc/casillas_locas/{i}.brres"} for i in usados]
    if not colocados:
        return archivos, None
    filas = ",\n".join(
        f'    {{"{DISCO}/{c["modelo"]}.brres", "{c["modelo"]}", {c["pos"][0]:.1f}f, {c["pos"][1]:.1f}f, '
        f'{c["pos"][2]:.1f}f, {float(c.get("giro", 0)):.1f}f, {float(c.get("escala", 1)):.3f}f}}'
        for c in colocados)
    CODIGO.write_text(PLANTILLA.replace("@FILAS@", filas), encoding="utf-8")
    codigo = {"mr001": {"sources": [CODIGO.name], "hooks": {
        "Island_setupBoard": "CasillasLocas_setupBoard",
        "Island_calc": "CasillasLocas_calc",
        "Island_destroy": "CasillasLocas_destroy"}}}
    return archivos, codigo


PLANTILLA = """// Generado por el editor (modelos.py): no lo edites a mano, se rehace al crear el mod.
// Pone en el tablero los modelos colocados en el editor.
#include "types.h"
#include "wp/mod/mod.h"
#include "wp/mod/log.h"
#include "wp/mod/hooks_mr001.h"
#include "wp/mod/vfx.h"

struct Colocado {
    const char* res;
    const char* mdl;
    f32 x, y, z, giro, escala;
};

static const Colocado kColocados[] = {
@FILAS@
};

static vfx::Set sModelos;
static bool sPuestos;

WP_EXPORT void CasillasLocas_setupBoard(Island* island, int newGame, int isMinigameSpace) {
    if (sPuestos)
        sModelos.release();
    int n = 0;
    for (u32 i = 0; i < sizeof(kColocados) / sizeof(kColocados[0]); i++) {
        const Colocado& c = kColocados[i];
        cs::Model* m = sModelos.model(c.res, c.mdl, vfx::GROUP_MAP);
        if (m == 0)
            continue;
        m->setPos(c.x, c.y, c.z);
        m->setRot(0.0f, c.giro, 0.0f);
        m->setScale(c.escala);
        n++;
    }
    sPuestos = true;
    WP_LOG("%d modelos colocados", n);
}

WP_EXPORT void CasillasLocas_calc(Island* island) {
    sModelos.update();
}

WP_EXPORT void CasillasLocas_destroy(Island* island) {
    sModelos.release();
    sPuestos = false;
}

WP_CHECK(Island_setupBoard, CasillasLocas_setupBoard);
WP_CHECK(Island_calc, CasillasLocas_calc);
WP_CHECK(Island_destroy, CasillasLocas_destroy);
"""
