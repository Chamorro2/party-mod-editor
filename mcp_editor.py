"""Party Mod Editor MCP server: lets an AI assistant look at the board and change it.

It uses the same files and checks as the editor (project.json, no circular paths, allowed types,
vines...). If the editor is open, it updates by itself when something changes.

It runs over stdio (the AI starts it; there is no need to open it by hand):
    python mcp_editor.py
"""
import json
import os
import sys
import traceback
from pathlib import Path

# The protocol goes over stdout: everything else (warnings, prints from the modules) goes to stderr
PROTOCOL_OUT = sys.stdout
sys.stdout = sys.stderr
sys.stdin.reconfigure(encoding="utf-8")
PROTOCOL_OUT.reconfigure(encoding="utf-8")

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.dont_write_bytecode = True

import editor  # noqa: E402  (loads the original board from cache/)
import events  # noqa: E402
import new_spaces  # noqa: E402
import spaces  # noqa: E402

if os.environ.get("PARTY_MOD_PROJECT"):  # for tests: work on another copy of the project
    spaces.PROJECT = Path(os.environ["PARTY_MOD_PROJECT"])

PROTOCOL_VERSION = "2025-06-18"
TYPE_NAMES = spaces.TYPE_NAMES


# ---------------------------------------------------------------------------
# The board as it looks with the project applied

def load():
    p = spaces.load_project()
    for k, v in (("spaces", {}), ("links", {}), ("added", []), ("models", {}), ("placed", []),
                 ("vines", []), ("cliffs", []), ("bridges", [])):
        p.setdefault(k, v)
    return p


def board(p):
    """name -> space with type, value, position and paths already changed by the project."""
    base = spaces.read(new_spaces.add(editor.RAW, p))
    added = {nv["name"] for nv in p["added"]}
    copyable = new_spaces.copyable(new_spaces.add(editor.RAW, p))
    vines = {l["space"] for l in p["vines"]}
    cliffs = {l["space"] for l in p["cliffs"]}
    bridges = {l["space"] for l in p["bridges"]}
    t = {}
    for n, c in base.items():
        change = p["spaces"].get(n, {})
        t[n] = {
            "name": n, "zone": c["zone"],
            "type": change.get("type", c["type"]), "original_type": c["type"],
            "value": change.get("value", c["value"]),
            "pos": [round(v, 1) for v in change.get("pos", c["pos"])],
            "next": [p["links"].get(k["name"], k["target"]) for k in c["links"]],
            "exits": [k["name"] for k in c["links"]],
            "options": c["options"], "events": c["events"],
            "new": n in added, "copyable": n in copyable and bool(c["options"]),
            "vine": n in vines, "cliff": n in cliffs, "bridge": n in bridges,
        }
    return t


def save(p):
    editor.save_project(p)  # checks (circular paths, vines...) and writes project.json


def line(c):
    kind = TYPE_NAMES.get(c["type"], c["type"])
    extra = []
    if c["value"] is not None and c["type"] in (1, 2):
        extra.append(f"value {c['value']}")
    if c["type"] != c["original_type"]:
        extra.append(f"was {TYPE_NAMES.get(c['original_type'], c['original_type'])}")
    if c["events"]:
        extra.append("event " + ",".join(c["events"]))
    if c["new"]:
        extra.append("new")
    if c["vine"]:
        extra.append("VINE")
    if c["cliff"]:
        extra.append("CLIFF")
    if c["bridge"]:
        extra.append("BRIDGE")
    x, y, z = c["pos"]
    return (f"{c['name']}: {kind} ({c['type']}) at ({x:.0f}, {y:.0f}, {z:.0f}) -> "
            f"{', '.join(c['next']) or 'end'}" + (f"  [{'; '.join(extra)}]" if extra else ""))


def get_space(t, name):
    if name not in t:
        raise ValueError(f"space {name} doesn't exist. Use view_board to see the names")
    return t[name]


def route(t, start, count):
    """The spaces from one of them, following the first path."""
    out, n = [], start
    while n and len(out) < count and n not in out:
        out.append(n)
        following = t[n]["next"]
        n = following[0] if following else None
    return out


def _free_ahead(t, name, steps):
    """How many normal spaces in a row there are after a space (up to steps), and where it stops."""
    simple = {k: {"name": k, "type": v["type"], "links": [{"target": d} for d in v["next"]]} for k, v in t.items()}
    return events.free_path(simple, name, steps)


# ---------------------------------------------------------------------------
# Tools

def t_view_board(zone="island", start=None, count=200):
    p = load()
    t = board(p)
    if start:
        get_space(t, start)
        names = route(t, start, int(count))
    else:
        first = next((n for n in ("tmsh0",) if n in t), None)
        names = route(t, first, 10_000) if first and zone == "island" else []
        rest = sorted((n for n, c in t.items() if (zone == "all" or c["zone"] == zone) and n not in names),
                      key=lambda n: (len(n), n))
        names = (names + rest)[: int(count)]
    kinds = ", ".join(f"{k}={v}" for k, v in TYPE_NAMES.items())
    header = (f"Types: {kinds}. New spaces: {len(p['added'])} of {new_spaces.MAX_NEW}. "
              f"Extra vines: {len(p['vines'])} of {events.MAX_VINES}. "
              f"Extra cliffs: {len(p['cliffs'])} of {events.MAX_CLIFFS}. "
              f"Extra bridges: {len(p['bridges'])} of {events.MAX_BRIDGES}.\n"
              "Format: name: type at (x, height, z) -> next spaces  [notes]. tmsh* are grey path points.")
    return header + "\n" + "\n".join(line(t[n]) for n in names)


def t_view_space(space):
    t = board(load())
    c = get_space(t, space)
    previous = [n for n, o in t.items() if space in o["next"]]
    allowed = ", ".join(f"{o} ({TYPE_NAMES[o]})" for o in c["options"]) or "none (it can't be changed)"
    text = [line(c), f"zone: {c['zone']}", f"comes from: {', '.join(previous) or 'none'}",
            f"allowed types: {allowed}",
            f"a space can be added after it: {'yes' if c['copyable'] else 'no'}"]
    if c["zone"] == "island" and not c["events"]:
        text.append("ahead: " + " -> ".join(route(t, space, 8)[1:]))
    return "\n".join(text)


def _type(value):
    if isinstance(value, int) or (isinstance(value, str) and value.strip().lstrip("-").isdigit()):
        return int(value)
    for k, v in TYPE_NAMES.items():
        if v.lower() == str(value).strip().lower():
            return k
    raise ValueError(f"unknown type: {value}. Types: " + ", ".join(f"{k}={v}" for k, v in TYPE_NAMES.items()))


def t_set_type(space, type, value=None):
    p = load()
    t = board(p)
    c = get_space(t, space)
    new = _type(type)
    if new not in c["options"]:
        raise ValueError(f"{space} can't be {TYPE_NAMES.get(new, new)}. Allowed: "
                         + (", ".join(TYPE_NAMES[o] for o in c["options"]) or "none"))
    d = p["spaces"].setdefault(space, {})
    d["type"] = new
    if value is not None:
        if new not in (1, 2) or c["value"] is None:
            raise ValueError("value only works for Forward or Back spaces that already had one")
        d["value"] = max(1, min(20, int(value)))
    save(p)
    return "Done. " + line(board(p)[space])


def t_move_space(space, x, z, height=None):
    p = load()
    c = get_space(board(p), space)
    y = c["pos"][1] if height is None else float(height)
    p["spaces"].setdefault(space, {})["pos"] = [round(float(x), 1), round(y, 1), round(float(z), 1)]
    save(p)
    return ("Done. " + line(board(p)[space]) +
            "\nNote: the height doesn't snap to the ground; in the editor, \"Spread this stretch\" puts it on the ground.")


def t_set_path(space, target, exit=0):
    p = load()
    t = board(p)
    c = get_space(t, space)
    get_space(t, target)
    if not c["exits"]:
        raise ValueError(f"{space} has no exit paths")
    exit = int(exit)
    if not 0 <= exit < len(c["exits"]):
        raise ValueError(f"{space} has {len(c['exits'])} exit(s): use exit 0..{len(c['exits']) - 1}")
    if t[target]["zone"] != c["zone"]:
        raise ValueError("a path can't go from the island to the cave or the other way round")
    p["links"][c["exits"][exit]] = target
    save(p)  # rejects circular paths
    return "Done. " + line(board(p)[space])


def t_add_space(after, type=None):
    p = load()
    name = new_spaces.create(editor.RAW, p, after)
    if type is not None:
        p["spaces"].setdefault(name, {})["type"] = _type(type)
    save(p)
    t = board(p)
    return (f"Created {name} between {after} and {t[name]['next'][0]}.\n" + line(t[name]) +
            "\nIt sits to one side of the path: move it with move_space, or in the editor with \"Spread this stretch\".")


def t_delete_space(space):
    p = load()
    new_spaces.delete(editor.RAW, p, space)
    for k in ("vines", "cliffs", "bridges"):
        p[k] = [l for l in p[k] if l["space"] != space]
    save(p)
    return f"Deleted {space}; the spaces that went to it now go to the next one."


def t_restore_space(space):
    p = load()
    t = board(p)
    get_space(t, space)
    p["spaces"].pop(space, None)
    for k in t[space]["exits"]:
        p["links"].pop(k, None)
    save(p)
    return "Restored as in the original. " + line(board(p)[space])


def t_add_vine(space):
    p = load()
    t = board(p)
    c = get_space(t, space)
    if c["vine"]:
        return f"{space} already has a vine."
    p["vines"].append({"space": space})
    save(p)  # checks the maximum, the zone and the events
    n, stop = _free_ahead(t, space, events.FREE_STEPS)
    warning = "" if n >= events.FREE_STEPS else (
        f"\nWarning: there are only {n} normal spaces in a row ahead; with a high roll the player "
        f"would end up at {stop or 'the end'}. Better a space with {events.FREE_STEPS} normal ones ahead.")
    return f"Vine added on {space} ({len(p['vines'])} of {events.MAX_VINES})." + warning


def t_add_cliff(space):
    p = load()
    t = board(p)
    c = get_space(t, space)
    if c["cliff"]:
        return f"{space} already has a cliff."
    p["cliffs"].append({"space": space})
    save(p)  # checks the maximum, the zone, the events and that it has no vine already
    n, _ = _free_ahead(t, space, events.CLIFF_STEPS)
    warning = "" if n >= events.CLIFF_STEPS else (
        f" Warning: there are only {n} normal spaces in a row ahead (better {events.CLIFF_STEPS}).")
    return (f"Cliff added on {space} ({len(p['cliffs'])} of {events.MAX_CLIFFS}). "
            "When passing, the player rolls the die to cross; if they fail, they fall into the volcano cave." + warning)


def t_add_bridge(space):
    p = load()
    t = board(p)
    c = get_space(t, space)
    if c["bridge"]:
        return f"{space} already has a bridge."
    simple = {k: {"name": k, "pos": v["pos"], "links": [{"target": d} for d in v["next"]]} for k, v in t.items()}
    start, end, other, nxt = events.bridge(simple, space)
    p["bridges"].append({"space": space})
    p["spaces"].setdefault(nxt, {})["pos"] = [round(v, 1) for v in other]
    save(p)  # checks the maximum, the zone, the events and the next space
    return (f"Bridge added on {space} ({len(p['bridges'])} of {events.MAX_BRIDGES}). It is as long as "
            f"the original ({events.SPAN:.0f}); {nxt} was moved to the other side, to "
            f"({other[0]:.0f}, {other[1]:.0f}, {other[2]:.0f}). When passing, the player walks across the bridge to {nxt}.")


def _remove(kind, label, space, note=""):
    p = load()
    before = len(p[kind])
    p[kind] = [l for l in p[kind] if l["space"] != space]
    if len(p[kind]) == before:
        return f"{space} had no {label}."
    save(p)
    return f"{label.capitalize()} removed from {space}{note}."


def t_remove_vine(space):
    return _remove("vines", "vine", space)


def t_remove_cliff(space):
    return _remove("cliffs", "cliff", space)


def t_remove_bridge(space):
    return _remove("bridges", "bridge", space, " (the next space stays where it is)")


def t_build_mod():
    r = editor.build()
    output = r["output"].strip().splitlines()
    if r["ok"]:
        return "Mod built and installed in PartyLauncher.\n" + "\n".join(output[-6:])
    raise ValueError("The mod couldn't be built or installed (is PartyLauncher open? It has to be closed).\n"
                     + "\n".join(output[-15:]))


T_SPACE = {"type": "string", "description": "Name of the space, e.g. msh12 or tmsh2"}
TOOLS = [
    ("view_board", t_view_board,
     "Lists the spaces of the Wii Party board (island) with their type, position, next spaces, events, "
     "vines and how many new spaces/vines are left. Always start here.",
     {"zone": {"type": "string", "enum": ["island", "cave", "all"], "description": "island by default"},
      "start": {"type": "string", "description": "Optional: list following the path from this space"},
      "count": {"type": "integer", "description": "Maximum number of spaces to list (200 by default)"}}, []),
    ("view_space", t_view_space,
     "Details of a space: allowed types, where paths come from, what is ahead and whether a space can be added after it.",
     {"space": T_SPACE}, ["space"]),
    ("set_type", t_set_type,
     "Changes the type of a space (number or name: Normal, Forward, Back, Duel, Special, Dinosaur, "
     "Tornado, Skull, UFO). Only the allowed types of that space.",
     {"space": T_SPACE, "type": {"type": ["string", "integer"]},
      "value": {"type": "integer", "description": "Optional: how many spaces it moves forward or back (1-20)"}},
     ["space", "type"]),
    ("move_space", t_move_space,
     "Moves a space to another position (x, z; height optional). Spaces are usually about 280 units apart.",
     {"space": T_SPACE, "x": {"type": "number"}, "z": {"type": "number"},
      "height": {"type": "number", "description": "Optional; if not given, it keeps the current height"}},
     ["space", "x", "z"]),
    ("set_path", t_set_path,
     "Changes which space an exit of a space leads to. Rejects circular paths (they would leave the game on a black screen).",
     {"space": T_SPACE, "target": T_SPACE,
      "exit": {"type": "integer", "description": "Which exit, if it has several (0 by default)"}},
     ["space", "target"]),
    ("add_space", t_add_space,
     "Creates a new space between this space and the next one (by copying it). The source space must be normal "
     "and have a single path. Returns the name of the new one.",
     {"after": T_SPACE, "type": {"type": ["string", "integer"], "description": "Optional: type of the new space"}},
     ["after"]),
    ("delete_space", t_delete_space, "Deletes a space created with add_space (not the original ones).",
     {"space": T_SPACE}, ["space"]),
    ("restore_space", t_restore_space,
     "Puts a space back as in the original game (type, position and paths).", {"space": T_SPACE}, ["space"]),
    ("add_vine", t_add_vine,
     "Puts the vine challenge (like tarzan1) on an island space: when passing, the player rolls a die and the "
     "vine carries them that many spaces forward. Best with 6 normal spaces ahead.",
     {"space": T_SPACE}, ["space"]),
    ("remove_vine", t_remove_vine, "Removes the extra vine from a space.", {"space": T_SPACE}, ["space"]),
    ("add_cliff", t_add_cliff,
     "Puts the cliff challenge (like cliff1) on an island space: when passing, the player rolls the die to "
     "cross the edge; if they fail, they fall into the volcano cave. A space can't have a vine and a cliff at once.",
     {"space": T_SPACE}, ["space"]),
    ("remove_cliff", t_remove_cliff, "Removes the extra cliff from a space.", {"space": T_SPACE}, ["space"]),
    ("add_bridge", t_add_bridge,
     "Puts a rope bridge (like bridge1) going from this space to the next one: when passing, the player walks "
     "across it. It is always as long as the original, so the next space moves to the other side. "
     "Works best on a grey point (tmsh). The space must have a single next space, without events.",
     {"space": T_SPACE}, ["space"]),
    ("remove_bridge", t_remove_bridge, "Removes the extra bridge from a space.", {"space": T_SPACE}, ["space"]),
    ("build_mod", t_build_mod,
     "Builds the mod with all the changes and installs it in PartyLauncher (PartyLauncher must be closed). "
     "It takes up to a couple of minutes.", {}, []),
]
BY_NAME = {t[0]: t for t in TOOLS}


def tool_list():
    return [{"name": n, "description": d,
             "inputSchema": {"type": "object", "properties": props, "required": req}}
            for n, _, d, props, req in TOOLS]


def call(name, args):
    if name not in BY_NAME:
        raise ValueError(f"unknown tool: {name}")
    return BY_NAME[name][1](**(args or {}))


# ---------------------------------------------------------------------------
# MCP protocol (JSON-RPC, one line per message)

def send(message):
    PROTOCOL_OUT.write(json.dumps(message, ensure_ascii=False) + "\n")
    PROTOCOL_OUT.flush()


def handle(m):
    method, ident = m.get("method"), m.get("id")
    if ident is None:  # notifications (initialized, cancelled...)
        return None
    if method == "initialize":
        requested = (m.get("params") or {}).get("protocolVersion") or PROTOCOL_VERSION
        return {"protocolVersion": requested, "capabilities": {"tools": {}},
                "serverInfo": {"name": "party-mod-editor", "version": "1.0.0"},
                "instructions": "Party Mod Editor: editor for the Wii Party island board. Start with "
                                "view_board. Changes are saved in project.json and an open editor updates "
                                "by itself; build_mod takes them to the game."}
    if method == "ping":
        return {}
    if method == "tools/list":
        return {"tools": tool_list()}
    if method == "tools/call":
        params = m.get("params") or {}
        try:
            editor.refresh()
            text, error = call(params.get("name"), params.get("arguments")), False
        except (ValueError, TypeError) as e:
            text, error = f"Error: {e}", True
        except Exception as e:
            traceback.print_exc()
            text, error = f"Internal error: {type(e).__name__}: {e}", True
        return {"content": [{"type": "text", "text": text}], "isError": error}
    raise LookupError(method)


def main():
    for raw in sys.stdin:
        raw = raw.strip()
        if not raw:
            continue
        try:
            m = json.loads(raw)
        except json.JSONDecodeError:
            send({"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "invalid JSON"}})
            continue
        try:
            r = handle(m)
            if r is not None:
                send({"jsonrpc": "2.0", "id": m["id"], "result": r})
        except LookupError as e:
            send({"jsonrpc": "2.0", "id": m.get("id"), "error": {"code": -32601, "message": f"unknown method: {e}"}})
        except Exception as e:
            traceback.print_exc()
            send({"jsonrpc": "2.0", "id": m.get("id"), "error": {"code": -32603, "message": str(e)}})


if __name__ == "__main__":
    main()
