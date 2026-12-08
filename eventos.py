"""Eventos extra del tablero (de momento: lianas como la de tarzan1).

Se configuran en eventos.json:
    {"lianas": [{"casilla": "msh8"}]}
Al pasar (o caer) por esa casilla sale el reto de la liana: tiras un dado y vas
colgado ese numero de casillas hacia delante. La liana se cuelga sola encima del
camino, delante de la casilla (o donde digas con "pos": [x, y, z]).

hacer_mod.py llama a generar() y mete el codigo C++ en el mod.
"""
import json
import math
from pathlib import Path

AQUI = Path(__file__).resolve().parent
CONFIG = AQUI / "eventos.json"
CODIGO = AQUI / "eventos_generados.cpp"

# La liana original: gancho del arbol (hook_tarzan en m001_04) y su casilla (tmsh2)
GANCHO = (-2685.0, 700.0, 2895.0)
DISTANCIA = 630.0   # de la casilla a la liana, por el camino (como la original)
ALTURA = 498.0      # de la liana sobre el camino (como la original)
MARCA = 0x80000000  # marca de casilla que el juego no usa: la comparten todas las lianas extra
PASOS_LIBRES = 6    # el dado puede llevarte hasta 6 casillas


def cargar():
    if not CONFIG.exists():
        return {}
    return json.loads(CONFIG.read_text(encoding="utf-8"))


def _siguiente(casillas, c):
    return casillas[c["conexiones"][0]["destino"]] if c["conexiones"] else None


def posicion_liana(casillas, nombre):
    """Punto del camino a DISTANCIA de la casilla, elevado ALTURA."""
    c = casillas[nombre]
    p, falta = c["pos"], DISTANCIA
    while True:
        s = _siguiente(casillas, c)
        if s is None:
            break
        d = math.dist(p, s["pos"])
        if d >= falta:
            t = falta / d
            p = [a + (b - a) * t for a, b in zip(p, s["pos"])]
            break
        falta -= d
        p, c = s["pos"], s
    return [p[0], p[1] + ALTURA, p[2]]


MAXIMO = 6  # cada liana carga su arbol: no pasarse con la memoria
MARCA_PRECIPICIO = 0x00000001  # otra marca que el juego no usa: la de los precipicios extra
MAXIMO_PRECIPICIOS = 10
PASOS_PRECIPICIO = 3  # el precipicio cruza la casilla y las siguientes


# El puente colgante original (bridge1 -> bridge2): ganchos hook_bridge1/2 de m001_04 y sus casillas.
# El juego guarda cuantas tablas tiene en una variable compartida por todos los puentes, asi que
# los puentes extra miden exactamente lo mismo que el original (mismo numero de tablas).
PUENTE_GANCHOS = ((-4618.0, 550.0, -282.0), (-4392.0, 550.0, -1563.0))
PUENTE_CASILLAS = ((-4639.0, 551.0, -164.0), (-4367.0, 555.0, -1682.0))  # tmsh4, tmsh5
VANO = math.dist(PUENTE_GANCHOS[0][::2], PUENTE_GANCHOS[1][::2])          # largo del puente
ANTES = math.dist(PUENTE_CASILLAS[0][::2], PUENTE_GANCHOS[0][::2])        # casilla -> principio
DESPUES = math.dist(PUENTE_GANCHOS[1][::2], PUENTE_CASILLAS[1][::2])      # final -> casilla siguiente
MAXIMO_PUENTES = 3


def puentes_de(proyecto):
    return (proyecto or {}).get("puentes", [])


def puente(casillas, nombre):
    """(principio, final, donde deberia estar la casilla siguiente, nombre de la siguiente) del puente."""
    a = casillas[nombre]
    b = _siguiente(casillas, a)
    if b is None:
        raise ValueError(f"puente: {nombre} no tiene casilla siguiente")
    dx, dz = b["pos"][0] - a["pos"][0], b["pos"][2] - a["pos"][2]
    largo = math.hypot(dx, dz) or 1.0
    dx, dz = dx / largo, dz / largo
    y = a["pos"][1]
    ini = [a["pos"][0] + dx * ANTES, y, a["pos"][2] + dz * ANTES]
    fin = [ini[0] + dx * VANO, y, ini[2] + dz * VANO]
    otra = [fin[0] + dx * DESPUES, y, fin[2] + dz * DESPUES]
    return ini, fin, otra, b["nombre"]


def lianas_de(proyecto):
    """Las lianas del proyecto (antes estaban en eventos.json)."""
    if proyecto and "lianas" in proyecto:
        return proyecto["lianas"]
    return cargar().get("lianas", [])


def precipicios_de(proyecto):
    return (proyecto or {}).get("precipicios", [])


def comprobar(casillas, lianas, precipicios=(), puentes=()):
    if len(puentes) > MAXIMO_PUENTES:
        raise ValueError(f"como mucho {MAXIMO_PUENTES} puentes extra")
    if len(lianas) > MAXIMO:
        raise ValueError(f"como mucho {MAXIMO} lianas extra")
    if len(precipicios) > MAXIMO_PRECIPICIOS:
        raise ValueError(f"como mucho {MAXIMO_PRECIPICIOS} precipicios extra")
    vistas = set()
    for que, lista in (("liana", lianas), ("precipicio", precipicios), ("puente", puentes)):
        for l in lista:
            if l["casilla"] in vistas:
                raise ValueError(f"{que}: {l['casilla']} ya tiene otro reto")
            vistas.add(l["casilla"])
            c = casillas.get(l["casilla"])
            if c is None or c["zona"] != "isla":
                raise ValueError(f"{que}: no hay casilla {l['casilla']} en la isla")
            if c["eventos"]:
                raise ValueError(f"{que}: {l['casilla']} ya tiene un evento del juego")
            if que == "puente":
                if len(c["conexiones"]) != 1:
                    raise ValueError(f"puente: {l['casilla']} tiene que tener una sola casilla siguiente")
                b = _siguiente(casillas, c)
                if b is None or b["eventos"]:
                    raise ValueError(f"puente: la casilla de despues de {l['casilla']} no puede tener eventos")
    # precipicios y puentes comparten marca: dos no pueden ser a la vez la siguiente de la misma casilla
    retos = {l["casilla"] for l in list(precipicios) + list(puentes)}
    for c in casillas.values():
        juntos = [k["destino"] for k in c["conexiones"] if k["destino"] in retos]
        if len(juntos) > 1:
            raise ValueError(f"{' y '.join(juntos)} salen de la misma casilla ({c['nombre']}): "
                             "solo una puede tener precipicio o puente")


def camino_libre(casillas, nombre, pasos):
    """Cuantas casillas normales seguidas hay delante (hasta pasos) y donde se corta."""
    s, n = casillas[nombre], 0
    while n < pasos:
        s = _siguiente(casillas, s)
        if s is None or s["tipo"] in (9, 10) or len(s["conexiones"]) != 1:
            return n, s["nombre"] if s else None
        n += 1
    return n, None


def generar(casillas, proyecto=None, avisar=print):
    """casillas: las del tablero final (editor_casillas.leer). Devuelve la parte "code" o None."""
    lianas, precipicios, puentes = lianas_de(proyecto), precipicios_de(proyecto), puentes_de(proyecto)
    if not lianas and not precipicios and not puentes:
        return None
    comprobar(casillas, lianas, precipicios, puentes)
    filas = []
    for l in lianas:
        nombre = l["casilla"]
        n, para = camino_libre(casillas, nombre, PASOS_LIBRES)
        if n < PASOS_LIBRES:
            avisar(f"aviso: la liana de {nombre} tiene solo {n} casillas normales delante "
                   f"(con un dado mayor caerias en {para or 'el final'})")
        pos = l.get("pos") or posicion_liana(casillas, nombre)
        avisar(f"liana extra en {nombre}: cuelga en ({pos[0]:.0f}, {pos[1]:.0f}, {pos[2]:.0f})")
        filas.append(f'    {{"{nombre}", {pos[0]:.1f}f, {pos[1]:.1f}f, {pos[2]:.1f}f}}')
    filas.append("    {0, 0.0f, 0.0f, 0.0f}")
    precs = []
    for l in precipicios:
        n, para = camino_libre(casillas, l["casilla"], PASOS_PRECIPICIO)
        if n < PASOS_PRECIPICIO:
            avisar(f"aviso: el precipicio de {l['casilla']} tiene solo {n} casillas normales delante")
        avisar(f"precipicio extra en {l['casilla']}")
        precs.append(f'    "{l["casilla"]}"')
    precs.append("    0")
    filas_p = []
    for l in puentes:
        ini, fin, otra, sig = puente(casillas, l["casilla"])
        lejos = math.dist(otra, casillas[sig]["pos"])
        if lejos > 80:
            avisar(f"aviso: {sig} esta a {lejos:.0f} del final del puente de {l['casilla']}: "
                   "en el editor, quita y vuelve a poner el puente para colocarla")
        avisar(f"puente extra en {l['casilla']} hacia {sig}")
        filas_p.append(f'    {{"{l["casilla"]}", {{{ini[0]:.1f}f, {ini[1]:.1f}f, {ini[2]:.1f}f}}, '
                       f'{{{fin[0]:.1f}f, {fin[1]:.1f}f, {fin[2]:.1f}f}}}}')
    filas_p.append("    {0, {0.0f, 0.0f, 0.0f}, {0.0f, 0.0f, 0.0f}}")
    CODIGO.write_text(PLANTILLA.replace("@FILAS@", ",\n".join(filas)).replace("@PUENTES@", ",\n".join(filas_p)).replace("@PRECIPICIOS@", ",\n".join(precs))
                      .replace("@MARCA_PRECIPICIO@", f"0x{MARCA_PRECIPICIO:08X}u")
                      .replace("@MARCA@", f"0x{MARCA:08X}u").replace("@GANCHO@", ", ".join(f"{v:.1f}f" for v in GANCHO)),
                      encoding="utf-8")
    return {"mr001": {"sources": [CODIGO.name], "hooks": {
        "Island_challengeActions": "CasillasLocas_retos",
        "Tarzan_action": "CasillasLocas_lianaReto",
        "Player_step": "CasillasLocas_paso"}}}


PLANTILLA = """// Generado por eventos.py: no lo edites a mano, se rehace al crear el mod.
// Lianas extra: el mismo reto que la liana de tarzan1, en otras casillas.
// Todas comparten una marca de casilla que el juego no usa; al pasar por una casilla con la marca,
// el juego avisa a todas las lianas extra y CasillasLocas_lianaReto deja seguir solo a la suya.
#include "types.h"
#include "wp/mod/mod.h"
#include "wp/mod/log.h"
#include "wp/mod/hooks_mr001.h"
#include "wp/MathUtil.hpp"
#include "wp/mr001/Island.hpp"
#include "wp/mr001/SpaceManager.hpp"
#include "wp/mr001/ActionManager.hpp"

struct LianaExtra {
    const char* casilla;
    f32 x, y, z;
};

// La ultima fila es solo de cierre
static const LianaExtra kLianas[] = {
@FILAS@
};
static const u32 kNum = sizeof(kLianas) / sizeof(kLianas[0]) - 1;
static const u32 kMarca = @MARCA@;

// Donde cuelga la liana original (su arbol esta dibujado alrededor de este punto)
static const f32 kGancho[3] = {@GANCHO@};

// Las lianas creadas en esta partida y su casilla
static Tarzan* sLianas[kNum + 1];
static Space* sCasillas[kNum + 1];
static u32 sCreadas;

static void crearLianas(SpaceManager* sm) {
    sCreadas = 0;
    for (u32 i = 0; i < kNum; i++) {
        const LianaExtra& l = kLianas[i];
        Space* s = sm ? sm->findByName(l.casilla) : 0;
        if (s == 0) {
            WP_LOG("liana extra: no encuentro la casilla %s", l.casilla);
            continue;
        }
        if (!s->hasFlag(kMarca))
            s->mFlags.push_back((SpaceFlag)kMarca);
        Vec pos = {l.x, l.y, l.z};
        Tarzan* t = new Tarzan(&pos, kMarca); // se apunta solo en el ActionManager
        // Su arbol sale donde el original: lo movemos lo mismo que la liana
        if (t->mModel.get())
            t->mModel->setPos(l.x - kGancho[0], l.y - kGancho[1], l.z - kGancho[2]);
        // La cuerda mira a su casilla (el juego la gira hacia la ultima casilla con la marca)
        if (t->mVines.size()) {
            nw4r::math::VEC3 c = s->getPos();
            t->vine()->setRot(0.0f, atan2Deg(-(l.x - c.x), -(l.z - c.z)), 0.0f);
        }
        sLianas[sCreadas] = t;
        sCasillas[sCreadas] = s;
        sCreadas++;
        WP_LOG("liana extra en %s (%d, %d, %d)", l.casilla, (int)l.x, (int)l.y, (int)l.z);
    }
}

// true = esta liana no es la de esta casilla: el juego no hace su reto
WP_EXPORT bool CasillasLocas_lianaReto(Tarzan* vine, Player* player, Space* space) {
    for (u32 i = 0; i < sCreadas; i++)
        if (sLianas[i] == vine)
            return sCasillas[i] != space;
    return false; // la liana original
}

// --- Precipicios extra (el reto de cliff1): si fallas la tirada, caes a la cueva del volcan ---
// Comparten la marca @MARCA_PRECIPICIO@ y el juego no deja filtrar su reto, asi que cada precipicio
// solo lleva la marca "encendida" cuando el jugador va a pisar su casilla (CasillasLocas_paso).
static const char* const kPrecipicios[] = {
@PRECIPICIOS@
};
static const u32 kNumPrec = sizeof(kPrecipicios) / sizeof(kPrecipicios[0]) - 1;
static const u32 kMarcaPrec = @MARCA_PRECIPICIO@;
// Retos con interruptor (precipicios y puentes): su accion y su casilla
static Action* sPrec[kNumPrec + 4];
static Space* sPrecCasilla[kNumPrec + 4];
static u32 sPrecCreados;

static void crearPrecipicios(SpaceManager* sm) {
    sPrecCreados = 0;
    for (u32 i = 0; i < kNumPrec; i++) {
        Space* s = sm ? sm->findByName(kPrecipicios[i]) : 0;
        if (s == 0) {
            WP_LOG("precipicio extra: no encuentro la casilla %s", kPrecipicios[i]);
            continue;
        }
        if (!s->hasFlag(kMarcaPrec))
            s->mFlags.push_back((SpaceFlag)kMarcaPrec);
        CliffEdge* c = new CliffEdge(0, 0); // apagado hasta que alguien vaya a pisar su casilla
        sPrec[sPrecCreados] = c;
        sPrecCasilla[sPrecCreados] = s;
        sPrecCreados++;
        WP_LOG("precipicio extra en %s", kPrecipicios[i]);
    }
}

// --- Puentes colgantes extra (el de bridge1): el jugador cruza por las tablas hasta la casilla siguiente ---
// Miden lo mismo que el original: el juego cuenta las tablas con una sola variable para todos los puentes.
struct PuenteExtra {
    const char* casilla;
    f32 ini[3];
    f32 fin[3];
};
static const PuenteExtra kPuentes[] = {
@PUENTES@
};
static const u32 kNumPuentes = sizeof(kPuentes) / sizeof(kPuentes[0]) - 1;

static void crearPuentes(SpaceManager* sm) {
    for (u32 i = 0; i < kNumPuentes && sPrecCreados < kNumPrec + 4; i++) {
        const PuenteExtra& p = kPuentes[i];
        Space* s = sm ? sm->findByName(p.casilla) : 0;
        if (s == 0) {
            WP_LOG("puente extra: no encuentro la casilla %s", p.casilla);
            continue;
        }
        if (!s->hasFlag(kMarcaPrec))
            s->mFlags.push_back((SpaceFlag)kMarcaPrec);
        Vec ini = {p.ini[0], p.ini[1], p.ini[2]};
        Vec fin = {p.fin[0], p.fin[1], p.fin[2]};
        SuspensionBridge* b = new SuspensionBridge(&ini, &fin, 0, 0); // apagado como los precipicios
        sPrec[sPrecCreados] = b;
        sPrecCasilla[sPrecCreados] = s;
        sPrecCreados++;
        WP_LOG("puente extra en %s (%d tablas)", p.casilla, (int)b->mBoards.size());
    }
}

// Un jugador empieza a andar hacia la siguiente casilla: enciende solo el reto de esa casilla
WP_EXPORT void CasillasLocas_paso(Player* player) {
    if (sPrecCreados == 0)
        return;
    Space* actual = *(Space**)((u8*)player + 0x2e8);    // PlayerStatus::mSpace
    Space* siguiente = *(Space**)((u8*)player + 0x2ec); // PlayerStatus::mNextSpace
    for (u32 i = 0; i < sPrecCreados; i++) {
        Space* s = sPrecCasilla[i];
        bool cerca = s == siguiente;
        if (actual && !cerca) {
            int n = actual->getNextNum();
            for (int k = 0; k < n; k++)
                if (actual->getNext(k) == s)
                    cerca = true;
        }
        sPrec[i]->mSpaceFlagA = cerca ? kMarcaPrec : 0;
    }
}

// Se llama justo despues de que el juego crea sus retos (los originales incluidos)
WP_EXPORT void CasillasLocas_retos(Island* island) {
    crearLianas(island->mSpaceManager);
    crearPrecipicios(island->mSpaceManager);
    crearPuentes(island->mSpaceManager);
}

WP_CHECK(Island_challengeActions, CasillasLocas_retos);
WP_CHECK(Tarzan_action, CasillasLocas_lianaReto);
WP_CHECK(Player_step, CasillasLocas_paso);
"""
