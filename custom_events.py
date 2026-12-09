"""Custom events: challenges made in the editor's Events tab, step by step.

They live in project.json:
    "custom_events": [{"id": "e1", "name": "Bouncy ball", "model": "pm_ball", "side": 150, "scale": 1,
                       "steps": [{"type": "telop", "telop": "challenge"},
                                 {"type": "roll", "die": "normal"},
                                 {"type": "hop"},
                                 {"type": "fly", "spaces": "roll", "back": false, "height": 500}]}]
    "event_spaces":  [{"space": "msh2", "event": "e1"}]

When a player passes a space with a custom event, the game runs its steps in order (a class of ours derived
from the game's Action, like the Winter mod's CaveLeap: everything happens inside action(), a board
coroutine). Every custom event shares the space flag of the extra vines and only acts on its own space.

events.py puts the C++ code made here into generated_events.cpp.
"""
from pathlib import Path

HERE = Path(__file__).resolve().parent

MAX_PLACED = 8   # spaces with a custom event
MAX_MODELS = 4   # different models used by the events (the vfx kit loads 4 files at most)
MAX_STEPS = 16
BUILTIN_BALL = "pm_ball"  # the beach ball that comes with the editor (models/ball/ball.fbx)

# Step types and their options (the editor shows them; generate() turns them into C++)
TELOPS = {"challenge": 59, "happening": 56}  # ConfettiManager::TELOP_CHALLENGE_TIME / TELOP_HAPPENING
DICE = {"normal": 0, "silver": 2, "bronze": 3}  # DieKind: 1-6, 1-3, 1-2
# Player::Motion names (wp/mr001/PlayerManager.hpp) the editor offers
MOTIONS = {"cheer": "CHEER", "joy": "JOY", "win_cheer": "WIN_CHEER", "surprised": "SURPRISED",
           "nervous": "NERVOUS", "dizzy": "DIZZY", "disappointed": "DISAPPOINTED", "dejected": "DEJECTED",
           "trip": "TRIP", "crash": "CRASH", "tumble": "TUMBLE", "jump": "JUMP", "crouch": "CROUCH",
           "wave": "WAVE", "good_luck": "GOOD_LUCK", "lose": "LOSE", "versus": "VERSUS", "strike": "STRIKE1"}
KIND = {"telop": 1, "roll": 2, "motion": 3, "hop": 4, "fly": 5, "wait": 6, "model_anim": 8}
MII_ANIM = 7  # "motion" with "custom:<id>": a Mii animation made in Blender (anims.py)
# Animations of the event's model, done by code (no file needed)
MODEL_ANIMS = {"spin": 0, "bounce": 1, "wobble": 2, "grow": 3, "shake": 4, "float": 5}

BALL_PRESET = {"name": "Bouncy ball", "model": BUILTIN_BALL, "side": 150, "scale": 1.0,
               "steps": [{"type": "telop", "telop": "challenge"},
                         {"type": "roll", "die": "normal"},
                         {"type": "hop"},
                         {"type": "fly", "spaces": "roll", "back": False, "height": 500},
                         {"type": "motion", "motion": "cheer"}]}


def migrate(project):
    """The first test version used "balls": [{"space"}]; now they are a custom event."""
    balls = project.pop("balls", None)
    if not balls:
        return False
    events = project.setdefault("custom_events", [])
    ball = next((e for e in events if e.get("model") == BUILTIN_BALL), None)
    if ball is None:
        ball = dict(BALL_PRESET, id=new_id(events))
        events.append(ball)
    placed = project.setdefault("event_spaces", [])
    for b in balls:
        if not any(p["space"] == b["space"] for p in placed):
            placed.append({"space": b["space"], "event": ball["id"]})
    return True


def new_id(events):
    used = {e.get("id") for e in events}
    n = 1
    while f"e{n}" in used:
        n += 1
    return f"e{n}"


def model_file(ident):
    """The .brres of a model used by an event (the built-in ball is converted the first time)."""
    import models
    target = models.FOLDER / f"{ident}.brres"
    if ident == BUILTIN_BALL and not target.exists():
        models.convert(HERE / "models" / "ball" / "ball.fbx", BUILTIN_BALL)
    return target


def model_height(ident):
    """Height of the model (game units), from its triangles."""
    import models
    model_file(ident)
    top = 0.0
    for g in models.preview(ident)["groups"]:
        top = max([top] + g["pos"][1::3])
    return top


def check(project, build=False):
    """Raises ValueError if the custom events or their spaces are wrong.

    While editing (build=False) only the limits are checked, so a half-made event can still be saved;
    when building, the steps of the events placed on the board are checked too."""
    events = {e.get("id"): e for e in project.get("custom_events", [])}
    placed = project.get("event_spaces", [])
    if len(placed) > MAX_PLACED:
        raise ValueError(f"{MAX_PLACED} spaces with custom events at most")
    used_models = set()
    for p in placed:
        e = events.get(p.get("event"))
        if e is None:
            raise ValueError(f"custom event on {p['space']}: that event doesn't exist")
        if e.get("model"):
            used_models.add(e["model"])
    if len(used_models) > MAX_MODELS:
        raise ValueError(f"the custom events use {len(used_models)} different models: {MAX_MODELS} at most")
    if not build:
        return
    known = set(project.get("models", {})) | {BUILTIN_BALL}
    for e in (events[p["event"]] for p in placed):
        name = e.get("name") or e.get("id")
        if e.get("model") and e["model"] not in known:
            raise ValueError(f"event {name}: the model {e['model']} isn't in the project any more")
        steps = e.get("steps", [])
        if not steps:
            raise ValueError(f"event {name}: it has no steps")
        if len(steps) > MAX_STEPS:
            raise ValueError(f"event {name}: {MAX_STEPS} steps at most")
        for s in steps:
            t = s.get("type")
            if t not in KIND:
                raise ValueError(f"event {name}: unknown step {t}")
            if t == "motion" and str(s.get("motion", "")).startswith("custom:"):
                if s["motion"][7:] not in {a.get("id") for a in project.get("mii_anims", [])}:
                    raise ValueError(f"event {name}: its Mii animation doesn't exist any more")
            if t in ("hop", "model_anim") and not e.get("model"):
                raise ValueError(f"event {name}: “{'jump onto the model' if t == 'hop' else 'animate the model'}” needs a model")
            if t == "fly" and s.get("spaces", "roll") == "roll" and not any(
                    x.get("type") == "roll" for x in steps[:steps.index(s)]):
                raise ValueError(f"event {name}: it flies “as many spaces as the die”, but there is no die roll before")


def _step(e, s, mii_anims):
    t = s["type"]
    if t == "motion" and str(s.get("motion", "")).startswith("custom:"):
        return MII_ANIM, mii_anims.index(s["motion"][7:]), 0, 0
    if t == "model_anim":
        return KIND[t], MODEL_ANIMS.get(s.get("anim"), 0), max(10, min(600, round(float(s.get("seconds", 1.5)) * 60))), 0
    if t == "telop":
        return KIND[t], TELOPS.get(s.get("telop"), 59), 0, 0
    if t == "roll":
        return KIND[t], DICE.get(s.get("die"), 0), 0, 0
    if t == "motion":
        return KIND[t], "Player::MOTION_" + MOTIONS.get(s.get("motion"), "CHEER"), 0, 0
    if t == "hop":
        return KIND[t], 0, 0, 0
    if t == "fly":
        n = -1 if s.get("spaces", "roll") == "roll" else max(1, min(12, int(s["spaces"])))
        return KIND[t], n, max(50, min(2000, int(s.get("height", 500)))), 1 if s.get("back") else 0
    if t == "wait":
        return KIND[t], max(1, min(600, round(float(s.get("seconds", 1)) * 60))), 0, 0


def generate(project, log=print):
    """(C++ code of the custom events, "files" entries for the models). Empty code if there are none."""
    placed = project.get("event_spaces", [])
    if not placed:
        return "", []
    import models
    check(project, build=True)
    order = []  # events used, in order
    for p in placed:
        if p["event"] not in order:
            order.append(p["event"])
    events = {e["id"]: e for e in project.get("custom_events", [])}
    mii_anims = []  # Mii animations used (anims.py ids), in order
    for ident in order:
        for s in events[ident].get("steps", []):
            m = str(s.get("motion", "")) if s.get("type") == "motion" else ""
            if m.startswith("custom:") and m[7:] not in mii_anims:
                mii_anims.append(m[7:])
    steps_code, rows, files = [], [], {}
    if mii_anims:
        import anims
        for a in mii_anims:
            anims.export(a)
            files[a + ".branm"] = {"disc": f"{models.DISC_FOLDER}/{a}.branm", "file": f"disc/party_mod/{a}.branm"}
            log(f"Mii animation {a}")
    for i, ident in enumerate(order):
        e = events[ident]
        steps = [_step(e, s, mii_anims) for s in e.get("steps", [])] + [(0, 0, 0, 0)]
        steps_code.append(f"static const CStep kSteps{i}[] = {{" +
                          ", ".join("{%s, %s, %s, %s}" % s for s in steps) + "};")
        model = e.get("model") or ""
        scale = max(0.1, min(5.0, float(e.get("scale", 1))))
        top = 0.0
        if model:
            model_file(model)
            top = model_height(model) * scale
            files[model] = {"disc": f"{models.DISC_FOLDER}/{model}.brres", "file": f"disc/party_mod/{model}.brres"}
        res = f'"{models.DISC_FOLDER}/{model}.brres", "{model}"' if model else "0, 0"
        rows.append(f"    {{{res}, {float(e.get('side', 150)):.1f}f, {scale:.3f}f, {top:.1f}f, kSteps{i}}}")
        log(f"custom event {e.get('name') or ident}: {len(steps) - 1} steps" + (f", model {model}" if model else ""))
    places = [f'    {{"{p["space"]}", {order.index(p["event"])}}}' for p in placed] + ["    {0, 0}"]
    anim_rows = [f'    "{models.DISC_FOLDER}/{a}.branm"' for a in mii_anims] + ["    0"]
    code = (CODE.replace("@STEPS@", "\n".join(steps_code)).replace("@MII_ANIMS@", ",\n".join(anim_rows)).replace("@EVENTS@", ",\n".join(rows))
            .replace("@PLACES@", ",\n".join(places)))
    for p in placed:
        log(f"custom event {events[p['event']].get('name') or p['event']} on {p['space']}")
    return code, list(files.values())


CODE = r'''
// --- Custom events (made in the editor's Events tab): a class of ours derived from the game's Action ---
// When a player passes the space, action() runs the event's steps in order. The game calls it from a
// board coroutine, so it may sleep (like the Winter mod's CaveLeap). They share the flag of the extra
// vines and only act on their own space.
enum { STEP_END, STEP_TELOP, STEP_ROLL, STEP_MOTION, STEP_HOP, STEP_FLY, STEP_WAIT, STEP_MII_ANIM, STEP_MODEL_ANIM };
enum { MA_SPIN, MA_BOUNCE, MA_WOBBLE, MA_GROW, MA_SHAKE, MA_FLOAT };
struct CStep {
    s16 kind, a, b, c; // TELOP a=telop; ROLL a=die; MOTION a=motion; FLY a=spaces (-1 the roll) b=height c=back;
                       // WAIT a=frames; MII_ANIM a=kMiiAnims index; MODEL_ANIM a=MA_* b=frames
};
struct CEvent {
    const char* res; // model file (0: no model)
    const char* mdl;
    f32 side, scale, top; // beside the path, size, height of its top
    const CStep* steps;
};
struct CPlace {
    const char* space;
    u16 event;
};
@STEPS@
static const CEvent kEvents[] = {
@EVENTS@
};
static const CPlace kPlaces[] = {
@PLACES@
};
// Mii animations made in Blender: added to a player's model the first time (cs::Model::addMotion)
static const char* const kMiiAnims[] = {
@MII_ANIMS@
};
static const int kNumMiiAnims = sizeof(kMiiAnims) / sizeof(kMiiAnims[0]) - 1;
static int sMiiMotion[4][sizeof(kMiiAnims) / sizeof(kMiiAnims[0])]; // motion id per player (-1: not added)
static const f32 kBlend = 0.25f; // motion blend (the game's own value)
static vfx::Set sEventVfx;
static int sEventCount;

class CustomEvent : public Action {
public:
    CustomEvent(Space* space, const CEvent* def) : Action(kFlag, 0), mSpace(space), mDef(def), mModel(0), mYaw(0.0f) {
        nw4r::math::VEC3 s = space->getPos();
        f32 dx = 0.0f, dz = 1.0f;
        if (space->getNextNum() > 0) {
            nw4r::math::VEC3 n = space->getNext(0)->getPos();
            dx = n.x - s.x;
            dz = n.z - s.z;
            f32 d2 = dx * dx + dz * dz;
            if (d2 > 1.0f) {
                f32 inv = nw4r::math::FrSqrt(d2); // 1 / length
                dx *= inv;
                dz *= inv;
            }
        }
        mAt.x = s.x + dz * def->side; // to the right of the path
        mAt.y = s.y;
        mAt.z = s.z - dx * def->side;
        if (def->res) {
            mModel = sEventVfx.model(def->res, def->mdl, vfx::GROUP_MAP);
            if (mModel) {
                mModel->setPos(mAt.x, mAt.y, mAt.z);
                mModel->setRot(0.0f, atan2Deg(dx, dz), 0.0f);
                mYaw = atan2Deg(dx, dz);
                mModel->setScale(def->scale);
            }
        }
        sEventCount++;
    }
    virtual ~CustomEvent() {
        if (--sEventCount == 0)
            sEventVfx.release();
    }
    virtual void preAction(Player* p, Space* s, int reverse) {}
    virtual void postAction(Player* p, Space* s, int reverse) {}
    virtual void runChallenge(Player* p, Space* s) {}

    virtual void action(Player* p, Space* s, int reverse) {
        if (s != mSpace || reverse)
            return;
        if (NdProcess::getCurrent() == 0) {
            WP_LOG("custom event: not called from a coroutine");
            return;
        }
        cs::Model* m = static_cast<cs::Model*>(p);
        mRoll = 0;
        mOnModel = false;
        bool rolled = false;
        WP_LOG("custom event on space %d: player %d, %d steps left", mSpace->getIdx(), p->getIdx(), p->getStepsLeft());
        for (const CStep* st = mDef->steps; st->kind != STEP_END; st++) {
            switch (st->kind) {
            case STEP_TELOP:
                ui::gameTelop(st->a);
                break;
            case STEP_ROLL:
                mRoll = rollDie(p, st->a);
                rolled = true;
                break;
            case STEP_MOTION:
                m->changeMotion(st->a, 0.0f, kBlend, 0, 0);
                NdProcess::sleepV();
                waitMotion(m, 150);
                break;
            case STEP_HOP:
                hop(p);
                break;
            case STEP_FLY:
                fly(p, st->a < 0 ? mRoll : st->a, st->b, st->c != 0);
                break;
            case STEP_WAIT:
                NdProcess::sleep(st->a);
                break;
            case STEP_MII_ANIM:
                miiAnim(p, st->a);
                break;
            case STEP_MODEL_ANIM:
                animateModel(st->a, st->b);
                break;
            }
        }
        if (mOnModel) // still on the model: back down to the space
            jumpDown(p);
        if (rolled) {
            PlayerManager* pm = Singleton<PlayerManager>::getInstance();
            if (pm && pm->mDiceRoller)
                pm->mDiceRoller->hideNumber();
        }
        if (p->getStepsLeft() > 0)
            m->changeMotion(Player::MOTION_RUN, 0.0f, kBlend, 1, 0); // he runs on
        else
            p->setIdle(1);
        WP_LOG("custom event done: player %d on space %d", p->getIdx(), p->getSpace() ? p->getSpace()->getIdx() : -1);
    }

    // The event die (like the vine's): waits for the player's hit and the total shown
    static int rollDie(Player* p, int kind) {
        PlayerManager* pm = Singleton<PlayerManager>::getInstance();
        DiceRoller* r = pm ? pm->mDiceRoller : 0;
        if (r == 0)
            return 1;
        p->startEventRoll(kind, DIE_NONE, Player::MOTION_EVENT_ROLL_READY);
        for (int i = 0; i < 60 * 60 && !r->isDone(); i++)
            NdProcess::sleepV();
        int roll = r->getRollTotal();
        WP_LOG("custom event: rolled %d", roll);
        NdProcess::sleep(20);
        return roll < 1 ? 1 : roll;
    }

    // A Mii animation of ours: added to this player's model once, then played like the game's
    static void miiAnim(Player* p, int i) {
        cs::Model* m = static_cast<cs::Model*>(p);
        int idx = p->getIdx() & 3;
        if (sMiiMotion[idx][i] < 0) {
            if (!vfx::fileExists(kMiiAnims[i])) {
                WP_LOG("custom event: animation %s missing", kMiiAnims[i]);
                return;
            }
            sMiiMotion[idx][i] = m->addMotion(kMiiAnims[i], 0);
            WP_LOG("custom event: animation %s added to player %d as motion %d", kMiiAnims[i], idx, sMiiMotion[idx][i]);
        }
        if (sMiiMotion[idx][i] < 0)
            return;
        m->changeMotion(sMiiMotion[idx][i], 0.0f, kBlend, 0, 0);
        NdProcess::sleepV();
        waitMotion(m, 60 * 20);
    }

    // The event's model moves by itself for a while, then goes back to how it was
    void animateModel(int kind, int frames) {
        if (mModel == 0)
            return;
        f32 k = mDef->scale;
        for (int i = 1; i <= frames; i++) {
            f32 t = (f32)i / frames, fade = 1.0f - t;
            f32 x = mAt.x, y = mAt.y, z = mAt.z, rz = 0.0f, yaw = mYaw, size = k;
            switch (kind) {
            case MA_SPIN:
                yaw += 720.0f * t;
                break;
            case MA_BOUNCE: {
                f32 s = sinDeg(t * 540.0f);
                y += (s < 0 ? -s : s) * 70.0f * fade;
                break;
            }
            case MA_WOBBLE:
                rz = sinDeg(t * 1080.0f) * 20.0f * fade;
                break;
            case MA_GROW:
                size = k * (1.0f + 0.6f * sinDeg(t * 180.0f));
                break;
            case MA_SHAKE:
                x += sinDeg(i * 97.0f) * 12.0f * fade;
                z += cosDeg(i * 131.0f) * 12.0f * fade;
                break;
            case MA_FLOAT:
                y += sinDeg(t * 180.0f) * 150.0f;
                yaw += 360.0f * t;
                break;
            }
            mModel->setPos(x, y, z);
            mModel->setRot(0.0f, yaw, rz);
            mModel->setScale(size);
            NdProcess::sleepV();
        }
        mModel->setPos(mAt.x, mAt.y, mAt.z);
        mModel->setRot(0.0f, mYaw, 0.0f);
        mModel->setScale(k);
    }

    static void waitMotion(cs::Model* m, int frames) {
        for (int i = 0; i < frames && !m->isMotionEnd(); i++)
            NdProcess::sleepV();
    }

    // An arc from a to b (h above the straight line), facing b
    static void arc(cs::Model* m, const Vec& a, const Vec& b, f32 h, int frames) {
        if (b.x != a.x || b.z != a.z)
            m->setRot(0.0f, atan2Deg(b.x - a.x, b.z - a.z), 0.0f);
        for (int i = 1; i <= frames; i++) {
            f32 t = (f32)i / frames;
            m->setPos(a.x + (b.x - a.x) * t, a.y + (b.y - a.y) * t + 4.0f * h * t * (1.0f - t),
                      a.z + (b.z - a.z) * t);
            NdProcess::sleepV();
        }
    }

    void squash(f32 amount) {
        if (mModel) {
            f32 k = mDef->scale;
            mModel->setScale(k * (1.0f + amount * 0.5f), k * (1.0f - amount), k * (1.0f + amount * 0.5f));
        }
    }

    // Jump onto the top of the model, which squashes under him
    void hop(Player* p) {
        cs::Model* m = static_cast<cs::Model*>(p);
        Vec start, top = {mAt.x, mAt.y + mDef->top, mAt.z};
        m->getPos(&start);
        m->setRot(0.0f, atan2Deg(top.x - start.x, top.z - start.z), 0.0f);
        m->changeMotion(Player::MOTION_CROUCH, 0.0f, kBlend, 0, 0);
        waitMotion(m, 40);
        m->changeMotion(Player::MOTION_JUMP, 0.0f, kBlend, 0, 0);
        arc(m, start, top, 80.0f, 20);
        m->changeMotion(Player::MOTION_CROUCH, 0.0f, kBlend, 0, 0);
        for (int i = 1; i <= 8; i++) {
            squash(0.04f * i);
            m->setPos(top.x, top.y - 0.04f * i * mDef->top, top.z);
            NdProcess::sleepV();
        }
        mOnModel = true;
    }

    // Fly n spaces forward (or back) and land there; from the model, it throws him
    void fly(Player* p, int n, f32 height, bool back) {
        cs::Model* m = static_cast<cs::Model*>(p);
        Space* dest = mSpace;
        for (int i = 0; i < n; i++) {
            Space* next = back ? dest->getPrev(0) : (dest->getNextNum() > 0 ? dest->getNext(0) : 0);
            if (next == 0)
                break;
            dest = next;
        }
        nw4r::math::VEC3 e = dest->getPos();
        Vec start, end = {e.x, e.y, e.z};
        m->getPos(&start);
        WP_LOG("custom event: fly %d spaces %s, to space %d", n, back ? "back" : "forward", dest->getIdx());
        if (mOnModel) {
            for (int i = 0; i < 6; i++) { // the model springs back
                squash(-0.12f + 0.04f * i);
                NdProcess::sleepV();
            }
            squash(0.0f);
            mOnModel = false;
        } else {
            m->changeMotion(Player::MOTION_CROUCH, 0.0f, kBlend, 0, 0);
            waitMotion(m, 30);
        }
        m->changeMotion(Player::MOTION_LEAP, 0.0f, kBlend, 1, 0);
        arc(m, start, end, height + n * 40.0f, 40 + n * 6);
        p->setSpace(dest);
        m->changeMotion(Player::MOTION_LEAP_LAND, 0.0f, kBlend, 0, 0);
        waitMotion(m, 40);
    }

    void jumpDown(Player* p) {
        cs::Model* m = static_cast<cs::Model*>(p);
        nw4r::math::VEC3 e = mSpace->getPos();
        Vec start, end = {e.x, e.y, e.z};
        m->getPos(&start);
        squash(0.0f);
        m->changeMotion(Player::MOTION_JUMP, 0.0f, kBlend, 0, 0);
        arc(m, start, end, 60.0f, 20);
        m->changeMotion(Player::MOTION_LAND, 0.0f, kBlend, 0, 0);
        waitMotion(m, 30);
        mOnModel = false;
    }

    Space* mSpace;
    const CEvent* mDef;
    cs::Model* mModel;
    Vec mAt;
    f32 mYaw;
    int mRoll;
    bool mOnModel;
};

static void createCustomEvents(Island* island) {
    SpaceManager* sm = island->mSpaceManager;
    for (int p = 0; p < 4; p++) // new board, new player models: their motions get added again
        for (int i = 0; i < kNumMiiAnims; i++)
            sMiiMotion[p][i] = -1;
    for (const CPlace* pl = kPlaces; pl->space; pl++) {
        Space* s = sm ? sm->findByName(pl->space) : 0;
        if (s == 0) {
            WP_LOG("custom event: space %s not found", pl->space);
            continue;
        }
        if (!s->hasFlag(kFlag))
            s->mFlags.push_back((SpaceFlag)kFlag);
        new CustomEvent(s, &kEvents[pl->event]); // registers itself in the ActionManager
        WP_LOG("custom event %d on %s", pl->event, pl->space);
    }
}
'''
