# SPDX-License-Identifier: GPL-2.0-or-later
"""The bend point wizard (#7382): an armature becomes an armature asset by answering where it bends. The artist is never asked which bone.

A joint is a place where the rig bends. The steps: what is it (arm, leg, spine, tail, chain, or a proposal from the rig), one step per joint (click where it bends; a
proposal is lit up; Next takes it), try it (drag a joint, the whole rig stretches in a drawn preview, the armature itself is never touched), where it attaches and what can
plug into it, and a name. The result is an ordinary part contract (contract.py): leaving at any step opens Asset Edit Mode with the answers filled in, and Save Armature
Asset is the same function Asset Edit Mode uses.

While the wizard is on the armature object is hidden and every bone is drawn here (in the rest pose), so that only what belongs to the step is bright. The object comes back
on every way out, and before a file is saved.
"""
import itertools
import math
import copy

import bpy
import blf
import gpu
from bpy.app.handlers import persistent
from gpu_extras.batch import batch_for_shader
from mathutils import Vector
from bpy_extras import view3d_utils

from . import contract as C
from . import refit as R
from . import partedit as P
from . import adjust as A
from . import tile as T

WZ = {}          # the session; empty when off

# joint names and where they sit along the chain (share of its length): the fitting hints of a template. The shares are of a human limb; bends in the rig weigh in too.
TEMPLATES = {
    "arm":   dict(label="Arm", kind="arm", joints=("Shoulder", "Elbow", "Wrist", "Hand tip"), at=(0.0, 0.43, 0.80, 1.0), accepts="limb_root", socket_at=2, socket="digit_root"),
    "leg":   dict(label="Leg", kind="leg", joints=("Hip", "Knee", "Ankle", "Toe tip"), at=(0.0, 0.45, 0.85, 1.0), accepts="leg_root", socket_at=2, socket=""),
    "spine": dict(label="Spine", kind="spine", joints=("Pelvis", "Waist", "Chest", "Neck base"), at=None, accepts="", socket_at=-1, socket="head_root"),
    "tail":  dict(label="Tail", kind="tail", joints=("Tail base", "Tail tip"), at=None, accepts="tail_root", socket_at=-1, socket=""),
    "chain": dict(label="Chain", kind="chain", joints=("Root", "Tip"), at=None, accepts="other", socket_at=-1, socket="other"),
}
ORDER = ("arm", "leg", "spine", "tail", "chain", "propose")
CARD_LABEL = {"propose": "Propose from this rig"}
SOCKET_WORDS = {"digit_root": "a hand or a finger", "limb_root": "an arm", "leg_root": "a leg", "head_root": "a head", "tail_root": "a tail", "other": "something"}
TOGETHER = 0.02          # bone ends closer than this share of the chain's length are one place
PICK_PX = 26
SEG_COLOURS = ((0.35, 0.75, 1.0), (0.55, 0.9, 0.45), (0.85, 0.6, 1.0), (1.0, 0.55, 0.55), (0.45, 0.9, 0.85), (0.95, 0.85, 0.4), (0.7, 0.7, 1.0), (1.0, 0.7, 0.85))
COL_HERE = (1.0, 0.62, 0.1, 1.0)
COL_JOINT = (1.0, 0.85, 0.2, 1.0)


def active():
    return bool(WZ)


def rig_of():
    return bpy.data.objects.get(WZ.get("rig", ""))


def wanted(ob):
    """True for an armature that is no asset yet and no rig the kit built: the wizard is the way in"""
    if ob is None or ob.type != 'ARMATURE' or ob.data.get("bfa_rigging_kit"):
        return False
    if not len(ob.data.edit_bones if ob.mode == 'EDIT' else ob.data.bones):          # bones drawn in Edit Mode are not in data.bones until Edit Mode is left
        return False
    try:
        return C.read(ob) is None
    except ValueError:          # a damaged contract: Asset Edit Mode reports it
        return False


def steps():
    return ["what"] + ["bend"] * len(WZ["joints"]) + ["try", "attach", "name"]


def step():
    return steps()[WZ["step"]]


def bend_index():
    return WZ["step"] - 1 if step() == "bend" else -1


# --------------------------------------------------------------------------------------------- the places of the rig
def places():
    """every place a joint can be: [(bone, end, rest position in the armature's space)], one per spot, a deform bone preferred, then a head (what turns there)"""
    arm = rig_of().data
    out = []
    tol = WZ["tol"]
    for b in sorted(arm.bones, key=lambda b: not b.use_deform):
        for end in ("head", "tail"):
            p = Vector(b.head_local if end == "head" else b.tail_local)
            if not any((p - o[2]).length < tol for o in out):
                out.append((b.name, end, p))
    return out


def place_pos(j):
    b = rig_of().data.bones.get(j["bone"])
    return Vector(b.head_local if j["end"] == "head" else b.tail_local)


def chain_points(bones):
    pts, ends = [Vector(bones[0].head_local)], [(bones[0].name, "head", bones[0].name, bones[0].name)]
    for i, b in enumerate(bones):
        pts.append(Vector(b.tail_local))
        ends.append((b.name, "tail", b.name, bones[i + 1].name if i + 1 < len(bones) else b.name))
    return pts, ends


def long_chain(arm):
    """the longest connected chain of deform bones, however sharply it turns: an insect leg zigzags and contract.longest_chain takes a sharp turn for a side branch"""
    pool = {b.name for b in arm.bones if b.use_deform} or set(arm.bones.keys())
    memo = {}

    def down(b):
        if b.name not in memo:
            kids = [down(c) for c in b.children if c.name in pool and (Vector(c.head_local) - Vector(b.tail_local)).length <= 0.1 * max(b.length, c.length)]
            memo[b.name] = [b] + max(kids, key=lambda p: sum(x.length for x in p), default=[])
        return memo[b.name]
    roots = [b for b in arm.bones if b.name in pool and (b.parent is None or b.parent.name not in pool)]
    return max((down(r) for r in roots), key=lambda p: sum(x.length for x in p), default=[])


def stem(name):
    head, _, tail = name.rpartition(".")
    return head if head and tail.isdigit() else name


def propose(n, at):
    """n joints on the rig's main chain: the ends, and the points that fit the template's shares of the length best, a bend counting for and the inside of a split bone
    (thigh, thigh.001) against. -> [dict(bone, end) or None]"""
    arm = rig_of().data
    bones = C.longest_chain(arm)
    if len(bones) + 1 < n:
        bones = long_chain(arm) or bones
    if not bones:
        return [None] * n
    pts, ends = chain_points(bones)
    arc = [0.0]
    for a, b in zip(pts, pts[1:]):
        arc.append(arc[-1] + (b - a).length)
    L = max(arc[-1], 1e-9)
    share = [a / L for a in arc]
    at = at or [i / (n - 1) for i in range(n)]
    bend = [0.0] * len(pts)
    for i in range(1, len(pts) - 1):
        a, b = pts[i] - pts[i - 1], pts[i + 1] - pts[i]
        bend[i] = a.angle(b, 0.0) if a.length > 1e-9 and b.length > 1e-9 else 0.0
    inside = [False] * len(pts)
    for i in range(1, len(pts) - 1):
        inside[i] = stem(ends[i][2]) == stem(ends[i][3]) and ends[i][2] != ends[i][3]

    def cost(i, k):
        return 3.0 * abs(share[i] - at[k]) - 0.5 * min(bend[i] / math.radians(60), 1.0) + (1.0 if inside[i] else 0.0)
    interior = range(1, len(pts) - 1)
    if len(interior) >= n - 2:
        if math.comb(len(interior), n - 2) <= 20000:
            best = min(itertools.combinations(interior, n - 2), key=lambda s: sum(cost(i, k + 1) for k, i in enumerate(s)), default=())
        else:
            best = tuple(sorted(sorted(interior, key=lambda i: -bend[i])[:n - 2]))
        keep = [0] + list(best) + [len(pts) - 1]
    else:          # fewer places on the chain than joints asked for: what there is, the rest is left to the artist
        keep = list(range(len(pts) - 1)) + [None] * (n - len(pts)) + [len(pts) - 1]
    return [None if i is None else dict(bone=ends[i][0], end=ends[i][1]) for i in keep]


def joint_names(tpl, n):
    t = TEMPLATES[tpl]
    base = list(t["joints"])
    if n == len(base):
        return base
    if tpl in ("tail", "chain"):
        return [base[0]] + ["Bend %d" % i for i in range(1, n - 1)] + [base[-1]]
    if n > len(base):
        return base[:-1] + ["Bend %d" % i for i in range(len(base) - 1, n - 1)] + [base[-1]]
    return base[:n - 1] + [base[-1]]


def set_template(tpl, n=None):
    """the answer to "What is it?": the joints of the template, each with its proposal"""
    guess = WZ["guess"]
    if tpl == "propose":
        v = guess["variants"][0]
        tpl = guess["kind"] if guess["kind"] in TEMPLATES else "chain"
        WZ["joints"] = [dict(bone=j["bone"], end=j["end"]) for j in v["joints"]]
        while len(WZ["joints"]) < 3:
            WZ["joints"].append(None)
        WZ["names"] = joint_names(tpl, len(WZ["joints"]))
    else:
        t = TEMPLATES[tpl]
        if n is None:
            n = len(t["joints"])
            if tpl in ("tail", "chain", "spine"):          # as many as the rig's chain has places, at least three
                chain = long_chain(rig_of().data) if tpl == "chain" else C.longest_chain(rig_of().data)
                n = max(3, min(len(chain) + 1, 8 if tpl != "spine" else 5))
        at = t["at"] if t["at"] and len(t["at"]) == n else None
        WZ["joints"] = propose(n, at)
        WZ["names"] = joint_names(tpl, n)
    t = TEMPLATES[tpl]
    WZ.update(template=tpl, label=t["label"], accepts=t["accepts"], plug=0, sock={}, clicked=False, answered=False)
    if t["socket"]:
        i = t["socket_at"] % len(WZ["joints"])
        WZ["sock"] = {i: t["socket"]}
    WZ["step"] = 1
    _changed()


def set_bends(delta):
    """one bend more or fewer (a tail, a chain, a leg with a hock and a fetlock)"""
    n = len(WZ["joints"]) + delta
    if not 3 <= n <= 14:
        return
    if WZ.get("answered"):          # a joint that was clicked is an answer: + adds an empty bend after this step's joint, - takes this step's joint out, nothing else changes
        i = max(0, min(bend_index(), len(WZ["joints"]) - 2))
        at = i + 1 if delta > 0 else max(1, i)
        old = list(range(len(WZ["joints"])))
        if delta > 0:
            old.insert(at, None)
        else:
            old.pop(at)
        new_of = {o: k for k, o in enumerate(old) if o is not None}
        WZ["joints"] = [None if o is None else WZ["joints"][o] for o in old]
        WZ["names"] = joint_names(WZ["template"], n)
        WZ["plug"] = new_of.get(WZ["plug"], 0)
        WZ["sock"] = {new_of[o]: kind for o, kind in WZ["sock"].items() if o in new_of}
        WZ["step"] = 1 + min(at, n - 1)
        _changed()
        return
    k = max(0, min(bend_index(), n - 1))
    set_template(WZ["template"], n)
    WZ["step"] = 1 + k
    _changed()


def set_joint(i, bone, end):
    WZ["joints"][i] = dict(bone=bone, end=end)
    WZ["clicked"] = WZ["answered"] = True
    _changed()


def filled():
    return [(i, j) for i, j in enumerate(WZ["joints"]) if j is not None and j["bone"] in rig_of().data.bones]


def contract():
    """the answers as a part contract (also the half-finished ones: the joints that are set)"""
    rig = rig_of()
    c = copy.deepcopy(WZ["guess"])
    if "template" not in WZ:
        return c
    t = TEMPLATES[WZ["template"]]
    kind = t["kind"]
    c["kind"] = kind
    c["guess"] = ""
    c["name"] = (WZ.get("name") or "").strip() or c["name"]
    c["label"] = t["label"]
    v = c["variants"][0]
    ids, joints = [], []
    for i, j in filled():
        jid = C.slug(WZ["names"][i], "joint")
        while jid in ids:
            jid += "_2"
        ids.append(jid)
        joints.append(dict(id=jid, label=WZ["names"][i], bone=j["bone"], end=j["end"], at=i))
    plug = next((j["id"] for j in joints if j["at"] == WZ["plug"]), joints[0]["id"] if joints else "")
    socks = []
    total = sum((place_pos(b) - place_pos(a)).length for a, b in zip(joints, joints[1:])) or 1.0
    for i, skind in sorted(WZ["sock"].items()):
        j = next((x for x in joints if x["at"] == i), None)
        if j is None:
            continue
        b = rig.data.bones[j["bone"]]
        socks.append(dict(id=C.slug(skind.split("_")[0]), bone=j["bone"], end=j["end"], kind=skind, side="", dir=None, joint=j["id"],
                          own=bool(b.length < P.OWN_SOCKET_MAX * total and j["end"] == "head")))
    for x in joints:
        del x["at"]
    v["joints"] = joints
    v["sockets"] = socks
    use = "trunk" if kind == "spine" else ("limb" if kind in ("arm", "leg") else "chain")
    v["finder"] = dict(C.FINDER_DEFAULTS["leg" if kind == "leg" else use], length=round(total, 4))
    c["sides"]["mode"] = "C" if kind in ("spine", "tail") else "LR"
    if kind in ("spine", "tail"):
        v["finder"]["side"] = "C"
    c["plug"] = dict(joint="" if kind == "spine" else plug, accepts=[WZ["accepts"]] if WZ["accepts"] and kind != "spine" else [])
    return c


# --------------------------------------------------------------------------------------------- the rig at one place, and the preview
def turning_here(p):
    """the bones that turn at this place (their head is there), whatever they are for: deform, control, helper alike; at the end of a chain the bones that end there"""
    bones = rig_of().data.bones
    out = [b.name for b in bones if (Vector(b.head_local) - p).length < WZ["tol"]]
    return out or [b.name for b in bones if (Vector(b.tail_local) - p).length < WZ["tol"]]


def fit():
    """every bone stored against the segments between the joints, by the rule the refit builds with (refit.py): computed once per set of joints"""
    key = tuple((j["bone"], j["end"]) for _i, j in filled())
    if WZ.get("fit_key") == key:
        return WZ["fit"]
    rig = rig_of()
    rest = []
    for _i, j in filled():
        p = place_pos(j)
        if not rest or (p - rest[-1]).length > WZ["tol"]:
            rest.append(p)
    out = None
    if len(rest) >= 2:
        v = dict(joints=[dict(id="j%d" % k, bone=j["bone"], end=j["end"]) for k, (_i, j) in enumerate(filled())])
        hint = R.rest_hint(rig, v, R.joint_rest_positions(rig, v))
        Fr, _Fp = R.placed_frames(rest, hint, rest)
        length = sum((b - a).length for a, b in zip(rest, rest[1:]))
        bones = R.ordered_bones(rig)
        poles = R.ik_pole_masks(rig, bones, rest, Fr, length)
        bound = {j["bone"] for _i, j in filled()}
        hang, _cover = R.hanging_segments(bones, rest, Fr, length, bound | set(poles))
        store = {}
        for b in bones:
            h, t = Vector(b.head_local), Vector(b.tail_local)
            seg = hang.get(b.name)
            if seg is not None:
                store[b.name] = (R.fit_in_segment(rest, Fr, h, seg), R.fit_in_segment(rest, Fr, t, seg), seg)
            else:
                mk = poles.get(b.name)
                mid = R.fit_point(rest, Fr, (h + t) / 2, length, mk)
                store[b.name] = (R.fit_point(rest, Fr, h, length, mk), R.fit_point(rest, Fr, t, length, mk), R.dominant(mid)[0])
        out = dict(rest=rest, hint=hint, store=store)
    WZ["fit_key"], WZ["fit"] = key, out
    return out


def preview_bones():
    """{bone: (head, tail)} in the armature's space: the rest, or the rig stretched to a joint being dragged"""
    bones = {b.name: (Vector(b.head_local), Vector(b.tail_local)) for b in rig_of().data.bones}
    drag = WZ.get("drag")
    f = fit() if drag else None
    if not f:
        return bones
    k, pos = drag
    placed = [p.copy() for p in f["rest"]]
    at = place_pos(WZ["joints"][k])
    placed[min(range(len(placed)), key=lambda i: (placed[i] - at).length)] = pos
    _Fr, Fp = R.placed_frames(f["rest"], f["hint"], placed)
    for name, (fh, ft, _seg) in f["store"].items():
        bones[name] = (R.eval_point(Fp, fh), R.eval_point(Fp, ft))
    return bones


def placed_chain(arm):
    """the longest run of deform bones that lie end to start, whoever their parent is. long_chain() follows parents, which is wrong for a warning before the joints are known:
    on a generator's leg the thigh and the shin are not parent and child (the run was the shin alone), and under a chest it is the chest alone."""
    pool = [b for b in arm.bones if b.use_deform] or list(arm.bones)
    memo, open_ = {}, set()

    def down(b):
        if b.name in memo:
            return memo[b.name]
        open_.add(b.name)          # a ring of bones must not recurse for ever
        tails = [down(c) for c in pool if c.name not in open_ and (Vector(c.head_local) - Vector(b.tail_local)).length <= 0.1 * max(b.length, c.length)]
        open_.discard(b.name)
        best = max(tails, key=lambda p: sum(x.length for x in p), default=[])
        memo[b.name] = [b] + best
        return memo[b.name]
    return max((down(b) for b in pool), key=lambda p: sum(x.length for x in p), default=[])


def limb_warning():
    """One limb per asset: the sentence about the bones that would come along, "" when there are none. Before "What is it?" is answered the longest run of bones of the rig
    stands for the limb; at the name step the joints that were set. Read while drawing, so it is kept for the same answer."""
    rig = rig_of() if WZ else None
    st = step() if rig is not None else ""
    if st == "what":
        key = (st,)
    elif st == "name":
        key = (st,) + tuple((j["bone"], j["end"]) for _i, j in filled())
    else:
        return ""
    if WZ.get("limb_key") != key:
        if st == "what":
            bones = placed_chain(rig.data)
            js = [dict(bone=b.name, end="tail") for b in bones]
            if bones:
                js.insert(0, dict(bone=bones[0].name, end="head"))
        else:
            js = [j for _i, j in filled()]
        WZ["limb_key"], WZ["limb_text"] = key, C.outside_limb_sentence(len(C.outside_limb(rig, js)))
    return WZ["limb_text"]


# --------------------------------------------------------------------------------------------- the session
def begin(context, rig):
    end(context)
    P.end_session(context, quiet=True)
    A.end_session(context, quiet=True)
    mode_came_from = context.mode
    if rig.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    guess = C.guess_from_armature(rig)
    chain = long_chain(rig.data)
    length = sum(b.length for b in chain) or max(rig.dimensions) or 1.0
    WZ.update(rig=rig.name, guess=guess, step=0, joints=[None] * 3, names=["", "", ""], tol=TOGETHER * length, name="", sock={}, plug=0, drag=None, hover=None,
              mode_back={"EDIT_ARMATURE": "EDIT", "POSE": "POSE"}.get(mode_came_from), pose_position=rig.data.pose_position, was_hidden=rig.hide_get())
    rig.data.pose_position = 'REST'
    for o in context.view_layer.objects:
        o.select_set(o == rig)
    context.view_layer.objects.active = rig
    rig.hide_set(True)
    context.window_manager.bfa_rig_wiz_name = ""
    WZ["draw"] = bpy.types.SpaceView3D.draw_handler_add(_draw, (), 'WINDOW', 'POST_PIXEL')
    from . import entry
    if context.workspace is not None:
        context.workspace.status_text_set("Armature Asset Wizard: Enter is Next (on the name step: Save), Backspace is Back, Esc leaves to Asset Edit Mode%s" % (
            "" if entry.tool_header_visible(context) else "  (the tool settings bar is hidden: the buttons are in the Rig tab of the tool shelf)"))
    _redraw()
    entry.watch_mode()          # BFA #7394
    print("BFA_RIG wizard started: %s" % rig.name)


def end(context=None):
    """takes the wizard down and gives the armature back; writes nothing"""
    if not WZ:
        return
    h = WZ.get("draw")
    if h is not None:
        try:
            bpy.types.SpaceView3D.draw_handler_remove(h, 'WINDOW')
        except Exception:
            pass
    rig = rig_of()
    if rig is not None:
        rig.data.pose_position = WZ["pose_position"]
        try:
            rig.hide_set(WZ["was_hidden"])
        except RuntimeError:
            pass
    WZ.clear()
    from . import entry
    entry.clear_status()
    _redraw()


def leave(context):
    """out of the wizard, into Asset Edit Mode with the answers filled in. -> the armature, or None"""
    if not WZ:
        return None
    rig = rig_of()
    if rig is None:
        end(context)
        return None
    answered = "template" in WZ
    c = contract()
    mode_back = WZ["mode_back"]
    end(context)
    for o in context.view_layer.objects:
        o.select_set(o == rig)
    context.view_layer.objects.active = rig
    P.begin(context, rig, c)
    P.PE["mode_back"] = mode_back
    if not answered:
        P.PE["guessed"] = True
    return rig


def save(context):
    """the last step: Save Armature Asset, by the same function Asset Edit Mode uses; stays in Asset Edit Mode, where Test Drop is. -> (ok, messages)"""
    c_name = (WZ.get("name") or "").strip()
    if not c_name:
        t = TEMPLATES.get(WZ.get("template"), TEMPLATES["chain"])
        WZ["name"] = "%s %s" % (rig_of().name, t["label"])
    if leave(context) is None:
        return False, ["The armature is gone"]
    ok, msgs = P.mark_as_part(context)
    P.sync_props()
    return ok, msgs


def go(delta):
    WZ["step"] = max(0 if "template" not in WZ else 0, min(WZ["step"] + delta, len(steps()) - 1))
    WZ["drag"] = None
    WZ["clicked"] = False
    _changed()


def _changed():
    _redraw()


def _redraw():
    for w in bpy.context.window_manager.windows:
        for a in w.screen.areas:
            if a.type == 'VIEW_3D':
                a.tag_redraw()


def title():
    """(step number text, the one line that says what to do)"""
    s = step()
    total = 5          # one number per screen: what, the bends, try it, attach, name (it read 2, then 4)
    if s == "what":
        return "Step 1 of %d" % total, "What is it?"
    if s == "bend":
        i = bend_index()
        here = WZ["names"][i].lower()
        line = "Click where it bends: the %s" % here if not here.startswith("bend") else "Click where it bends: bend %d of %d" % (i, len(WZ["joints"]) - 2)
        j = WZ["joints"][i]
        if j is not None:
            n = len(turning_here(place_pos(j)))
            line += "   (%s there; Next takes it)" % ("1 bone turns" if n == 1 else "%d bones turn" % n)
        return "Step 2 of %d" % total, line
    if s == "try":
        return "Step 3 of %d" % total, "Try it: drag a joint, the rig stretches; release puts it back"
    if s == "attach":
        if WZ["template"] == "spine":
            return "Step 4 of %d" % total, "A spine is the root: it attaches to nothing. Click a joint to let something plug in there"
        return "Step 4 of %d" % total, "Where does it attach? Click the joint (now the %s). Shift+click: something plugs in here" % WZ["names"][WZ["plug"]].lower()
    return "Step 5 of %d" % total, "Name it, then Save Armature Asset (Enter)"


# --------------------------------------------------------------------------------------------- the pictures of step 1
CARD_W, CARD_H, CARD_GAP = 104, 92, 8
PICTURES = {          # in card units 0..1: polyline, the dots are its points
    "arm": [(0.12, 0.62), (0.45, 0.42), (0.74, 0.55), (0.9, 0.42)],
    "leg": [(0.42, 0.88), (0.54, 0.52), (0.42, 0.18), (0.7, 0.14)],
    "spine": [(0.5, 0.1), (0.46, 0.36), (0.52, 0.62), (0.5, 0.9)],
    "tail": [(0.12, 0.7), (0.34, 0.5), (0.54, 0.4), (0.72, 0.42), (0.9, 0.55)],
    "chain": [(0.1, 0.25), (0.28, 0.75), (0.46, 0.3), (0.64, 0.72), (0.9, 0.32)],
    "propose": [(0.14, 0.5), (0.38, 0.7), (0.62, 0.35), (0.86, 0.6)],
}


def bottom(area, region):
    """pixels of the viewport's bottom that an asset shelf lies over: what the wizard draws down there starts above it"""
    top = region.y
    for r in area.regions:
        if r.type in ('ASSET_SHELF', 'ASSET_SHELF_HEADER') and r.height > 1 and r.width > 1 and r.y < region.y + region.height / 2:
            top = max(top, r.y + r.height)
    return top - region.y


def free_span(area, region):
    """(left, width) of the part of the viewport that the tool shelf and the sidebar do not lie over, in region pixels"""
    left, right = 0, region.width
    for r in area.regions:
        if r.type in ('TOOLS', 'UI') and r.width > 1:
            if r.x + r.width / 2 < region.x + region.width / 2:
                left = max(left, r.x + r.width - region.x)
            else:
                right = min(right, r.x - region.x)
    return (left, right - left) if right - left > 100 else (0, region.width)


def cards(area, region):
    """[(template, x, y, w, h)] of the pictures in the viewport, in region pixels: one row, two or three on a narrow view"""
    s = P.ui_scale()
    w, h, g = CARD_W * s, CARD_H * s, CARD_GAP * s
    left, free = free_span(area, region)          # centred between the tool shelf and the sidebar
    cols = next((n for n in (6, 3) if free >= n * w + (n - 1) * g), 2)
    rows = (len(ORDER) + cols - 1) // cols
    x0 = left + (free - cols * w - (cols - 1) * g) / 2
    y0 = bottom(area, region) + 40 * s + (rows - 1) * (h + g)
    return [(t, x0 + (k % cols) * (w + g), y0 - (k // cols) * (h + g), w, h) for k, t in enumerate(ORDER)]


# --------------------------------------------------------------------------------------------- drawing
def _tris(shader, pts, col):
    shader.uniform_float("color", col)
    batch_for_shader(shader, 'TRIS', {"pos": pts}).draw(shader)


def _lines(pairs, col, width):
    if not pairs:
        return
    shader = gpu.shader.from_builtin('POLYLINE_UNIFORM_COLOR')
    vp = gpu.state.viewport_get()
    shader.bind()
    shader.uniform_float("viewportSize", (vp[2], vp[3]))
    shader.uniform_float("lineWidth", width)
    shader.uniform_float("color", col)
    batch_for_shader(shader, 'LINES', {"pos": [(p[0], p[1], 0.0) for p in pairs]}).draw(shader)


def _dot(shader, c, r, col):
    pts = []
    for k in range(16):
        a, b = math.tau * k / 16, math.tau * (k + 1) / 16
        pts += [(c[0], c[1]), (c[0] + r * math.cos(a), c[1] + r * math.sin(a)), (c[0] + r * math.cos(b), c[1] + r * math.sin(b))]
    _tris(shader, pts, col)


def _ring(c, r, col, width):
    pts = []
    for k in range(24):
        a, b = math.tau * k / 24, math.tau * (k + 1) / 24
        pts += [(c[0] + r * math.cos(a), c[1] + r * math.sin(a)), (c[0] + r * math.cos(b), c[1] + r * math.sin(b))]
    _lines(pts, col, width)


def _text(x, y, text, size, col=(1.0, 1.0, 1.0, 1.0), centre=False):
    blf.size(0, size)
    blf.color(0, *col)
    if centre:
        x -= blf.dimensions(0, text)[0] / 2
    blf.position(0, x, y, 0)
    blf.enable(0, blf.SHADOW)
    blf.shadow(0, 5, 0.0, 0.0, 0.0, 0.9)
    blf.draw(0, text)
    blf.disable(0, blf.SHADOW)


def screen(region, rv3d, p):
    """armature space -> region pixels (None behind the view)"""
    q = view3d_utils.location_3d_to_region_2d(region, rv3d, rig_of().matrix_world @ p)
    return None if q is None else (q.x, q.y)


def _draw():
    context = bpy.context
    region, rv3d = context.region, context.region_data
    if not WZ or rig_of() is None or rv3d is None:
        return
    s = P.ui_scale()
    shader = gpu.shader.from_builtin('UNIFORM_COLOR')
    gpu.state.blend_set('ALPHA')
    shader.bind()
    W, H = region.width, region.height
    _tris(shader, [(0, 0), (W, 0), (W, H), (0, 0), (W, H), (0, H)], (0.0, 0.0, 0.0, 0.28))          # everything behind the step dimmed
    st = step()
    bones = preview_bones()
    here, seg_of = set(), {}
    if st in ("bend", "try", "attach", "name"):
        f = fit()
        if f:
            seg_of = {n: v[2] for n, v in f["store"].items()}
    if st == "bend" and WZ["joints"][bend_index()] is not None:
        here = set(turning_here(place_pos(WZ["joints"][bend_index()])))
    groups = {}
    for name, (head, tail) in bones.items():
        a, b = screen(region, rv3d, head), screen(region, rv3d, tail)
        if a is None or b is None:
            continue
        if name in here:
            col, width = COL_HERE, 4.0
        elif seg_of and st != "what":
            c = SEG_COLOURS[seg_of.get(name, 0) % len(SEG_COLOURS)]
            col, width = (c[0], c[1], c[2], 0.55 if st == "bend" else 0.9), 2.0
        else:
            col, width = (0.8, 0.82, 0.86, 0.6), 2.0
        groups.setdefault((col, width), []).extend([a, b])
    for (col, width), pairs in sorted(groups.items(), key=lambda kv: kv[0][1]):
        _lines(pairs, col, width * s)
    shader.bind()
    for name in here:          # where each of the group starts turning: a dot at the head, a smaller one at the tail, so bones on top of each other can be counted
        q = screen(region, rv3d, bones[name][1])
        if q:
            _dot(shader, q, 3 * s, COL_HERE)
    pts = []
    for i, j in enumerate(WZ["joints"]):
        p = None
        if j is not None and j["bone"] in bones and "template" in WZ:
            p = bones[j["bone"]][0 if j["end"] == "head" else 1]
        pts.append(screen(region, rv3d, p) if p is not None else None)
    seen = [q for q in pts if q]
    if st in ("try", "attach", "name") and len(seen) > 1:
        _lines([p for a, b in zip(seen, seen[1:]) for p in (a, b)], (COL_JOINT[0], COL_JOINT[1], COL_JOINT[2], 0.6), 2.0 * s)
    for i, q in enumerate(pts):
        if q is None:
            continue
        cur = st == "bend" and i == bend_index()
        dim = st == "bend" and not cur
        shader.bind()
        _dot(shader, q, (7 if cur else 5) * s, (COL_JOINT[0], COL_JOINT[1], COL_JOINT[2], 0.35 if dim else 1.0))
        if cur:
            _ring(q, 13 * s, COL_HERE, 2.5 * s)
        if st in ("attach", "name") and i == WZ["plug"] and WZ["template"] != "spine":
            _ring(q, 13 * s, (1.0, 0.5, 0.1, 1.0), 3.0 * s)
            _text(q[0] + 16 * s, q[1] - 16 * s, "attaches here", 12 * s)
        if st in ("attach", "name") and i in WZ["sock"]:
            _ring(q, 10 * s, (0.45, 0.85, 1.0, 1.0), 2.5 * s)
            _text(q[0] + 16 * s, q[1] + 18 * s, "%s plugs in here" % SOCKET_WORDS.get(WZ["sock"][i], "something"), 12 * s, (0.6, 0.9, 1.0, 1.0))
        if not dim:
            _text(q[0] + 16 * s, q[1] + 2 * s, WZ["names"][i], 13 * s)
    if WZ.get("hover") is not None and st == "bend":
        q = screen(region, rv3d, WZ["hover"])
        if q:
            _ring(q, 8 * s, (1.0, 1.0, 1.0, 0.9), 1.5 * s)
    if st == "what":
        for tpl, x, y, w, h in cards(context.area, region):
            shader.bind()
            _tris(shader, [(x, y), (x + w, y), (x + w, y + h), (x, y), (x + w, y + h), (x, y + h)], (0.12, 0.13, 0.15, 0.93))
            pic = [(x + 0.08 * w + u * 0.84 * w, y + 0.26 * h + v * 0.68 * h) for u, v in PICTURES[tpl]]
            _lines([p for a, b in zip(pic, pic[1:]) for p in (a, b)], (0.75, 0.8, 0.9, 1.0), 4.0 * s)
            shader.bind()
            for k, q in enumerate(pic):
                _dot(shader, q, 4.5 * s, COL_JOINT if k else (1.0, 0.5, 0.1, 1.0))
            label = TEMPLATES[tpl]["label"] if tpl in TEMPLATES else "From this rig"
            _text(x + w / 2, y + 8 * s, label, 12 * s, centre=True)
    number, line = title()
    left, free = free_span(context.area, region)
    size = 13 * s if free < 600 * s else 15 * s          # BFA #7382: a narrow view wraps the line instead of cutting it off at both ends
    blf.size(0, size)
    rows = [""]
    for word in (number + "   " + line).split(" "):
        longer = (rows[-1] + " " + word) if rows[-1] else word
        if rows[-1] and blf.dimensions(0, longer)[0] > free - 16:
            rows.append(word)
        else:
            rows[-1] = longer
    low = bottom(context.area, region) + 12 * s
    warn = limb_warning()
    if warn:          # above the step's line (on step 1: above the pictures), in the colour of Asset Edit Mode's messages
        words, wrows = warn.split(" "), [""]
        for word in words:
            longer = (wrows[-1] + " " + word) if wrows[-1] else word
            if wrows[-1] and blf.dimensions(0, longer)[0] > free - 16:
                wrows.append(word)
            else:
                wrows[-1] = longer
        if st == "what":
            y0 = max(c[2] + c[4] for c in cards(context.area, region)) + 10 * s + (len(rows) if len(rows) > 1 else 0) * size * 1.35
        else:
            y0 = low + len(rows) * size * 1.35
        for k, text in enumerate(wrows):
            _text(left + free / 2, y0 + (len(wrows) - 1 - k) * size * 1.35, text, size, (1.0, 0.85, 0.3, 1.0), centre=True)
    for k, text in enumerate(rows):
        y = low + (len(rows) - 1 - k) * size * 1.35
        if st != "what":
            _text(left + free / 2, y, text, size, centre=True)
        else:          # under the pictures there is room for one row only: further rows go above them
            top = max(c[2] + c[4] for c in cards(context.area, region))
            _text(left + free / 2, top + 10 * s + (len(rows) - 1 - k) * size * 1.35 if len(rows) > 1 else y, text, size, centre=True)
    gpu.state.blend_set('NONE')


# --------------------------------------------------------------------------------------------- the tool settings bar
def draw_header(layout, context):
    st = step()
    w = context.region.width / max(0.5, context.preferences.view.ui_scale)
    wm = context.window_manager
    number, _line = title()
    if w >= 900:
        layout.label(text="Wizard: %s" % number.replace("Step ", "step "))
    if st == "what":
        row = layout.row(align=True)
        for t in ORDER:
            if w < 900 and t == "propose":
                row.operator("bfa_rig.wizard_template", text="From rig", icon='BONE_DATA').template = t
            else:
                row.operator("bfa_rig.wizard_template", text=CARD_LABEL.get(t) or TEMPLATES[t]["label"], icon='BONE_DATA').template = t
    else:
        row = layout.row(align=True)
        row.operator("bfa_rig.wizard_step", text="Back" if w >= 640 else "", icon='TRIA_LEFT').action = 'BACK'
        if st != "name":
            row.operator("bfa_rig.wizard_step", text="Next", icon='TRIA_RIGHT').action = 'NEXT'
            row.operator("bfa_rig.wizard_step", text="Skip" if w >= 640 else "", icon='FORWARD').action = 'SKIP'
        if st == "bend":
            row = layout.row(align=True)
            row.operator("bfa_rig.wizard_bends", text="", icon='REMOVE').delta = -1
            row.label(text="%d bends" % (len(WZ["joints"]) - 2) if w >= 760 else "%d" % (len(WZ["joints"]) - 2))
            row.operator("bfa_rig.wizard_bends", text="", icon='ADD').delta = 1
        if st == "attach":
            i = WZ["plug"]
            t = TEMPLATES[WZ["template"]]
            at = next(iter(WZ["sock"]), t["socket_at"] % len(WZ["joints"]))
            if WZ["template"] != "spine":
                sub = layout.row()
                if w < 500:          # BFA #7382: a split view at a large UI scale: a short dropdown keeps the Leave button on screen
                    sub.ui_units_x = 4
                sub.prop(wm, "bfa_rig_wiz_accepts", text="")
            row = layout.row(align=True)
            yes = "yes" if at in WZ["sock"] else "no"
            text = "Socket at %s: %s" % (WZ["names"][at].lower(), yes) if w >= 640 else "Socket: %s" % yes
            row.operator("bfa_rig.wizard_socket", text=text, icon='CHECKBOX_HLT' if at in WZ["sock"] else 'CHECKBOX_DEHLT', depress=at in WZ["sock"]).index = at
        if st == "name":
            sub = layout.row()
            sub.ui_units_x = 9 if w >= 640 else 6
            sub.prop(wm, "bfa_rig_wiz_name", text="", placeholder="Name")
            layout.operator("bfa_rig.wizard_save", text="Save Armature Asset" if w >= 760 else "Save", icon='CHECKMARK')
    layout.operator("bfa_rig.wizard_leave", text="Leave" if w >= 640 else "", icon='X')


def draw_shelf(layout, context):
    """the wizard's buttons in the tool shelf, so that it can be finished while the tool settings bar is hidden"""
    st = step()
    number, _line = title()
    layout.label(text=number.replace(" of ", "/"))          # short: the tool shelf is narrow
    if st == "what":
        for t in ORDER:
            layout.operator("bfa_rig.wizard_template", text="From Rig" if t == "propose" else TEMPLATES[t]["label"], icon='BONE_DATA').template = t
    else:
        layout.operator("bfa_rig.wizard_step", text="Back", icon='TRIA_LEFT').action = 'BACK'
        if st == "name":
            layout.prop(context.window_manager, "bfa_rig_wiz_name", text="", placeholder="Name")
            layout.operator("bfa_rig.wizard_save", text="Save", icon='CHECKMARK')
        else:
            layout.operator("bfa_rig.wizard_step", text="Next", icon='TRIA_RIGHT').action = 'NEXT'
            layout.operator("bfa_rig.wizard_step", text="Skip", icon='FORWARD').action = 'SKIP'
    layout.operator("bfa_rig.wizard_leave", text="Leave", icon='X')


class BFA_RIG_OT_wizard_start(bpy.types.Operator):
    """Make this armature an armature asset by answering where it bends"""
    bl_idname = "bfa_rig.wizard_start"
    bl_label = "Armature Asset Wizard"
    bl_options = {'REGISTER'}

    @classmethod
    def poll(cls, context):
        ob = context.object
        return ob is not None and ob.type == 'ARMATURE' and context.mode in {'OBJECT', 'POSE', 'EDIT_ARMATURE'} and not WZ and not P.active()

    def execute(self, context):
        if not len(context.object.data.bones) and context.mode != 'EDIT_ARMATURE':
            self.report({'ERROR'}, "Armature Asset Wizard: the armature has no bones")
            return {'CANCELLED'}
        begin(context, context.object)
        return {'FINISHED'}


class BFA_RIG_OT_wizard_template(bpy.types.Operator):
    """What is it? The answer gives the joints their names and proposes where they are"""
    bl_idname = "bfa_rig.wizard_template"
    bl_label = "What is it?"
    bl_options = {'INTERNAL'}
    template: bpy.props.StringProperty()

    @classmethod
    def poll(cls, context):
        return active()

    def execute(self, context):
        set_template(self.template)
        return {'FINISHED'}


class BFA_RIG_OT_wizard_step(bpy.types.Operator):
    """Back, Next, or Skip (on a bend: keep what is proposed for the rest and go to Try it)"""
    bl_idname = "bfa_rig.wizard_step"
    bl_label = "Wizard Step"
    bl_options = {'INTERNAL'}
    action: bpy.props.EnumProperty(items=[('BACK', "Back", ""), ('NEXT', "Next", ""), ('SKIP', "Skip", "")], default='NEXT')

    @classmethod
    def poll(cls, context):
        return active()

    def execute(self, context):
        st = step()
        if self.action == 'BACK':
            go(-1)
        elif st == "what":
            set_template("propose")
        elif st == "bend" and self.action == 'SKIP':
            go(len(WZ["joints"]) - bend_index())
        elif st == "name":          # Enter on the name step saves (there is no next step); the Save button's own function, with its own undo step
            done = BFA_RIG_OT_wizard_save.execute(self, context)
            if done == {'FINISHED'}:
                bpy.ops.ed.undo_push(message="Save Armature Asset")
            return done
        else:
            if st == "bend" and WZ["joints"][bend_index()] is None:
                self.report({'WARNING'}, "Click where it bends first, or Skip")
                return {'CANCELLED'}
            go(1)
        return {'FINISHED'}


class BFA_RIG_OT_wizard_bends(bpy.types.Operator):
    """One bend more or fewer"""
    bl_idname = "bfa_rig.wizard_bends"
    bl_label = "Number of Bends"
    bl_options = {'INTERNAL'}
    delta: bpy.props.IntProperty()

    @classmethod
    def poll(cls, context):
        return active()

    def execute(self, context):
        set_bends(self.delta)
        return {'FINISHED'}


class BFA_RIG_OT_wizard_socket(bpy.types.Operator):
    """Can something plug in here?"""
    bl_idname = "bfa_rig.wizard_socket"
    bl_label = "Socket Here"
    bl_options = {'INTERNAL'}
    index: bpy.props.IntProperty()

    @classmethod
    def poll(cls, context):
        return active()

    def execute(self, context):
        toggle_socket(self.index)
        return {'FINISHED'}


def toggle_socket(i):
    if i in WZ["sock"]:
        del WZ["sock"][i]
    else:
        t = TEMPLATES[WZ["template"]]
        WZ["sock"][i] = t["socket"] or {"arm": "digit_root", "leg": "digit_root", "tail": "other"}.get(WZ["template"], "other")
    _changed()


class BFA_RIG_OT_wizard_save(bpy.types.Operator):
    """Save Armature Asset with these answers; Test Drop is in the tool settings bar after it"""
    bl_idname = "bfa_rig.wizard_save"
    bl_label = "Save Armature Asset"
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        return active()

    def execute(self, context):
        ok, msgs = save(context)
        if not ok:
            self.report({'ERROR'}, " ".join(msgs))
            return {'CANCELLED'}
        if msgs:          # what points outside the asset, no deform bone: Asset Edit Mode says it, the wizard must too
            P.PE["messages"] = list(msgs)
            self.report({'WARNING'}, "Armature asset saved, but: " + " ".join(msgs))
        else:
            self.report({'INFO'}, "Armature asset saved: it is on the shelf in Armature Edit Mode. Test tries a drop")
        return {'FINISHED'}


class BFA_RIG_OT_wizard_leave(bpy.types.Operator):
    """Leave the wizard: Asset Edit Mode opens with the answers filled in"""
    bl_idname = "bfa_rig.wizard_leave"
    bl_label = "Leave the Wizard"
    bl_options = {'INTERNAL'}

    @classmethod
    def poll(cls, context):
        return active()

    def execute(self, context):
        leave(context)
        return {'FINISHED'}


class BFA_RIG_OT_wizard_pick(bpy.types.Operator):
    """Click where it bends; drag a joint in Try it"""
    bl_idname = "bfa_rig.wizard_pick"
    bl_label = "Wizard Click"
    bl_options = {'INTERNAL'}
    socket: bpy.props.BoolProperty()

    @classmethod
    def poll(cls, context):
        return active() and context.region is not None and context.region.type == 'WINDOW' and context.region_data is not None

    def _near(self, context, mouse, pts, limit):
        best, dist = None, limit * P.ui_scale()
        for key, p in pts:
            q = screen(context.region, context.region_data, p)
            if q is None:
                continue
            d = math.hypot(q[0] - mouse[0], q[1] - mouse[1])
            if d < dist:
                best, dist = key, d
        return best

    def invoke(self, context, event):
        if rig_of() is None:
            end(context)
            return {'CANCELLED'}
        mouse = (event.mouse_region_x, event.mouse_region_y)
        st = step()
        if st == "what":
            for tpl, x, y, w, h in cards(context.area, context.region):
                if x <= mouse[0] <= x + w and y <= mouse[1] <= y + h:
                    set_template(tpl)
                    return {'FINISHED'}
            return {'PASS_THROUGH'}
        if st == "bend":
            opts = places()
            k = self._near(context, mouse, [(i, o[2]) for i, o in enumerate(opts)], PICK_PX)
            if k is None:
                return {'PASS_THROUGH'}
            set_joint(bend_index(), opts[k][0], opts[k][1])
            return {'FINISHED'}
        joints = [(i, place_pos(j)) for i, j in filled()]
        k = self._near(context, mouse, joints, PICK_PX)
        if k is None:
            return {'PASS_THROUGH'}
        if st == "attach":
            if self.socket or WZ["template"] == "spine":
                toggle_socket(k)
            else:
                WZ["plug"] = k
                _changed()
            return {'FINISHED'}
        if st == "try":
            self.k = k
            self.start = place_pos(WZ["joints"][k])
            WZ["drag"] = (k, self.start.copy())
            context.window_manager.modal_handler_add(self)
            return {'RUNNING_MODAL'}
        return {'PASS_THROUGH'}

    def modal(self, context, event):
        if not WZ or rig_of() is None:
            return {'CANCELLED'}
        if event.type == 'MOUSEMOVE':
            M = rig_of().matrix_world
            w = view3d_utils.region_2d_to_location_3d(context.region, context.region_data, (event.mouse_region_x, event.mouse_region_y), M @ self.start)
            WZ["drag"] = (self.k, M.inverted() @ w)
            _redraw()
        elif event.type in {'LEFTMOUSE', 'ESC', 'RIGHTMOUSE'} and event.value in {'RELEASE', 'PRESS'}:
            if event.type == 'LEFTMOUSE' and event.value == 'PRESS':
                return {'RUNNING_MODAL'}
            WZ["drag"] = None          # release puts it back: this was only a look
            WZ["tried"] = WZ.get("tried", 0) + 1
            _redraw()
            return {'FINISHED'}
        return {'RUNNING_MODAL'}


class BFA_RIG_OT_wizard_hover(bpy.types.Operator):
    """Shows the place under the mouse"""
    bl_idname = "bfa_rig.wizard_hover"
    bl_label = "Wizard Hover"
    bl_options = {'INTERNAL'}

    @classmethod
    def poll(cls, context):
        return active() and WZ["step"] > 0 and context.region_data is not None

    def invoke(self, context, event):
        if step() == "bend" and rig_of() is not None:
            mouse = (event.mouse_region_x, event.mouse_region_y)
            best, dist = None, PICK_PX * P.ui_scale()
            for _b, _e, p in places():
                q = screen(context.region, context.region_data, p)
                if q and math.hypot(q[0] - mouse[0], q[1] - mouse[1]) < dist:
                    best, dist = p, math.hypot(q[0] - mouse[0], q[1] - mouse[1])
            if (best is None) != (WZ["hover"] is None) or (best is not None and (best - WZ["hover"]).length > 1e-6):
                WZ["hover"] = best
                context.region.tag_redraw()
        return {'PASS_THROUGH'}


classes = (BFA_RIG_OT_wizard_start, BFA_RIG_OT_wizard_template, BFA_RIG_OT_wizard_step, BFA_RIG_OT_wizard_bends, BFA_RIG_OT_wizard_socket, BFA_RIG_OT_wizard_save,
           BFA_RIG_OT_wizard_leave, BFA_RIG_OT_wizard_pick, BFA_RIG_OT_wizard_hover)
_keymaps = []


def _name_changed(wm, _context):
    if WZ:
        WZ["name"] = wm.bfa_rig_wiz_name


def _accepts_get(wm):
    items = [i[0] for i in P.C.SOCKET_KINDS] if hasattr(P.C, "SOCKET_KINDS") else []
    return items.index(WZ.get("accepts")) if WZ.get("accepts") in items else 0


@persistent
def _before_load(_dummy):
    end()          # what the wizard holds belongs to the file that goes away


@persistent
def _before_save(_dummy):
    """the armature is hidden and at rest only for the session: a saved file must not keep it that way. It is put back for the save and the wizard goes on after it
    (_after_save); ending the wizard here threw the artist's answers away on Ctrl+S."""
    rig = rig_of() if WZ else None
    if rig is not None:
        rig.data.pose_position = WZ["pose_position"]
        rig.hide_set(WZ["was_hidden"])


@persistent
def _after_save(_dummy):
    rig = rig_of() if WZ else None
    if rig is not None:
        rig.data.pose_position = 'REST'
        rig.hide_set(True)


def _handlers():
    h = bpy.app.handlers
    return [(h.save_pre, _before_save), (h.save_post, _after_save), (h.save_post_fail, _after_save), (h.load_pre, _before_load)]


def register():
    for c in classes:
        bpy.utils.register_class(c)
    wm = bpy.types.WindowManager
    wm.bfa_rig_wiz_name = bpy.props.StringProperty(name="Name", description="The name of the armature asset on the shelf", options={'SKIP_SAVE', 'TEXTEDIT_UPDATE'}, update=_name_changed)
    wm.bfa_rig_wiz_accepts = bpy.props.EnumProperty(name="Plugs into", description="The kind of socket this asset attaches to", options={'SKIP_SAVE'},
                                                    items=[("limb_root", "Arm socket", ""), ("leg_root", "Leg socket", ""), ("digit_root", "Hand socket", ""),
                                                           ("head_root", "Neck socket", ""), ("tail_root", "Tail socket", ""), ("other", "Any socket of its kind", "")],
                                                    get=lambda wm: ["limb_root", "leg_root", "digit_root", "head_root", "tail_root", "other"].index(WZ.get("accepts") or "other"),
                                                    set=lambda wm, i: (WZ.__setitem__("accepts", ["limb_root", "leg_root", "digit_root", "head_root", "tail_root", "other"][i]), _changed()) if WZ else None)
    for lst, fn in _handlers():
        lst.append(fn)
    kc = bpy.context.window_manager.keyconfigs.addon
    if kc:
        km = kc.keymaps.new(name="3D View", space_type='VIEW_3D')

        def add(idname, key, value='PRESS', **kw):
            kmi = km.keymap_items.new(idname, key, value, **kw)
            _keymaps.append((km, kmi))
            return kmi
        add("bfa_rig.wizard_pick", 'LEFTMOUSE')
        add("bfa_rig.wizard_pick", 'LEFTMOUSE', shift=True).properties.socket = True
        add("bfa_rig.wizard_hover", 'MOUSEMOVE', 'ANY')
        add("bfa_rig.wizard_step", 'RET').properties.action = 'NEXT'
        add("bfa_rig.wizard_step", 'BACK_SPACE').properties.action = 'BACK'
        add("bfa_rig.wizard_leave", 'ESC')
        for kmap in (km, kc.keymaps.new(name="Screen", space_type='EMPTY')):          # Ctrl+Z goes a step back; it must not undo the file underneath
            kmi = kmap.keymap_items.new("bfa_rig.wizard_step", 'Z', 'PRESS', ctrl=True)
            kmi.properties.action = 'BACK'
            _keymaps.append((kmap, kmi))


def unregister():
    end()
    for km, kmi in _keymaps:
        try:
            km.keymap_items.remove(kmi)
        except Exception:
            pass
    _keymaps.clear()
    for lst, fn in _handlers():
        if fn in lst:
            lst.remove(fn)
    del bpy.types.WindowManager.bfa_rig_wiz_name
    del bpy.types.WindowManager.bfa_rig_wiz_accepts
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
