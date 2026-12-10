"""New models: convert .fbx to .brres (RiiStudio) and generate the code that places them.

project.json:
  "models": {"tree": {"source": "C:/.../tree.fbx"}}                          imported models
  "placed": [{"model": "tree", "pos": [x, y, z], "rotation": 0, "scale": 1}]   models on the board
  "accessories": [{"model": "pm_party_hat", "bone": "head", "pos": [0, 58, 0],   worn by every Mii on the board
                   "rot": [0, 0, 0], "scale": 1.6}]
"""
import re
import subprocess
from pathlib import Path

import geometry

HERE = Path(__file__).resolve().parent
RIISTUDIO = next((p for p in (HERE.parent / "tools" / "RiiStudio" / "rszst.exe",
                              HERE.parent / "herramientas" / "RiiStudio" / "rszst.exe") if p.exists()),
                 HERE.parent / "tools" / "RiiStudio" / "rszst.exe")
FOLDER = HERE / "files" / "disc" / "party_mod"   # on the game disc: /party_mod/
DISC_FOLDER = "/party_mod"
CODE = HERE / "generated_models.cpp"
MAX_PLACED = 40  # the vfx kit allows 48 per mod
MAX_ACCESSORIES = 3  # each one is a model per player (4)
# Accessories that come with the editor (models/accessories/), converted the first time they are used
BUILTIN_ACCESSORIES = {"pm_party_hat": "party_hat", "pm_crown": "crown"}
ACCESSORY_DEFAULTS = {"pm_party_hat": {"pos": [0, 58, 0], "scale": 1.6}, "pm_crown": {"pos": [0, 52, 0], "scale": 2.2}}
# Where an accessory goes: joints of the Mii body (pl001), all lined up with the world in the rest pose
BONES = {"head": "hook_head", "hand_r": "hook_R_hand", "hand_l": "hook_L_hand", "body": "hook_body"}


def accessory_file(ident):
    """The .brres of an accessory (a built-in one is converted the first time)."""
    target = FOLDER / f"{ident}.brres"
    if ident in BUILTIN_ACCESSORIES and not target.exists():
        convert(HERE / "models" / "accessories" / f"{BUILTIN_ACCESSORIES[ident]}.fbx", ident)
    return target


def identifier(name):
    base = re.sub(r"[^a-z0-9_]", "_", Path(name).stem.lower()).strip("_")[:20] or "model"
    return base if base[0].isalpha() else "m_" + base


def convert(source, ident):
    """Converts the Blender file (.fbx) to files/disc/party_mod/<ident>.brres."""
    source = Path(source).resolve()
    if source.suffix.lower() != ".fbx":
        raise ValueError("the model must be .fbx (in Blender: File > Export > FBX)")
    if not RIISTUDIO.exists():
        raise ValueError(f"I can't find RiiStudio in {RIISTUDIO}")
    FOLDER.mkdir(parents=True, exist_ok=True)
    target = FOLDER / f"{ident}.brres"
    temporary = target.with_suffix(".tmp.brres")
    # 1 Blender metre = 100 game units. RiiStudio 5.11.5 applies the scale twice:
    # measured with the example tree (4.5 m): --scale 1000 gives 450 units.
    scale = "1000"
    r = subprocess.run([str(RIISTUDIO), "import-brres", str(source), str(temporary), "--scale", scale,
                        "--mipmaps", "--merge-mats", "--auto-transparency", "--fuse-vertices",
                        "--model-name", ident], cwd=source.parent, capture_output=True, text=True,
                       errors="replace", creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    if not temporary.exists():
        raise ValueError("RiiStudio couldn't convert it:\n" + (r.stdout + r.stderr)[-1500:])
    raw = temporary.read_bytes()
    pieces, _ = geometry.pieces(raw)
    if not pieces:
        temporary.unlink()
        raise ValueError("the converted model is empty (does it have a skeleton or no faces?)")
    temporary.replace(target)
    return target


def preview(ident):
    """Triangles of the model (in its own coordinates) and its textures, for the editor."""
    import base64
    import io

    import textures
    from PIL import Image

    raw = (FOLDER / f"{ident}.brres").read_bytes()
    texture_table = textures.table(raw)
    images = {}
    for name, (pos, width, height, fmt, _) in texture_table.items():
        try:
            img = textures.decode(raw[pos:pos + textures.size(width, height, fmt)], width, height, fmt)
        except KeyError:  # a format the editor can't read: grey
            img = Image.new("RGBA", (width, height), (160, 160, 160, 255))
        buf = io.BytesIO()
        img.save(buf, "PNG")
        images[name] = "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()
    groups = {}
    for p in geometry.pieces(raw)[0]:
        m = p["matrix"]
        world = [[m[0] * x + m[1] * y + m[2] * z + m[3], m[4] * x + m[5] * y + m[6] * z + m[7],
                  m[8] * x + m[9] * y + m[10] * z + m[11]] for x, y, z in p["verts"]]
        for part in p["parts"]:
            tex = part["textures"][0] if part["textures"] else ""
            g = groups.setdefault(tex, {"tex": tex, "pos": [], "uv": []})
            for tri in part["faces"]:
                for v, u in tri:
                    g["pos"] += [round(c, 2) for c in world[v]]
                    uv = part["uv"][u] if part["uv"] and u is not None else (0, 0)
                    g["uv"] += [round(uv[0], 4), round(uv[1] if len(uv) > 1 else 0, 4)]
    return {"groups": list(groups.values()), "images": images}


def check(project, build=True):
    """Raises ValueError if the placed models or the accessories go over the limits or lack their files.
    Returns (placed, worn). build=False doesn't convert the built-in accessories (the editor's review)."""
    placed = [c for c in project.get("placed", []) if c.get("model") in project.get("models", {})]
    if len(placed) > MAX_PLACED:
        raise ValueError(f"{MAX_PLACED} placed models at most (there are {len(placed)})")
    used = sorted({c["model"] for c in placed})
    for ident in used:
        if not (FOLDER / f"{ident}.brres").exists():
            raise ValueError(f"the file of model {ident} is missing: import it again")
    known = set(project.get("models", {})) | set(BUILTIN_ACCESSORIES)
    worn = [a for a in project.get("accessories", []) if a.get("model") in known]
    if len(worn) > MAX_ACCESSORIES:
        raise ValueError(f"{MAX_ACCESSORIES} accessories at most")
    if len(placed) + 4 * len(worn) > 48:
        raise ValueError("too many models: each accessory counts as 4 (one per player); remove some placed models")
    for a in worn:
        if (build or a["model"] not in BUILTIN_ACCESSORIES) and not (
                accessory_file(a["model"]) if build else FOLDER / f"{a['model']}.brres").exists():
            raise ValueError(f"the file of model {a['model']} is missing: import it again")
    return placed, worn


def generate(project):
    """For packaging: (files for the "files" patch, "code" part of wpmod.json or None)."""
    placed, worn = check(project)
    used = sorted({c["model"] for c in placed} | {a["model"] for a in worn})
    files = [{"disc": f"{DISC_FOLDER}/{i}.brres", "file": f"disc/party_mod/{i}.brres"} for i in used]
    if not placed and not worn:
        return files, None
    acc_rows = ",\n".join(
        f'    {{"{DISC_FOLDER}/{a["model"]}.brres", "{a["model"]}", "{BONES.get(a.get("bone"), "hook_head")}", '
        + ", ".join(f"{float(v):.1f}f" for v in list(a.get("pos", [0, 0, 0])) + list(a.get("rot", [0, 0, 0])))
        + f', {max(0.05, min(20.0, float(a.get("scale", 1)))):.3f}f}}'
        for a in worn) or '    {0, 0, 0, 0, 0, 0, 0, 0, 0, 0}'
    rows = ",\n".join(
        f'    {{"{DISC_FOLDER}/{c["model"]}.brres", "{c["model"]}", {c["pos"][0]:.1f}f, {c["pos"][1]:.1f}f, '
        f'{c["pos"][2]:.1f}f, {float(c.get("rotation", 0)):.1f}f, {float(c.get("scale", 1)):.3f}f}}'
        for c in placed) or '    {0, 0, 0, 0, 0, 0, 0}'
    CODE.write_text(TEMPLATE.replace("@ROWS@", rows).replace("@ACCESSORIES@", acc_rows), encoding="utf-8")
    code = {"mr001": {"sources": [CODE.name], "hooks": {
        "Island_setupBoard": "PartyMod_setupBoard",
        "Island_calc": "PartyMod_calc",
        "Island_destroy": "PartyMod_destroy"}}}
    return files, code


TEMPLATE = """// Generated by the editor (models.py): don't edit it by hand, it is rebuilt every time the mod is built.
// Puts the models placed in the editor on the board.
#include "types.h"
#include "wp/mod/mod.h"
#include "wp/mod/log.h"
#include "wp/mod/hooks_mr001.h"
#include "wp/mod/vfx.h"
#include "wp/mr001/PlayerManager.hpp"

struct Placed {
    const char* res;
    const char* mdl;
    f32 x, y, z, rotation, scale;
};

static const Placed kPlaced[] = {
@ROWS@
};

// Accessories every Mii wears: a model attached to a joint of the body, with its offset
struct Accessory {
    const char* res;
    const char* mdl;
    const char* joint;
    f32 x, y, z, rx, ry, rz, scale;
};

static const Accessory kAccessories[] = {
@ACCESSORIES@
};

static vfx::Set sModels;
static bool sReady;
static bool sDressed; // the accessories are on the players

// Each accessory worn: it follows its joint every frame (not attached with cs::Model::attach: a Mii
// with an attached model crashes the game when it plays a motion added by a mod)
struct Worn {
    cs::Model* body;
    cs::Model* model;
    const Accessory* acc;
};
static Worn sWorn[4 * 3];
static int sWornNum;

static void followJoints() {
    for (int i = 0; i < sWornNum; i++) {
        Worn& w = sWorn[i];
        const Accessory& a = *w.acc;
        Mtx joint, r, t;
        if (!w.body->getJointMtx(a.joint, joint) && !w.body->getJointMtx("head", joint))
            continue;
        PSMTXRotRad(r, 'z', a.rz * (3.14159265f / 180.0f));
        PSMTXRotRad(t, 'y', a.ry * (3.14159265f / 180.0f));
        PSMTXConcat(t, r, r);
        PSMTXRotRad(t, 'x', a.rx * (3.14159265f / 180.0f));
        PSMTXConcat(t, r, r);
        PSMTXTransApply(r, r, a.x, a.y, a.z);
        PSMTXConcat(joint, r, r);
        w.model->setBaseMtx(r);
        w.model->setScale(a.scale);
        if (w.model->isVisible() != w.body->isVisible())
            w.model->setVisible(w.body->isVisible());
    }
}

// Once the players exist (Island_calc): every accessory on every player
static void dressPlayers() {
    PlayerManager* pm = Singleton<PlayerManager>::getInstance();
    if (pm == 0 || pm->mPlayers.size() == 0)
        return;
    int n = 0;
    for (int i = 0; i < (int)pm->mPlayers.size(); i++) {
        cs::Model* body = static_cast<cs::Model*>(pm->get(i));
        if (body == 0)
            continue;
        for (u32 k = 0; k < sizeof(kAccessories) / sizeof(kAccessories[0]); k++) {
            const Accessory& a = kAccessories[k];
            if (a.res == 0)
                continue;
            if (sWornNum >= (int)(sizeof(sWorn) / sizeof(sWorn[0])))
                break;
            cs::Model* m = sModels.model(a.res, a.mdl, vfx::GROUP_ACTOR);
            if (m == 0)
                continue;
            sWorn[sWornNum].body = body;
            sWorn[sWornNum].model = m;
            sWorn[sWornNum].acc = &a;
            sWornNum++;
            n++;
        }
    }
    sDressed = true;
    WP_LOG("%d accessories on %d players", n, (int)pm->mPlayers.size());
}

WP_EXPORT void PartyMod_setupBoard(Island* island, int newGame, int isMinigameSpace) {
    if (sReady)
        sModels.release();
    int n = 0;
    sDressed = false;
    sWornNum = 0;
    for (u32 i = 0; i < sizeof(kPlaced) / sizeof(kPlaced[0]); i++) {
        const Placed& c = kPlaced[i];
        if (c.res == 0)
            continue;
        cs::Model* m = sModels.model(c.res, c.mdl, vfx::GROUP_MAP);
        if (m == 0)
            continue;
        m->setPos(c.x, c.y, c.z);
        m->setRot(0.0f, c.rotation, 0.0f);
        m->setScale(c.scale);
        n++;
    }
    sReady = true;
    WP_LOG("%d models placed", n);
}

WP_EXPORT void PartyMod_calc(Island* island) {
    if (!sDressed && sReady)
        dressPlayers();
    followJoints();
    sModels.update();
}

WP_EXPORT void PartyMod_destroy(Island* island) {
    sModels.release();
    sReady = false;
    sDressed = false;
    sWornNum = 0;
}

WP_CHECK(Island_setupBoard, PartyMod_setupBoard);
WP_CHECK(Island_calc, PartyMod_calc);
WP_CHECK(Island_destroy, PartyMod_destroy);
"""
