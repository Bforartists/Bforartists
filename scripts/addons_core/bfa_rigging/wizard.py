# SPDX-License-Identifier: GPL-2.0-or-later
"""The bend point wizard (#7382): an armature becomes an armature asset by answering where it bends. The artist is never asked which bone.

A joint is a place where the rig bends. The steps: what is it (arm, leg, spine, tail, chain, or a proposal from the rig), one step per joint (click where it bends; a
proposal is lit up; Next takes it), try it (drag a joint, the whole rig stretches in a drawn preview, the armature itself is never touched), where it attaches and what can
plug into it, and a name. The result is an ordinary part contract (contract.py): leaving at any step opens Asset Edit Mode with the answers filled in, and Save Armature
Asset is the same function Asset Edit Mode uses.

BFA #7405: the wizard runs in Armature Edit Mode with the Armature Asset tool; the tool has Blender's bone drawing off and every bone is drawn here (in the rest pose), so that
only what belongs to the step is bright. Its keys are the tool's keys, its step text is in the hint at the top (hint.py). With `subset` it works on the selected bones only.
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
def arm_bones(arm=None):
    """the bones the wizard is about: all, or the ones that were selected for Make Asset from Selected Bones"""
    arm = arm or rig_of().data
    sub = WZ.get("subset")
    return [b for b in arm.bones if not sub or b.name in sub]


def places():
    """every place a joint can be: [(bone, end, rest position in the armature's space)], one per spot, a deform bone preferred, then a head (what turns there)"""
    arm = rig_of().data
    out = []
    tol = WZ["tol"]
    for b in sorted(arm_bones(arm), key=lambda b: not b.use_deform):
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
    pool = {b.name for b in arm_bones(arm) if b.use_deform} or {b.name for b in arm_bones(arm)}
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
    bones = C.longest_chain(arm) if not WZ.get("subset") else long_chain(arm)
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
    if tpl == "propose" and WZ.get("subset"):
        tpl = "chain"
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
                chain = long_chain(rig_of().data) if tpl == "chain" or WZ.get("subset") else C.longest_chain(rig_of().data)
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
    pool = [b for b in arm_bones(arm) if b.use_deform] or arm_bones(arm)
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
def begin(context, rig, subset=None):
    end(context)
    P.end_session(context, quiet=True)
    from . import tool          # BFA #7405
    tool.ensure(context, rig)
    A.end_session(context, quiet=True)
    rig.update_from_editmode()
    guess = C.guess_from_armature(rig)
    WZ.update(rig=rig.name, subset=set(subset) if subset else None)
    chain = long_chain(rig.data)
    length = sum(b.length for b in chain) or max(rig.dimensions) or 1.0
    WZ.update(guess=guess, step=0, joints=[None] * 3, names=["", "", ""], tol=TOGETHER * length, name="", sock={}, plug=0, drag=None, hover=None)
    context.window_manager.bfa_rig_wiz_name = ""
    _redraw()
    print("BFA_RIG wizard started: %s%s" % (rig.name, " (%d selected bones)" % len(subset) if subset else ""))


def end(context=None):
    """takes the wizard down; writes nothing"""
    if not WZ:
        return
    WZ.clear()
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
    subset = WZ.get("subset")
    end(context)
    P.begin(context, rig, c, subset=sorted(subset) if subset else None)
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
    y0 = bottom(area, region) + 16 * s + (rows - 1) * (h + g)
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
    gpu.state.blend_set('ALPHA')          # BFA #7405: drawing text leaves blending off


def screen(region, rv3d, p):
    """armature space -> region pixels (None behind the view)"""
    q = view3d_utils.location_3d_to_region_2d(region, rv3d, rig_of().matrix_world @ p)
    return None if q is None else (q.x, q.y)


def covered(context):
    """BFA #7405: what of the view the step's bones cover: the strip keeps clear of it"""
    region, rv3d = context.region, context.region_data
    if not WZ or rig_of() is None or rv3d is None or step() == "what":
        return ()
    out = []
    for head, tail in preview_bones().values():
        for p in (head, tail):
            q = screen(region, rv3d, p)
            if q:
                out.append((q[0] - 12, q[1] - 12, q[0] + 12, q[1] + 12))
    return out


def draw(context):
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
    # BFA #7405: the look of the handle editor: capsules for the bones, its handles for the joints, its name tags, placed so that none lies on another
    from . import overlay as O
    sub = WZ.get("subset")
    drawn = []          # (order, a, b, radius, colour, alpha): bright ones last
    for name, (head, tail) in bones.items():
        a, b = screen(region, rv3d, head), screen(region, rv3d, tail)
        if a is None or b is None:
            continue
        r = max(3.0 * s, min(11.0 * s, 0.11 * math.hypot(b[0] - a[0], b[1] - a[1])))
        if sub and name not in sub:          # bones that stay out of the asset
            drawn.append((0, a, b, r * 0.7, (0.5, 0.5, 0.52), 0.10))
        elif name in here:
            drawn.append((3, a, b, r, COL_HERE[:3], 0.55))
        elif seg_of and st != "what":
            drawn.append((2, a, b, r, SEG_COLOURS[seg_of.get(name, 0) % len(SEG_COLOURS)][:3], 0.16 if st == "bend" else 0.34))
        else:
            drawn.append((1, a, b, r, (0.8, 0.82, 0.86), 0.18))
    for _order, a, b, r, col, alpha in sorted(drawn, key=lambda d: d[0]):
        O.capsule(a, b, r, (col[0], col[1], col[2], alpha), (col[0], col[1], col[2], min(1.0, alpha * 2.2)), 1.2 * s)
    pts = []
    for i, j in enumerate(WZ["joints"]):
        p = None
        if j is not None and j["bone"] in bones and "template" in WZ:
            p = bones[j["bone"]][0 if j["end"] == "head" else 1]
        pts.append(screen(region, rv3d, p) if p is not None else None)
    taken = [O.around(q, O.HANDLE_PX * s * 2.0) for q in pts if q]
    rect = O.HINT.get(region.as_pointer(), {}).get("rect")
    if rect:
        taken.append(rect)
    labels = []          # (point, words, colour)
    for i, q in enumerate(pts):
        if q is None:
            continue
        cur = st == "bend" and i == bend_index()
        dim = st == "bend" and not cur
        kind = 'joint'
        plug = st in ("attach", "name") and i == WZ["plug"] and WZ["template"] != "spine"
        sock = st in ("attach", "name") and i in WZ["sock"]
        if plug:
            kind = 'plug'
        elif sock:
            kind = 'socket'
        elif cur and not WZ.get("clicked"):
            kind = 'proposed'
        O.draw_handle(q, kind, O.HANDLE_PX * s * (0.65 if dim else 1.0), 0.45 if dim else 1.0, selected=cur)
        words = None if dim else WZ["names"][i]
        if plug:
            words += ": attaches here"
        if sock:
            words = "%s: %s plugs in here" % (words, SOCKET_WORDS.get(WZ["sock"][i], "something"))
        if words:
            labels.append((q, words, O.KINDS[kind][1]))
    placed = []
    for q, words, col in labels:
        w, h = O.tag_size(words, 11 * s)
        x, y, box = O.place(O.spots_around(O.around(q, O.HANDLE_PX * s * 2.0), w, h, 1), w, h, taken, region)
        taken.append(box)
        placed.append(box)
        O.tag(x, y, words, 11 * s, col)
    O.LABELS[region.as_pointer()] = placed
    if WZ.get("hover") is not None and st == "bend":
        q = screen(region, rv3d, WZ["hover"])
        if q:
            O.ring(q, 10 * s, (1.0, 1.0, 1.0, 0.9), 2.0 * s)
    if st == "what":
        for tpl, x, y, w, h in cards(context.area, region):
            gpu.state.blend_set('ALPHA')
            O.rounded(x, y, x + w, y + h, 8 * s, (0.05, 0.05, 0.06, 0.92))
            pic = [(x + 0.08 * w + u * 0.84 * w, y + 0.26 * h + v * 0.68 * h) for u, v in PICTURES[tpl]]
            for a, b in zip(pic, pic[1:]):
                O.capsule(a, b, 4.5 * s, (0.75, 0.82, 0.95, 0.30), (0.75, 0.82, 0.95, 0.75), 1.2 * s)
            for k, q in enumerate(pic):
                O.draw_handle(q, 'joint' if k else 'plug', 3.6 * s)
            label = TEMPLATES[tpl]["label"] if tpl in TEMPLATES else "From this rig"
            _text(x + w / 2, y + 8 * s, label, 12 * s, centre=True)
    gpu.state.blend_set('NONE')


# --------------------------------------------------------------------------------------------- the tool settings bar
def draw_header(layout, context):
    st = step()
    w = context.region.width / max(0.5, context.preferences.view.ui_scale)
    group = lambda: layout.row(align=True)
    wm = context.window_manager
    number, _line = title()
    if w >= 900:
        layout.label(text="Wizard: %s" % number.replace("Step ", "step "))
    if st == "what":
        row = group()
        for t in ORDER:
            if w < 900 and t == "propose":
                row.operator("bfa_rig.wizard_template", text="From rig", icon='BONE_DATA').template = t
            else:
                row.operator("bfa_rig.wizard_template", text=CARD_LABEL.get(t) or TEMPLATES[t]["label"], icon='BONE_DATA').template = t
    else:
        row = group()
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
            row = group()
            yes = "yes" if at in WZ["sock"] else "no"
            text = "Socket at %s: %s" % (WZ["names"][at].lower(), yes) if w >= 640 else "Socket: %s" % yes
            row.operator("bfa_rig.wizard_socket", text=text, icon='CHECKBOX_HLT' if at in WZ["sock"] else 'CHECKBOX_DEHLT', depress=at in WZ["sock"]).index = at
        if st == "name":
            sub = layout.row()
            sub.ui_units_x = 9 if w >= 640 else 6
            sub.prop(wm, "bfa_rig_wiz_name", text="", placeholder="Name")
            layout.operator("bfa_rig.wizard_save", text="Save Armature Asset" if w >= 760 else "Save", icon='CHECKMARK')
    layout.operator("bfa_rig.wizard_leave", text="Leave" if w >= 640 else "", icon='X')


def draw_sidebar(layout, context):
    """BFA #7405: the sidebar keeps what is set, not the step buttons: they are in the guide strip (not in a very narrow view), the tool settings and the tool
    shelf"""
    st = step()
    wm = context.window_manager
    layout.label(text="Wizard: %s" % title()[0].replace("Step ", "step "))
    if st == "what":
        layout.label(text="Click a picture in the view")
    elif st == "bend":
        layout.label(text="%d bends" % (len(WZ["joints"]) - 2))
    elif st == "attach":
        t = TEMPLATES[WZ["template"]]
        at = next(iter(WZ["sock"]), t["socket_at"] % len(WZ["joints"]))
        if WZ["template"] != "spine":
            layout.prop(wm, "bfa_rig_wiz_accepts", text="")
        layout.operator("bfa_rig.wizard_socket", text="Socket at %s" % WZ["names"][at].lower(), icon='CHECKBOX_HLT' if at in WZ["sock"] else 'CHECKBOX_DEHLT', emboss=False).index = at
    elif st == "name":
        layout.prop(wm, "bfa_rig_wiz_name", text="", placeholder="Name")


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
        context.object.update_from_editmode()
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


def _name_changed(wm, _context):
    if WZ:
        WZ["name"] = wm.bfa_rig_wiz_name


def _accepts_get(wm):
    items = [i[0] for i in P.C.SOCKET_KINDS] if hasattr(P.C, "SOCKET_KINDS") else []
    return items.index(WZ.get("accepts")) if WZ.get("accepts") in items else 0


def _handlers():
    return []          # BFA #7405: the armature is not hidden or posed for the session; a file load ends the wizard in tool.py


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


def unregister():
    end()
    for lst, fn in _handlers():
        if fn in lst:
            lst.remove(fn)
    del bpy.types.WindowManager.bfa_rig_wiz_name
    del bpy.types.WindowManager.bfa_rig_wiz_accepts
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
