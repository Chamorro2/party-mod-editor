"""Extra board events: vines (like tarzan1), cliffs (like cliff1) and rope bridges (like bridge1).

They live in project.json:
    "vines":   [{"space": "msh8"}]     roll a die and the vine carries you that many spaces forward
    "cliffs":  [{"space": "msh1"}]     roll to cross; if you fail you fall into the volcano cave
    "bridges": [{"space": "tmsh4"}]    the player walks across a rope bridge to the next space
A vine hangs by itself above the path, in front of its space (or where you say with "pos": [x, y, z]).

build_mod.py calls generate() and puts the C++ code into the mod.
"""
import math

import custom_events
from pathlib import Path

HERE = Path(__file__).resolve().parent
CODE = HERE / "generated_events.cpp"

# The original vine: hook of the tree (hook_tarzan in m001_04) and its space (tmsh2)
HOOK = (-2685.0, 700.0, 2895.0)
DISTANCE = 630.0    # from the space to the vine, along the path (like the original)
HEIGHT = 498.0      # of the vine above the path (like the original)
FLAG = 0x80000000   # a space flag the game doesn't use: all extra vines share it
FREE_STEPS = 6      # the die can take you up to 6 spaces


def _next(spaces, c):
    return spaces[c["links"][0]["target"]] if c["links"] else None


def vine_position(spaces, name):
    """Point on the path DISTANCE away from the space, raised by HEIGHT."""
    c = spaces[name]
    p, left = c["pos"], DISTANCE
    while True:
        s = _next(spaces, c)
        if s is None:
            break
        d = math.dist(p, s["pos"])
        if d >= left:
            t = left / d
            p = [a + (b - a) * t for a, b in zip(p, s["pos"])]
            break
        left -= d
        p, c = s["pos"], s
    return [p[0], p[1] + HEIGHT, p[2]]


MAX_VINES = 6  # each vine loads its own tree: don't overdo it with the memory
CLIFF_FLAG = 0x00000001  # another flag the game doesn't use: the one for extra cliffs
MAX_CLIFFS = 10
CLIFF_STEPS = 3  # the cliff crosses the space and the next ones


# The original rope bridge (bridge1 -> bridge2): hooks hook_bridge1/2 of m001_04 and their spaces.
# The game keeps the number of planks in a variable shared by every bridge, so extra bridges
# are exactly as long as the original (same number of planks).
BRIDGE_HOOKS = ((-4618.0, 550.0, -282.0), (-4392.0, 550.0, -1563.0))
BRIDGE_SPACES = ((-4639.0, 551.0, -164.0), (-4367.0, 555.0, -1682.0))  # tmsh4, tmsh5
SPAN = math.dist(BRIDGE_HOOKS[0][::2], BRIDGE_HOOKS[1][::2])           # length of the bridge
BEFORE = math.dist(BRIDGE_SPACES[0][::2], BRIDGE_HOOKS[0][::2])        # space -> start
AFTER = math.dist(BRIDGE_HOOKS[1][::2], BRIDGE_SPACES[1][::2])         # end -> next space
MAX_BRIDGES = 3


def bridge(spaces, name):
    """(start, end, where the next space should be, name of the next space) of the bridge."""
    a = spaces[name]
    b = _next(spaces, a)
    if b is None:
        raise ValueError(f"bridge: {name} has no next space")
    dx, dz = b["pos"][0] - a["pos"][0], b["pos"][2] - a["pos"][2]
    length = math.hypot(dx, dz) or 1.0
    dx, dz = dx / length, dz / length
    y = a["pos"][1]
    start = [a["pos"][0] + dx * BEFORE, y, a["pos"][2] + dz * BEFORE]
    end = [start[0] + dx * SPAN, y, start[2] + dz * SPAN]
    other = [end[0] + dx * AFTER, y, end[2] + dz * AFTER]
    return start, end, other, b["name"]


def check(spaces, vines, cliffs=(), bridges=(), custom=()):
    if len(bridges) > MAX_BRIDGES:
        raise ValueError(f"{MAX_BRIDGES} extra bridges at most")
    if len(vines) > MAX_VINES:
        raise ValueError(f"{MAX_VINES} extra vines at most")
    if len(cliffs) > MAX_CLIFFS:
        raise ValueError(f"{MAX_CLIFFS} extra cliffs at most")
    seen = set()
    for what, items in (("vine", vines), ("cliff", cliffs), ("bridge", bridges), ("custom event", custom)):
        for l in items:
            if l["space"] in seen:
                raise ValueError(f"{what}: {l['space']} already has another challenge")
            seen.add(l["space"])
            c = spaces.get(l["space"])
            if c is None or c["zone"] != "island":
                raise ValueError(f"{what}: there is no space {l['space']} on the island")
            if c["events"]:
                raise ValueError(f"{what}: {l['space']} already has a game event")
            if what == "bridge":
                if len(c["links"]) != 1:
                    raise ValueError(f"bridge: {l['space']} must have a single next space")
                b = _next(spaces, c)
                if b is None or b["events"]:
                    raise ValueError(f"bridge: the space after {l['space']} can't have events")
    # cliffs and bridges share a flag: two of them can't both be the next space of the same space
    challenges = {l["space"] for l in list(cliffs) + list(bridges)}
    for c in spaces.values():
        together = [k["target"] for k in c["links"] if k["target"] in challenges]
        if len(together) > 1:
            raise ValueError(f"{' and '.join(together)} come out of the same space ({c['name']}): "
                             "only one of them can have a cliff or a bridge")


def free_path(spaces, name, steps):
    """How many normal spaces in a row there are ahead (up to steps) and where it stops."""
    s, n = spaces[name], 0
    while n < steps:
        s = _next(spaces, s)
        if s is None or s["type"] in (9, 10) or len(s["links"]) != 1:
            return n, s["name"] if s else None
        n += 1
    return n, None


def warnings(spaces, project):
    """Things of the vines, cliffs and bridges that work but may not be what you want."""
    out = []
    for l in project.get("vines", []):
        n, stop = free_path(spaces, l["space"], FREE_STEPS)
        if n < FREE_STEPS:
            out.append(f"warning: the vine on {l['space']} has only {n} normal spaces ahead "
                       f"(with a higher roll you would land on {stop or 'the end'})")
    for l in project.get("cliffs", []):
        n, stop = free_path(spaces, l["space"], CLIFF_STEPS)
        if n < CLIFF_STEPS:
            out.append(f"warning: the cliff on {l['space']} has only {n} normal spaces ahead")
    for l in project.get("bridges", []):
        start, end, other, nxt = bridge(spaces, l["space"])
        away = math.dist(other, spaces[nxt]["pos"])
        if away > 80:
            out.append(f"warning: {nxt} is {away:.0f} away from the end of the bridge on {l['space']}: "
                       "in the editor, remove the bridge and add it again to place it")
    return out


def generate(spaces, project=None, log=print):
    """spaces: those of the final board (spaces.read). Returns the "code" part or None."""
    project = project or {}
    vines, cliffs, bridges = project.get("vines", []), project.get("cliffs", []), project.get("bridges", [])
    custom = project.get("event_spaces", [])
    if not vines and not cliffs and not bridges and not custom:
        return None
    check(spaces, vines, cliffs, bridges, custom)
    custom_code, files = custom_events.generate(project, log)
    for w in warnings(spaces, project):
        log(w)
    vine_rows = []
    for l in vines:
        name = l["space"]
        pos = l.get("pos") or vine_position(spaces, name)
        log(f"extra vine on {name}: hangs at ({pos[0]:.0f}, {pos[1]:.0f}, {pos[2]:.0f})")
        vine_rows.append(f'    {{"{name}", {pos[0]:.1f}f, {pos[1]:.1f}f, {pos[2]:.1f}f}}')
    vine_rows.append("    {0, 0.0f, 0.0f, 0.0f}")
    cliff_rows = []
    for l in cliffs:
        log(f"extra cliff on {l['space']}")
        cliff_rows.append(f'    "{l["space"]}"')
    cliff_rows.append("    0")
    bridge_rows = []
    for l in bridges:
        start, end, other, nxt = bridge(spaces, l["space"])
        log(f"extra bridge on {l['space']} towards {nxt}")
        bridge_rows.append(f'    {{"{l["space"]}", {{{start[0]:.1f}f, {start[1]:.1f}f, {start[2]:.1f}f}}, '
                           f'{{{end[0]:.1f}f, {end[1]:.1f}f, {end[2]:.1f}f}}}}')
    bridge_rows.append("    {0, {0.0f, 0.0f, 0.0f}, {0.0f, 0.0f, 0.0f}}")
    CODE.write_text(TEMPLATE.replace("@VINES@", ",\n".join(vine_rows)).replace("@BRIDGES@", ",\n".join(bridge_rows))
                    .replace("@CLIFFS@", ",\n".join(cliff_rows))
                    .replace("@CUSTOM@", custom_code)
                    .replace("@CREATE_CUSTOM@", "    createCustomEvents(island);\n" if custom_code else "")
                    .replace("@CLIFF_FLAG@", f"0x{CLIFF_FLAG:08X}u")
                    .replace("@FLAG@", f"0x{FLAG:08X}u").replace("@HOOK@", ", ".join(f"{v:.1f}f" for v in HOOK)),
                    encoding="utf-8")
    return {"files": files, "mr001": {"sources": [CODE.name], "hooks": {
        "Island_challengeActions": "PartyMod_challenges",
        "Tarzan_action": "PartyMod_vineChallenge",
        "Player_step": "PartyMod_step", **({"Player_created": "PartyMod_playerCreated"} if custom_code else {})}}}


TEMPLATE = """// Generated by events.py: don't edit it by hand, it is rebuilt every time the mod is built.
// Extra vines: the same challenge as the tarzan1 vine, on other spaces.
// They all share a space flag the game doesn't use; when a player passes a space with that flag,
// the game notifies every extra vine and PartyMod_vineChallenge only lets its own one go on.
#include "types.h"
#include "wp/mod/mod.h"
#include "wp/mod/log.h"
#include "wp/mod/hooks_mr001.h"
#include "wp/MathUtil.hpp"
#include "wp/mr001/Island.hpp"
#include "wp/mr001/SpaceManager.hpp"
#include "wp/mr001/ActionManager.hpp"
#include "wp/mr001/PlayerManager.hpp"
#include "wp/NdProcess.hpp"
#include "wp/mod/vfx.h"
#include "wp/mod/ui.h"
#include "wp/mod/sound.h"
#include "wp/frand.h"
#include "wp/mr001/IslandCamera.hpp"
#include "wp/NdFade.hpp"

struct ExtraVine {
    const char* space;
    f32 x, y, z;
};

// The last row only closes the list
static const ExtraVine kVines[] = {
@VINES@
};
static const u32 kNum = sizeof(kVines) / sizeof(kVines[0]) - 1;
static const u32 kFlag = @FLAG@;

// Where the original vine hangs (its tree is drawn around this point)
static const f32 kHook[3] = {@HOOK@};

// The vines created in this game and their spaces
static Tarzan* sVines[kNum + 1];
static Space* sSpaces[kNum + 1];
static u32 sCreated;

static void createVines(SpaceManager* sm) {
    sCreated = 0;
    for (u32 i = 0; i < kNum; i++) {
        const ExtraVine& l = kVines[i];
        Space* s = sm ? sm->findByName(l.space) : 0;
        if (s == 0) {
            WP_LOG("extra vine: space %s not found", l.space);
            continue;
        }
        if (!s->hasFlag(kFlag))
            s->mFlags.push_back((SpaceFlag)kFlag);
        Vec pos = {l.x, l.y, l.z};
        Tarzan* t = new Tarzan(&pos, kFlag); // registers itself in the ActionManager
        // Its tree appears where the original one is: move it as much as the vine
        if (t->mModel.get())
            t->mModel->setPos(l.x - kHook[0], l.y - kHook[1], l.z - kHook[2]);
        // The rope faces its space (the game turns it towards the last space with the flag)
        if (t->mVines.size()) {
            nw4r::math::VEC3 c = s->getPos();
            t->vine()->setRot(0.0f, atan2Deg(-(l.x - c.x), -(l.z - c.z)), 0.0f);
        }
        sVines[sCreated] = t;
        sSpaces[sCreated] = s;
        sCreated++;
        WP_LOG("extra vine on %s (%d, %d, %d)", l.space, (int)l.x, (int)l.y, (int)l.z);
    }
}

// true = this vine doesn't belong to this space: the game skips its challenge
WP_EXPORT bool PartyMod_vineChallenge(Tarzan* vine, Player* player, Space* space) {
    for (u32 i = 0; i < sCreated; i++)
        if (sVines[i] == vine)
            return sSpaces[i] != space;
    return false; // the original vine
}

// --- Extra cliffs (the cliff1 challenge): fail the roll and you fall into the volcano cave ---
// They share the flag @CLIFF_FLAG@ and the game can't filter their challenge, so each cliff only
// has the flag "switched on" while a player is about to step on its space (PartyMod_step).
static const char* const kCliffs[] = {
@CLIFFS@
};
static const u32 kNumCliffs = sizeof(kCliffs) / sizeof(kCliffs[0]) - 1;
static const u32 kCliffFlag = @CLIFF_FLAG@;
// Switchable challenges (cliffs and bridges): their action and their space
static Action* sSwitch[kNumCliffs + 4];
static Space* sSwitchSpace[kNumCliffs + 4];
static u32 sSwitchCreated;

static void createCliffs(SpaceManager* sm) {
    sSwitchCreated = 0;
    for (u32 i = 0; i < kNumCliffs; i++) {
        Space* s = sm ? sm->findByName(kCliffs[i]) : 0;
        if (s == 0) {
            WP_LOG("extra cliff: space %s not found", kCliffs[i]);
            continue;
        }
        if (!s->hasFlag(kCliffFlag))
            s->mFlags.push_back((SpaceFlag)kCliffFlag);
        CliffEdge* c = new CliffEdge(0, 0); // switched off until someone is about to step on its space
        sSwitch[sSwitchCreated] = c;
        sSwitchSpace[sSwitchCreated] = s;
        sSwitchCreated++;
        WP_LOG("extra cliff on %s", kCliffs[i]);
    }
}

// --- Extra rope bridges (the bridge1 one): the player walks over the planks to the next space ---
// They are as long as the original: the game counts the planks with a single variable for every bridge.
struct ExtraBridge {
    const char* space;
    f32 start[3];
    f32 end[3];
};
static const ExtraBridge kBridges[] = {
@BRIDGES@
};
static const u32 kNumBridges = sizeof(kBridges) / sizeof(kBridges[0]) - 1;

static void createBridges(SpaceManager* sm) {
    for (u32 i = 0; i < kNumBridges && sSwitchCreated < kNumCliffs + 4; i++) {
        const ExtraBridge& p = kBridges[i];
        Space* s = sm ? sm->findByName(p.space) : 0;
        if (s == 0) {
            WP_LOG("extra bridge: space %s not found", p.space);
            continue;
        }
        if (!s->hasFlag(kCliffFlag))
            s->mFlags.push_back((SpaceFlag)kCliffFlag);
        Vec start = {p.start[0], p.start[1], p.start[2]};
        Vec end = {p.end[0], p.end[1], p.end[2]};
        SuspensionBridge* b = new SuspensionBridge(&start, &end, 0, 0); // switched off like the cliffs
        sSwitch[sSwitchCreated] = b;
        sSwitchSpace[sSwitchCreated] = s;
        sSwitchCreated++;
        WP_LOG("extra bridge on %s (%d planks)", p.space, (int)b->mBoards.size());
    }
}

// A player starts walking to the next space: switch on only that space's challenge
WP_EXPORT void PartyMod_step(Player* player) {
    if (sSwitchCreated == 0)
        return;
    Space* current = *(Space**)((u8*)player + 0x2e8); // PlayerStatus::mSpace
    Space* next = *(Space**)((u8*)player + 0x2ec);    // PlayerStatus::mNextSpace
    for (u32 i = 0; i < sSwitchCreated; i++) {
        Space* s = sSwitchSpace[i];
        bool isNear = s == next;
        if (current && !isNear) {
            int n = current->getNextNum();
            for (int k = 0; k < n; k++)
                if (current->getNext(k) == s)
                    isNear = true;
        }
        sSwitch[i]->mSpaceFlagA = isNear ? kCliffFlag : 0;
    }
}

@CUSTOM@
// Called right after the game creates its challenges (the original ones included)
WP_EXPORT void PartyMod_challenges(Island* island) {
    createVines(island->mSpaceManager);
    createCliffs(island->mSpaceManager);
    createBridges(island->mSpaceManager);
@CREATE_CUSTOM@}

WP_CHECK(Island_challengeActions, PartyMod_challenges);
WP_CHECK(Tarzan_action, PartyMod_vineChallenge);
WP_CHECK(Player_step, PartyMod_step);
"""
