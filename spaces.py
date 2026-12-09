"""Board spaces: read them and apply the changes in project.json (type, value, position, paths).

Each space is a bone of the model (m001_77 island, m001_78 cave) with user data (ms_type...).
Its "connect" children point at the next space: the game links each one to the nearest space.
"""
import json
import struct
from pathlib import Path

from geometry import Brres

HERE = Path(__file__).resolve().parent
PROJECT = HERE / "project.json"

TYPE_NAMES = {0: "Normal", 1: "Forward", 2: "Back", 3: "Duel", 4: "Special", 5: "Dinosaur",
              6: "Tornado", 7: "Skull", 8: "UFO", 9: "Step", 10: "Path", 11: "Eruption"}
NORMAL_DATA = {"ms_type", "camera", "area", "bg", "plus", "minus", "minigame", "cave"}


# --- 3x4 matrices (row major) ---
def mul(a, b):
    r = [0.0] * 12
    for i in range(3):
        for j in range(4):
            r[i * 4 + j] = sum(a[i * 4 + k] * b[k * 4 + j] for k in range(3)) + (a[i * 4 + 3] if j == 3 else 0)
    return r


def transform_point(a, p):
    return [a[i * 4] * p[0] + a[i * 4 + 1] * p[1] + a[i * 4 + 2] * p[2] + a[i * 4 + 3] for i in range(3)]


def inverse(a):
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


class Bone:
    def __init__(self, b, o, name):
        self.o, self.name = o, name
        parent = b.s32(o + 0x5C)
        self.parent = o + parent if parent else None
        self.world = list(struct.unpack_from(">12f", b.d, o + 0x70))
        self.data = {}
        if b.s32(o + 0x6C):
            for key, e in b.group(o + b.s32(o + 0x6C) + 4):
                values, count, kind = e + b.s32(e + 4), b.u32(e + 8), b.u32(e + 12)
                if kind == 0:
                    self.data[key] = ("int", values, [b.s32(values + 4 * i) for i in range(count)])
                elif kind == 1:
                    self.data[key] = ("float", values, None)
                else:
                    self.data[key] = ("str", values, bytes(b.d[values:b.d.index(b"\0", values)]).decode("latin-1"))


def read(raw):
    """name -> space (dict). Positions in game coordinates."""
    b = Brres(raw)
    spaces = {}
    for m in b.models():
        bones_list = b.section(m, 1)
        if not any(n == "masu_data" for n, _ in bones_list):
            continue
        zone = "cave" if any(n == "ms_cave" for n, _ in bones_list) else "island"
        bones = {o: Bone(b, o, n) for n, o in bones_list}
        board_spaces = {o: h for o, h in bones.items() if "ms_type" in h.data}
        for o, h in board_spaces.items():
            kind = h.data["ms_type"][2][0]
            extra = set(h.data) - NORMAL_DATA
            options = []
            if kind in (0, 1, 2, 3, 5, 6, 7, 8) and not extra:
                options = [0, 5, 6, 7, 8] + [1] * ("plus" in h.data) + [2] * ("minus" in h.data) \
                    + [3] * ("minigame" in h.data)
            value = next((h.data[k][2][0] for k in ("plus", "minus") if k in h.data and h.data[k][0] == "int"), None)
            spaces[h.name] = {
                "name": h.name, "zone": zone, "type": kind, "options": sorted(set(options)),
                "value": value, "events": sorted(extra), "pos": [h.world[3], h.world[7], h.world[11]],
                "links": [{"name": c.name, "pos": [c.world[3], c.world[7], c.world[11]]}
                          for c in bones.values() if c.parent == o],
                "_o": o, "_model": m,
            }
        for c in spaces.values():
            if c["_model"] != m:
                continue
            for k in c["links"]:
                k["target"] = min((d for d in spaces.values() if d["_model"] == m and d is not c),
                                  key=lambda d: sum((x - y) ** 2 for x, y in zip(d["pos"], k["pos"])))["name"]
    return spaces


def public(spaces):
    return [{k: v for k, v in c.items() if not k.startswith("_")} for c in spaces.values()]


def load_project():
    if PROJECT.exists():
        project = json.loads(PROJECT.read_text(encoding="utf-8"))
        import custom_events
        if custom_events.migrate(project):  # the old "balls" are now a custom event
            PROJECT.write_text(json.dumps(project, indent=1, ensure_ascii=False), encoding="utf-8")
        return project
    return {"spaces": {}, "links": {}}


def _write_bone(raw, b, o, world):
    """Puts a bone at the given world matrix: local translation, matrix and inverse."""
    parent = b.s32(o + 0x5C)
    parent_world = list(struct.unpack_from(">12f", raw, o + parent + 0x70)) if parent else \
        [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0]
    local = transform_point(inverse(parent_world), [world[3], world[7], world[11]])
    struct.pack_into(">3f", raw, o + 0x38, *local)
    struct.pack_into(">12f", raw, o + 0x70, *world)
    struct.pack_into(">12f", raw, o + 0xA0, *inverse(world))


def apply(raw, project=None, log=print):
    """Writes the project's changes into the bytearray. Raises ValueError if something isn't possible."""
    project = project or load_project()
    b = Brres(raw)
    spaces = read(bytes(raw))
    changes = project.get("spaces", {})
    moved = set()
    for name, c in changes.items():
        if name not in spaces:
            raise ValueError(f"space {name} doesn't exist")
        sp = spaces[name]
        h = Bone(b, sp["_o"], name)
        if "type" in c and c["type"] != sp["type"]:
            if c["type"] not in sp["options"]:
                raise ValueError(f"{name}: it can't be {TYPE_NAMES.get(c['type'], c['type'])}")
            struct.pack_into(">i", raw, h.data["ms_type"][1], c["type"])
            log(f"{name}: {TYPE_NAMES[sp['type']]} -> {TYPE_NAMES[c['type']]}")
        if c.get("value") is not None and c["value"] != sp["value"]:
            key = "plus" if "plus" in h.data else "minus"
            if sp["value"] is None or not 1 <= int(c["value"]) <= 20:
                raise ValueError(f"{name}: the number must be between 1 and 20")
            struct.pack_into(">i", raw, h.data[key][1], int(c["value"]))
        if "pos" in c and max(abs(x - y) for x, y in zip(c["pos"], sp["pos"])) > 0.05:
            world = list(h.world)
            world[3], world[7], world[11] = c["pos"]
            _write_bone(raw, b, sp["_o"], world)
            moved.add(name)
            log(f"{name}: moved")
    # paths: each "connect" goes on top of its target space
    final = {n: changes.get(n, {}).get("pos", c["pos"]) for n, c in spaces.items()}
    wanted = project.get("links", {})
    for name, sp in spaces.items():
        for k in sp["links"]:
            target = wanted.get(k["name"], k["target"])
            if target not in spaces or spaces[target]["_model"] != sp["_model"] or target == name:
                raise ValueError(f"{name}: it can't link to {target}")
            if target == k["target"] and name not in moved and target not in moved:
                continue
            o = next(o for n, o in b.section(sp["_model"], 1) if n == k["name"])
            world = list(struct.unpack_from(">12f", raw, o + 0x70))
            world[3], world[7], world[11] = final[target]
            _write_bone(raw, b, o, world)
            if target != k["target"]:
                log(f"{name}: now goes to {target}")
    # check: the game links each connect to the nearest space
    final_read = read(bytes(raw))
    for name, sp in final_read.items():
        for k in sp["links"]:
            expected = wanted.get(k["name"], spaces[name]["links"][
                [x["name"] for x in spaces[name]["links"]].index(k["name"])]["target"])
            if k["target"] != expected:
                raise ValueError(f"{name}: the path ends at {k['target']} instead of {expected}; "
                                 "two spaces are too close together")
    cycle = find_cycle(final_read)
    if cycle:
        raise ValueError("the path goes round in a circle (" + " → ".join(cycle) +
                         "): the game would get stuck on a black screen. Change the next space of one of them")


def find_cycle(spaces):
    """A route that comes back to a space it has already visited, or None."""
    following = {n: [k["target"] for k in c["links"]] for n, c in spaces.items()}
    state = {}
    for start in following:
        if state.get(start):
            continue
        stack = [(start, iter(following[start]))]
        path = [start]
        state[start] = 1
        while stack:
            node, children = stack[-1]
            child = next(children, None)
            if child is None:
                state[node] = 2
                stack.pop()
                path.pop()
            elif state.get(child) == 1:
                return path[path.index(child):] + [child]
            elif not state.get(child):
                state[child] = 1
                stack.append((child, iter(following.get(child, []))))
                path.append(child)
    return None
