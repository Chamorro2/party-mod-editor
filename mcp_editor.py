"""Party Mod Editor MCP server: lets an AI assistant look at the board and change it, like the editor does:
spaces and challenges, custom events, models, accessories, textures, the opening cutscene, animations,
sharing and building/testing the mod.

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
import custom_events  # noqa: E402
import models  # noqa: E402
import music as music_mod  # noqa: E402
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
    names = {e.get("id"): e.get("name") or e.get("id") for e in p.get("custom_events", [])}
    custom = {x["space"]: names.get(x.get("event"), x.get("event")) for x in p.get("event_spaces", [])}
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
            "vine": n in vines, "cliff": n in cliffs, "bridge": n in bridges, "custom": custom.get(n),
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
    if c["custom"]:
        extra.append(f"CUSTOM EVENT {c['custom']}")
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
              f"Extra bridges: {len(p['bridges'])} of {events.MAX_BRIDGES}. "
              f"Spaces with custom events: {len(p.get('event_spaces', []))} of {custom_events.MAX_PLACED}.\n"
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
    for k in ("vines", "cliffs", "bridges", "event_spaces"):
        p[k] = [l for l in p.get(k, []) if l["space"] != space]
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


def t_build_mod(test_in_game=False, close_launcher=False):
    r = editor.build({"play": bool(test_in_game), "close": bool(close_launcher)})
    if r.get("running"):
        raise ValueError("PartyLauncher is open: close it, or call again with close_launcher true.")
    output = r["output"].strip().splitlines()
    if r["ok"]:
        return ("Mod built and installed; PartyLauncher opens with it. "
                + ("Start the game there, then use read_game_log to see its messages.\n" if test_in_game else "\n")
                + "\n".join(output[-10:]))
    raise ValueError("The mod couldn't be built or installed.\n" + "\n".join(output[-15:]))


# ---------------------------------------------------------------------------
# Custom events (the Events tab)

STEP_HELP = {
    "telop": 'sign on screen: {"telop": "challenge"|"happening"}',
    "roll": 'the player rolls an event die: {"die": "normal"(1-6)|"silver"(1-3)|"bronze"(1-2)}',
    "motion": 'the Mii plays an animation: {"motion": one of motions, or "custom:<id>" of a Mii animation}',
    "hop": "the player jumps onto the event's model (needs a model)",
    "fly": 'flies forward or back: {"spaces": "roll" (as many as the die rolled before) or 1-12, '
           '"back": false, "height": 50-2000}',
    "goto": 'goes to a space: {"space": "msh12", "height": 50-2000, "how": "fly"|"travel"} '
            '(travel = walks along the path)',
    "start": 'goes back to the start of the board: {"height": 50-2000}',
    "swap": "swaps places with another player chosen at random",
    "luck": 'heads or tails: {"skip": n}: if it fails, the next n steps are skipped',
    "wait": '{"seconds": 0.1-10}',
    "model_anim": 'animates the event\'s model: {"anim": one of model_anims or "custom:<id>" of a model '
                  'animation, "seconds": 0.2-10}',
    "sound": '{"sound": a sound id from view_event_options, "volume": 10-200}',
    "effect": '{"effect": one of effects, "at": "player"|"model"|"space", "size": 0.2-5}',
    "camera": '{"camera": "close"|"far"|"model"|"shake"|"back", "seconds": 0.1-10} ("back" = normal camera)',
}


def _events(p):
    return p.setdefault("custom_events", [])


def _event(p, ident):
    for e in _events(p):
        if e.get("id") == ident or (e.get("name") or "").lower() == str(ident).lower():
            return e
    raise ValueError(f"there is no event {ident}. Use list_events to see them")


def _event_line(p, e):
    where = [x["space"] for x in p.get("event_spaces", []) if x.get("event") == e.get("id")]
    return (f"{e['id']}: {e.get('name') or e['id']} - model {e.get('model') or 'none'}, "
            f"{len(e.get('steps', []))} steps, on {', '.join(where) or 'no space'}")


def t_view_event_options():
    p = load()
    mii = [f"custom:{a['id']} ({a.get('name')})" for a in p.get("mii_anims", [])]
    obj = [f"custom:{a['id']} ({a.get('name')}, model {a.get('model')})" for a in p.get("obj_anims", [])]
    sounds_ = editor.sounds.labels()
    return "\n".join([
        "Step types (each step is {\"type\": ..., plus its fields}):",
        *(f"  {k}: {v}" for k, v in STEP_HELP.items()),
        f"motions: {', '.join(custom_events.MOTIONS)}",
        f"model_anims: {', '.join(custom_events.MODEL_ANIMS)}",
        f"effects: {', '.join(custom_events.EFFECTS)}",
        f"Mii animations made in Blender: {', '.join(mii) or 'none'}",
        f"model animations made in Blender: {', '.join(obj) or 'none'}",
        f"models: {custom_events.BUILTIN_BALL} (built-in beach ball), {', '.join(p.get('models', {})) or 'no imported ones'}",
        "sounds: " + ", ".join(s["id"] for s in sounds_),
        "songs (set_music): " + ", ".join(s["id"] for s in music_mod.songs()),
        "ready-made events (add_preset_event): " + ", ".join(x["name"] for x in custom_events.PRESETS),
        f"Limits: {custom_events.MAX_STEPS} steps per event, {custom_events.MAX_PLACED} spaces with events, "
        f"{custom_events.MAX_MODELS} different models and {custom_events.MAX_EFFECT_FILES} effect files "
        "among the placed events. An event's model stands \"side\" units beside its space, at \"scale\".",
    ])


def t_list_events():
    p = load()
    return "\n".join(_event_line(p, e) for e in _events(p)) or "There are no custom events yet."


def t_view_event(event):
    p = load()
    e = _event(p, event)
    return _event_line(p, e) + "\n" + json.dumps(e, ensure_ascii=False, indent=1)


def _clean_event(e):
    if not isinstance(e.get("steps", []), list):
        raise ValueError("steps must be a list")
    for s in e.get("steps", []):
        if not isinstance(s, dict) or s.get("type") not in custom_events.KIND:
            raise ValueError(f"unknown step {s}. Step types: {', '.join(custom_events.KIND)}")
    if len(e.get("steps", [])) > custom_events.MAX_STEPS:
        raise ValueError(f"{custom_events.MAX_STEPS} steps at most")
    e.setdefault("model", "")
    e.setdefault("side", 150)
    e.setdefault("scale", 1.0)
    e["name"] = str(e.get("name") or e["id"]).strip()[:40]
    return e


def t_save_event(event):
    if isinstance(event, str):
        event = json.loads(event)
    p = load()
    items = _events(p)
    e = dict(event)
    old = next((x for x in items if x.get("id") == e.get("id")), None) if e.get("id") else None
    if old is None:
        e["id"] = custom_events.new_id(items)
        items.append(_clean_event(e))
    else:
        items[items.index(old)] = _clean_event({**old, **e})
    save(p)
    return ("Saved. " + _event_line(p, e) + "\nPut it on a space with place_event. "
            "It is fully checked when the mod is built.")


def t_add_preset_event(preset, name=None):
    p = load()
    src = next((x for x in custom_events.PRESETS if x["name"].lower() == str(preset).lower()), None)
    if src is None:
        raise ValueError("unknown preset. Presets: " + ", ".join(x["name"] for x in custom_events.PRESETS))
    e = json.loads(json.dumps(src))
    e["id"] = custom_events.new_id(_events(p))
    if name:
        e["name"] = str(name)[:40]
    _events(p).append(e)
    save(p)
    return "Added. " + _event_line(p, e)


def t_delete_event(event):
    p = load()
    e = _event(p, event)
    p["custom_events"] = [x for x in _events(p) if x is not e]
    p["event_spaces"] = [x for x in p.get("event_spaces", []) if x.get("event") != e["id"]]
    save(p)
    return f"Deleted the event {e['id']} and took it off its spaces."


def t_place_event(space, event):
    p = load()
    get_space(board(p), space)
    e = _event(p, event)
    placed = [x for x in p.setdefault("event_spaces", []) if x["space"] != space]
    placed.append({"space": space, "event": e["id"]})
    p["event_spaces"] = placed
    save(p)  # checks the zone, the game events, the other challenges and the limits
    return f"{space} now has the event {e.get('name') or e['id']} ({len(placed)} of {custom_events.MAX_PLACED})."


def t_remove_event_from_space(space):
    return _remove("event_spaces", "custom event", space)


# ---------------------------------------------------------------------------
# Models, accessories, textures and the mod's details

def t_list_models():
    p = load()
    lines = [f"{custom_events.BUILTIN_BALL}: built-in beach ball (for events)"]
    lines += [f"{k}: built-in accessory" for k in models.BUILTIN_ACCESSORIES]
    lines += [f"{k}: imported from {Path(v.get('source', '?')).name}" for k, v in p.get("models", {}).items()]
    lines.append(f"Placed on the board ({len(p.get('placed', []))} of {models.MAX_PLACED}):")
    lines += [f"  #{i}: {c['model']} at ({c['pos'][0]:.0f}, {c['pos'][1]:.0f}, {c['pos'][2]:.0f}), "
              f"rotation {c.get('rotation', 0)}, scale {c.get('scale', 1)}" for i, c in enumerate(p.get("placed", []))]
    lines.append(f"Accessories worn by every Mii ({len(p.get('accessories', []))} of {models.MAX_ACCESSORIES}):")
    lines += [f"  #{i}: {a['model']} on {a.get('bone', 'head')}, pos {a.get('pos')}, rot {a.get('rot', [0, 0, 0])}, "
              f"scale {a.get('scale', 1)}" for i, a in enumerate(p.get("accessories", []))]
    return "\n".join(lines)


def t_import_model(path):
    r = editor.import_model(path)
    return f"Imported as {r['id']}. Place it with place_model, or use it in an event or as an accessory."


def t_delete_model(model):
    if model not in load().get("models", {}):
        raise ValueError(f"there is no imported model {model}")
    editor.delete_model(model)
    return f"Deleted {model}, its placed copies, its accessories and the event steps that needed it."


def t_place_model(model, x=None, z=None, height=None, space=None, rotation=0, scale=1):
    p = load()
    if model not in p.get("models", {}):
        raise ValueError(f"{model} isn't an imported model. Use list_models")
    if space:
        c = get_space(board(p), space)
        x0, y0, z0 = c["pos"]
        x = x0 + 200 if x is None else x
        z = z0 if z is None else z
        height = y0 if height is None else height
    if x is None or z is None:
        raise ValueError("give x and z, or a space to put it beside")
    p.setdefault("placed", []).append({"model": model, "pos": [round(float(x), 1), round(float(height or 0), 1),
                                                                round(float(z), 1)],
                                       "rotation": float(rotation), "scale": float(scale)})
    save(p)
    return f"Placed {model} as #{len(p['placed']) - 1}. The height doesn't snap to the ground: give it if needed."


def t_remove_placed_model(index):
    p = load()
    placed = p.get("placed", [])
    if not 0 <= int(index) < len(placed):
        raise ValueError(f"there is no placed model #{index}")
    gone = placed.pop(int(index))
    save(p)
    return f"Removed #{index} ({gone['model']}). The numbers of the next ones went down by one."


def t_add_accessory(model, bone="head", pos=None, rot=None, scale=None):
    p = load()
    if model not in models.BUILTIN_ACCESSORIES and model not in p.get("models", {}):
        raise ValueError("unknown model. Accessories: " + ", ".join(list(models.BUILTIN_ACCESSORIES) + list(p.get("models", {}))))
    if bone not in models.BONES:
        raise ValueError("bone must be one of " + ", ".join(models.BONES))
    default = models.ACCESSORY_DEFAULTS.get(model, {"pos": [0, 50, 0], "scale": 1})
    p.setdefault("accessories", []).append({"model": model, "bone": bone,
                                            "pos": [float(v) for v in (pos or default["pos"])],
                                            "rot": [float(v) for v in (rot or [0, 0, 0])],
                                            "scale": float(scale if scale is not None else default["scale"])})
    save(p)
    return f"Every Mii now wears {model} on the {bone} (#{len(p['accessories']) - 1})."


def t_remove_accessory(index):
    p = load()
    worn = p.get("accessories", [])
    if not 0 <= int(index) < len(worn):
        raise ValueError(f"there is no accessory #{index}")
    gone = worn.pop(int(index))
    save(p)
    return f"Removed the accessory #{index} ({gone['model']})."


def t_list_textures():
    return "\n".join(f"{n}: {t[1]}x{t[2]}" + (" (changed)" if (editor.textures.EDITED / f"{n}.png").exists() else "")
                     for n, t in sorted(editor.TEXTURES.items()))


def t_set_texture(texture, image):
    if texture not in editor.TEXTURES:
        raise ValueError(f"unknown texture {texture}. Use list_textures")
    if not Path(image).is_file():
        raise ValueError(f"I can't find {image}")
    w, h = editor.TEXTURES[texture][1:3]
    editor.textures.EDITED.mkdir(parents=True, exist_ok=True)
    editor.Image.open(image).convert("RGBA").resize((w, h), editor.Image.LANCZOS).save(editor.textures.EDITED / f"{texture}.png")
    return f"{texture} changed (resized to {w}x{h}). It reaches the game when the mod is built."


def t_restore_texture(texture):
    if texture not in editor.TEXTURES:
        raise ValueError(f"unknown texture {texture}")
    (editor.textures.EDITED / f"{texture}.png").unlink(missing_ok=True)
    return f"{texture} is the original again."


def t_set_mod_info(name=None, author=None, version=None, description=None):
    p = load()
    mod = p.setdefault("mod", {})
    for k, v in (("name", name), ("author", author), ("version", version), ("description", description)):
        if v is not None:
            mod[k] = str(v).strip()
    save(p)
    return "Mod details: " + json.dumps(mod, ensure_ascii=False)


# ---------------------------------------------------------------------------
# Opening cutscene, animations, sharing, testing

def t_view_intro():
    intro_ = load().get("intro") or {}
    return json.dumps(intro_, ensure_ascii=False, indent=1) if intro_ else "There is no opening cutscene."


def t_set_intro(on=True, skip=True, shots=None):
    p = load()
    if isinstance(shots, str):
        shots = json.loads(shots)
    p["intro"] = {"on": bool(on), "skip": bool(skip), "shots": shots if shots is not None else (p.get("intro") or {}).get("shots", [])}
    editor.intro.check(p)
    save(p)
    total = sum(max(0.5, float(s.get("seconds", 3))) for s in p["intro"]["shots"])
    return f"Opening cutscene {'on' if on else 'off'}: {len(p['intro']['shots'])} shots, {total:.1f} s."


def t_new_animation(kind, name, start=None, model=None):
    if kind == "model":
        r = editor.new_model_anim({"name": name, "model": model})
    elif kind == "mii":
        r = editor.new_anim({"name": name, "start": start})
    else:
        raise ValueError('kind must be "mii" or "model"')
    return (f"Created the animation {r['id']} and opened it in Blender. Whoever animates it saves with Ctrl+S; "
            f"then use it in an event step as \"custom:{r['id']}\" (motion for a Mii, model_anim for a model).")


def t_delete_animation(animation):
    p = load()
    if animation not in {a.get("id") for a in p.get("mii_anims", []) + p.get("obj_anims", [])}:
        raise ValueError(f"there is no animation {animation}")
    editor.delete_anim(animation)
    return f"Deleted {animation} (its .blend went to animations/deleted); the steps that used it went back to a ready-made one."


def t_export(what, path, event=None):
    if what == "event":
        e = _event(load(), event)
        editor.share.export_event(e["id"], path)
    elif what == "board":
        editor.share.export_board(path)
    else:
        raise ValueError('what must be "event" or "board"')
    return f"Saved {path}."


def t_import(what, path):
    if not Path(path).is_file():
        raise ValueError(f"I can't find {path}")
    if what == "event":
        r = editor.share.import_event(path)
        return f"Imported the event {r['name']} ({r['id']}). Put it on a space with place_event."
    if what == "board":
        editor.share.import_board(path)
        return "Imported the board: it replaced the current one."
    raise ValueError('what must be "event" or "board"')


def t_set_music(board=None, cave=None):
    p = load()
    music = p.setdefault("music", {})
    for where, song in (("board", board), ("cave", cave)):
        if song is not None:
            if song in ("", "original", music_mod.ORIGINAL[where]):
                music.pop(where, None)
            else:
                music[where] = song
    save(p)  # checks that the songs exist
    return "Music: " + ", ".join(f"{k} {music.get(k) or 'original (' + v + ')'}" for k, v in music_mod.ORIGINAL.items())


def t_check_setup():
    return json.dumps(editor.setup_check(), ensure_ascii=False, indent=1)


def t_read_game_log():
    lines = editor.read_game_log()
    return "\n".join(lines) or "No new messages from the game (is it running, and was the mod built with test_in_game?)."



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
     "Builds the mod with all the changes, installs it and opens PartyLauncher with it. It takes up to a couple of "
     "minutes. test_in_game also makes Dolphin save the game's messages (read them with read_game_log).",
     {"test_in_game": {"type": "boolean"},
      "close_launcher": {"type": "boolean", "description": "Close PartyLauncher first if it is open"}}, []),
    ("read_game_log", t_read_game_log,
     "The game's new messages (from our code and the SDK) since the last call, while testing in the game.", {}, []),
    ("check_setup", t_check_setup,
     "What the editor needs and whether it is installed: Pillow, PartyLauncher, the SDK, RiiStudio (models) and "
     "Blender (animations).", {}, []),
    # custom events
    ("view_event_options", t_view_event_options,
     "Everything a custom event can use: step types and their fields, animations, effects, sounds, models, "
     "ready-made events and limits. Read it before save_event.", {}, []),
    ("list_events", t_list_events, "Lists the custom events and the spaces they are on.", {}, []),
    ("view_event", t_view_event, "Shows a custom event as JSON (to change it and give it back to save_event).",
     {"event": {"type": "string", "description": "Id (e1) or name of a custom event"}}, ["event"]),
    ("save_event", t_save_event,
     "Creates a custom event (without id) or replaces one (with its id). Fields: name, model (\"\" for none, "
     "pm_ball or an imported model), side (distance of the model from the space, 150), scale (1) and steps, "
     "a list run in order when a player passes the space. See view_event_options.",
     {"event": {"type": "object", "description": "The event: {id?, name, model, side, scale, steps: [...]}"}},
     ["event"]),
    ("add_preset_event", t_add_preset_event, "Adds a copy of a ready-made event (Bouncy ball, Rocket, ...).",
     {"preset": {"type": "string"}, "name": {"type": "string", "description": "Optional name for the copy"}},
     ["preset"]),
    ("delete_event", t_delete_event, "Deletes a custom event and takes it off its spaces.", {"event": {"type": "string", "description": "Id (e1) or name of a custom event"}}, ["event"]),
    ("place_event", t_place_event,
     "Puts a custom event on an island space: it runs when a player passes it. The space can't have a game event "
     "or another challenge.", {"space": T_SPACE, "event": {"type": "string", "description": "Id (e1) or name of a custom event"}}, ["space", "event"]),
    ("remove_event_from_space", t_remove_event_from_space, "Takes the custom event off a space.",
     {"space": T_SPACE}, ["space"]),
    # models
    ("list_models", t_list_models, "Lists the models (imported and built-in), the placed ones and the accessories.",
     {}, []),
    ("import_model", t_import_model,
     "Imports a model exported from Blender as .fbx (needs RiiStudio). Returns its id.",
     {"path": {"type": "string", "description": "Full path of the .fbx file"}}, ["path"]),
    ("delete_model", t_delete_model, "Deletes an imported model and everything that used it.",
     {"model": {"type": "string"}}, ["model"]),
    ("place_model", t_place_model,
     "Puts a copy of an imported model on the board: at x, z (and height), or beside a space.",
     {"model": {"type": "string"}, "x": {"type": "number"}, "z": {"type": "number"},
      "height": {"type": "number"}, "space": T_SPACE,
      "rotation": {"type": "number", "description": "Degrees around the vertical axis"},
      "scale": {"type": "number"}}, ["model"]),
    ("remove_placed_model", t_remove_placed_model, "Removes a placed model by its number (see list_models).",
     {"index": {"type": "integer"}}, ["index"]),
    ("add_accessory", t_add_accessory,
     "Makes every Mii on the board wear a model (pm_party_hat, pm_crown or an imported one) on a bone: "
     "head, hand_r, hand_l or body. pos/rot/scale are optional (good values for the built-in ones).",
     {"model": {"type": "string"}, "bone": {"type": "string", "enum": ["head", "hand_r", "hand_l", "body"]},
      "pos": {"type": "array", "items": {"type": "number"}}, "rot": {"type": "array", "items": {"type": "number"}},
      "scale": {"type": "number"}}, ["model"]),
    ("remove_accessory", t_remove_accessory, "Removes an accessory by its number (see list_models).",
     {"index": {"type": "integer"}}, ["index"]),
    # textures and the mod
    ("list_textures", t_list_textures, "Lists the board's textures that can be changed and their size.", {}, []),
    ("set_texture", t_set_texture, "Replaces a texture with an image (PNG/JPG; it is resized).",
     {"texture": {"type": "string"}, "image": {"type": "string", "description": "Full path of the image"}},
     ["texture", "image"]),
    ("restore_texture", t_restore_texture, "Puts a texture back as in the original game.",
     {"texture": {"type": "string"}}, ["texture"]),
    ("set_music", t_set_music,
     "Changes the music of the island (board) or of the volcano cave for another song of the game: a STRM_WP_* "
     "label (list in view_event_options), or \"original\".",
     {"board": {"type": "string"}, "cave": {"type": "string"}}, []),
    ("set_mod_info", t_set_mod_info, "Sets the mod's name, author, version and description (for PartyLauncher).",
     {"name": {"type": "string"}, "author": {"type": "string"}, "version": {"type": "string"},
      "description": {"type": "string"}}, []),
    # cutscene, animations, sharing
    ("view_intro", t_view_intro, "Shows the opening cutscene (camera shots when a game starts) as JSON.", {}, []),
    ("set_intro", t_set_intro,
     "Sets the opening cutscene. Each shot: {eye: [x,y,z] camera, at: [x,y,z] where it looks, optional eye2/at2 "
     "(it moves there), seconds, in: cut|dissolve|fade|white, optional sound, shake}. Up to 12 shots. "
     "Positions are like the spaces' (view_board); a camera 600-1500 above the ground looks good.",
     {"on": {"type": "boolean"}, "skip": {"type": "boolean", "description": "The player can skip it with −"},
      "shots": {"type": "array", "items": {"type": "object"}}}, []),
    ("new_animation", t_new_animation,
     "Creates a Mii animation (kind mii; start: optional game animation to start from) or a model animation "
     "(kind model; model: its model) and opens it in Blender, where a person animates it.",
     {"kind": {"type": "string", "enum": ["mii", "model"]}, "name": {"type": "string"},
      "start": {"type": "string"}, "model": {"type": "string"}}, ["kind", "name"]),
    ("delete_animation", t_delete_animation, "Deletes a Mii or model animation.",
     {"animation": {"type": "string", "description": "Its id, e.g. a1 or k1"}}, ["animation"]),
    ("export", t_export, "Saves a custom event (.pmevent) or the whole board (.pmboard) to share it.",
     {"what": {"type": "string", "enum": ["event", "board"]}, "path": {"type": "string"}, "event": {"type": "string", "description": "Id (e1) or name of a custom event"}},
     ["what", "path"]),
    ("import", t_import,
     "Loads a shared event (.pmevent: it is added) or board (.pmboard: it replaces the current one, "
     "which is backed up).", {"what": {"type": "string", "enum": ["event", "board"]}, "path": {"type": "string"}},
     ["what", "path"]),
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
                "serverInfo": {"name": "party-mod-editor", "version": editor.VERSION},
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
