# SPDX-FileCopyrightText: 2026 Bforartists Authors
#
# SPDX-License-Identifier: GPL-2.0-or-later

"""The data of an armature asset: what it is made of, how it is read, written and checked.

An armature asset has two layers. The CONTRACT is what the drop, the guesses and the handles need to know: the name,
the kind, the named joints in order, the plug, the sockets, how the sides work, which finder to use and how far to
trust it, which builder makes the bones, the variants and the tile picture. It is plain data (JSON on the armature
object that is the asset), the same for every builder. The BUILDER turns the placed joints into bones: "recipe" (the
JSON recipes of the three shipped assets), "armature" (the asset's own armature, copied and refitted to the joints) or
"graph" (a node graph: only a hook, nothing is built).

Whatever needs to know something about an asset asks this module: definition() gives the drop its dictionary,
activate() puts the finder data of an asset where the limb finder looks for it, label_of() names an asset in a rig.

The contract is stored as one JSON string in the custom property `bfa_rigging_part`, plus the integer
`bfa_rigging_part_version` (VERSION here). "part" in these and other stored names means an armature asset: they are
data in saved files, so they keep the name.
"""

import json
import re
import math
from bpy.app.translations import pgettext_n as n_, pgettext_rpt as rpt_
from mathutils import Vector

VERSION = 1
PROP = "bfa_rigging_part"
PROP_VERSION = "bfa_rigging_part_version"
KINDS = [("arm", n_("Arm"), n_("A limb that ends in a hand")),
         ("leg", n_("Leg"), n_("A limb that ends in a foot")),
         ("spine", n_("Spine"), n_("The root of a character: hips to neck")),
         ("tail", n_("Tail"), n_("A chain that hangs off the back")),
         ("chain", n_("Chain"), n_("Any chain of joints")),
         ("other", n_("Other"), n_("Anything else"))]
BUILDERS = ("armature", "recipe", "graph")
SOCKET_KINDS = [("limb_root", n_("Arm root"), n_("an arm plugs in here")),
                ("leg_root", n_("Leg root"), n_("a leg plugs in here")),
                ("head_root", n_("Head root"), n_("a head or neck plugs in here")),
                ("digit_root", n_("Hand root"), n_("a hand or a finger plugs in here")),
                ("tail_root", n_("Tail root"), n_("a tail plugs in here")),
                ("other", n_("Other"), n_("any asset that accepts it"))]
SIDE_MODES = [("LR", n_("Left and right"), n_("built on the side it is dropped on; names flip with the side")),
              ("C", n_("Centre"), n_("built once on the middle: no side"))]

# joint names offered by kind (the short list of the asset details); the first guess uses the list with as many names
# as there are joints
NAMES_BY_KIND = {
    "arm": ["shoulder", "elbow", "wrist", "hand_tip"],
    "leg": ["hip", "knee", "ankle", "toe_tip"],
    "spine": ["pelvis", "spine_1", "spine_2", "chest", "neck_base"],
    "tail": ["tail_base", "tail_1", "tail_2", "tail_3", "tail_4", "tail_5", "tail_tip"],
    "chain": ["joint_1", "joint_2", "joint_3", "joint_4", "joint_5", "joint_6", "joint_7"],
    "other": ["joint_1", "joint_2", "joint_3", "joint_4", "joint_5", "joint_6", "joint_7"],
}
# the finder data a kind starts with (the numbers of the shipped assets; an asset may override every key).
# Radii are relative to the asset's length.
FINDER_DEFAULTS = {
    "limb": dict(use="limb", radius_min_rel=0.0, radius_max_rel=0.12 / 0.70, jump=1.8, jump_down=0.0, step_limit=1.5,
                 min_frac=0.7, short_frac=0.8, max_frac=1.3, hand_frac=0.279, elbow_frac=0.545,
                 bend_hint=[0.0, 1.0, 0.0], side="auto", max_patch_fraction=0.7),
    "trunk": dict(use="trunk", radius_min_rel=0.05 / 0.55, radius_max_rel=0.30 / 0.55, jump=2.4, jump_down=1.3,
                  step_limit=1.6, min_frac=0.55, max_frac=1.6, bend_hint=[0.0, 1.0, 0.0], side="C",
                  max_patch_fraction=0.95),
}
FINDER_DEFAULTS["chain"] = dict(FINDER_DEFAULTS["limb"], use="chain", radius_max_rel=0.12 / 0.70)
FINDER_DEFAULTS["none"] = dict(FINDER_DEFAULTS["limb"], use="none")

REG = {}          # variant id -> dict(contract, variant): what activate() has seen; label_of() and the tests read it


# --------------------------------------------------------------------------------------------- small helpers
def slug(text, fallback="part"):
    s = re.sub(r"[^0-9a-zA-Z]+", "_", str(text)).strip("_").lower()
    return s or fallback


SHIPPED_IDS = ("arm", "chain2", "chain3", "leg", "spine")          # the variant ids of the three shipped assets


def unique_part_id(pid, name):
    """limb.FINDERS, tube.SPECS, REG and the drop's variant list are keyed by the variant id, and a library asset is
    read once and cached, so two assets with one id would take each other's finder and joint list. A made asset gets
    an id that no shipped asset and no other registered asset has."""
    k, cand = 1, pid
    while cand in SHIPPED_IDS or (cand in REG and REG[cand]["contract"].get("name") != name):
        k += 1
        cand = "%s_%d" % (pid, k)
    return cand


def label_from_id(i):
    return str(i).replace("_", " ").strip().capitalize()


def new_contract(name="Asset", kind="chain"):
    """an empty contract of one variant (the "armature" builder): joints, sockets and the plug are filled in the
    asset details"""
    pid = slug(name)
    variant = dict(id=pid, label=name, joints=[], sockets=[], finder=dict(FINDER_DEFAULTS["chain"]))
    return dict(version=VERSION, id=pid, name=name, label=name, kind=kind,
                plug=dict(joint="", accepts=["limb_root"]), sides=dict(mode="LR", author="L", mirror=True),
                builder=dict(kind="armature", payload={}), tile="", description="", variants=[variant])


def variant_of(c, vid=None):
    vs = c["variants"]
    if vid is None:
        return vs[0]
    for v in vs:
        if v["id"] == vid:
            return v
    return vs[0]


def joint_ids(v):
    return [j["id"] for j in v["joints"]]


def accepts_text(c):
    """the socket kinds an asset plugs into, as the comma separated string the drop's socket search takes (the spine
    plugs into nothing: the empty string)"""
    plug = c.get("plug") or {}
    return ",".join(plug.get("accepts") or []) if plug.get("joint") or c["kind"] != "spine" else ""


# --------------------------------------------------------------------------------------------- finder data
def finder_spec_of(c, v):
    """the dictionary the limb finder reads, made from the contract's finder block of one variant. The radii are
    relative to the asset's length in the contract, the finder wants metres."""
    f = dict(v.get("finder") or FINDER_DEFAULTS["limb"])
    use = f.get("use", "limb")
    base = FINDER_DEFAULTS.get(use, FINDER_DEFAULTS["limb"])
    f = dict(base, **f)
    length = float(f.get("length") or v.get("length") or (0.55 if use == "trunk" else 0.70))
    out = {k: f[k] for k in f if k not in ("use", "radius_min_rel", "radius_max_rel", "length", "proportions")}
    # "chain" and "none" use the limb finder's machinery; "none" is handled by the drop (no search at all)
    out["kind"] = "trunk" if use == "trunk" else "limb"
    out["radius_min"] = float(f["radius_min_rel"]) * length
    out["radius_max"] = float(f["radius_max_rel"]) * length
    out["length_expected"] = length
    out["use"] = use
    # the finder's special cases (leg knee, trunk) follow the kind, not the variant's name
    out["preset"] = c["kind"] if c.get("kind") in ("arm", "leg", "spine") else None
    out["side"] = "C" if c.get("sides", {}).get("mode") == "C" else f.get("side", "auto")
    if f.get("proportions"):
        out["proportions"] = list(f["proportions"])
    out["bend_hint"] = tuple(out.get("bend_hint", (0.0, 1.0, 0.0)))
    return out


def tube_spec_of(c, v):
    """the joint list of tube.SPECS (landmarks in order, number of elbows) from the contract's joints; an asset with
    joints is a chain: root, elbows, wrist, tip"""
    ids = joint_ids(v)
    before_tip = ids[-2] if len(ids) > 1 else ""
    spec = dict(landmarks=ids, elbows=max(0, len(ids) - 3),
                root_kind=((c.get("plug") or {}).get("accepts") or ["limb_root"])[0],
                tip_kind=next((s["kind"] for s in v.get("sockets", []) if s.get("joint") == before_tip), "-"))
    f = v.get("finder") or {}
    if f.get("proportions") and len(f["proportions"]) == len(ids):
        spec["proportions"] = list(f["proportions"])
    return spec


def prune(local_names=None):
    """After an undo (Ctrl+Z after Save Armature Asset takes the asset away): forget the assets of this file that are
    gone, so the kit's lists (REG, the drop's variant list, the cached library definitions) do not list them. An asset
    counts as there when the object it was read from exists and carries a contract. Shipped and library assets
    stay."""
    import bpy
    gone = []
    for vid, r in list(REG.items()):
        if not r.get("local"):
            continue
        o = bpy.data.objects.get(r["local"])
        if o is None or not has(o):
            gone.append(vid)
    for vid in gone:
        REG.pop(vid, None)
        try:
            from . import drop, limb, tube
            drop._VARIANT_ITEMS[:] = [it for it in drop._VARIANT_ITEMS if it[0] != vid]
            limb.FINDERS.pop(vid, None)
            tube.SPECS.pop(vid, None)
            drop._defs.clear()
        except Exception:          # only caches are cleared: a module that cannot be loaded has none
            pass
    return gone


def label_of(variant_id, side=""):
    """the name of an asset in a rig: the label of the contract that holds the variant, else the id; the side as .L /
    .R"""
    r = REG.get(variant_id)
    base = (r["contract"].get("label") if r else None) or variant_id.title()
    if r and len(r["contract"]["variants"]) > 1:
        shipped = {"arm": "Arm", "chain2": "Chain", "chain3": "Chain", "leg": "Leg", "spine": "Spine"}
        base = shipped.get(variant_id, r["variant"].get("short") or base)
    return base + ("" if side in ("C", "") else "." + side)


def activate(c, local=None):
    """Registers the finder data of every variant of a contract where limb.py, tube.py and the drop look for it; an
    entry the finder already has for that id is replaced by what the contract says. Idempotent."""
    from . import tube, limb
    for v in c["variants"]:
        vid = v["id"]
        fs = finder_spec_of(c, v)
        limb.FINDERS[vid] = fs
        if fs["use"] != "trunk":
            tube.SPECS[vid] = tube_spec_of(c, v)
        # local: the object of this file the asset was read from (prune forgets it when that object is gone)
        REG[vid] = dict(contract=c, variant=v, local=local)
        try:
            from . import drop
            drop.register_variant_item(vid, v.get("label") or c["label"], c.get("description") or "")
        except Exception:          # the list is only for the drop's own menu: a contract can be read without the drop
            pass


# --------------------------------------------------------------------------------------------- reading and writing
def has(obj):
    return obj is not None and (PROP in obj.keys())


def read(obj):
    """-> the contract of an object (an armature asset, or an armature that carries one), or None"""
    if obj is None or PROP not in obj.keys():
        return None
    try:
        c = json.loads(obj[PROP])
    except (ValueError, TypeError):          # a plain sentence instead of the JSON parser's message
        raise ValueError(rpt_("the asset data on %r is damaged and cannot be read; "
                              "make the asset again from a copy of the armature") % obj.name)
    if int(obj.get(PROP_VERSION, 1)) > VERSION:
        raise ValueError(rpt_("this asset was made by a newer version of the kit (contract version %s)")
                         % obj.get(PROP_VERSION))
    return c


def write(obj, c):
    obj[PROP] = json.dumps(c, separators=(",", ":"))
    obj[PROP_VERSION] = VERSION


def definition(obj, origin="local"):
    """the dictionary the drop works with, made from the contract of an object; the finder data is activated"""
    c = read(obj)
    if c is None:
        raise KeyError(rpt_("%r is not an armature asset (it has no asset data)") % getattr(obj, "name", obj))
    return definition_from_contract(c, origin, obj.name)


def definition_from_contract(c, origin="local", local=None):
    # the object of this file, not the asset's name: the two differ for an armature that kept its own name
    activate(c, (local or c.get("name")) if origin == "local" else None)
    b = c["builder"]
    recipes = (b.get("payload") or {}).get("recipes", {}) if b["kind"] == "recipe" else {}
    variants = [dict(id=v["id"], label=v["label"]) for v in c["variants"]]
    finders = {v["id"]: finder_spec_of(c, v) for v in c["variants"]}
    return dict(kind=c["kind"], variants=variants, default=c.get("default") or c["variants"][0]["id"],
                recipes=recipes, plug=accepts_text(c), origin=origin, finders=finders, contract=c, builder=b["kind"])


# --------------------------------------------------------------------------------------------- one limb per asset
# a bone with both ends within this share of the chain's length of the line through the joints lies on the limb
# (twist, deform bones under own controls)
ON_LIMB = 0.08


def outside_limb(rig, joints):
    """Names of the bones that are neither on the chain through `joints` ([{bone, end}], root first) nor its controls
    or helpers. The whole armature is saved as the asset and every bone is stretched with the limb, so a second limb
    or a torso comes along distorted: the artist has to be told. Counted as the limb: the joint bones and whatever
    lies along the line through them, everything that hangs from those (fingers), the bones their constraints and
    drivers read (IK target, pole, settings), non-deform bones whose constraints follow the limb, the non-deform bones
    those controls carry, and the non-deform parents above any of these (a root or a control group)."""
    bones = rig.data.bones
    js = [(bones[j["bone"]], j.get("end")) for j in joints if j.get("bone") in bones]
    if len(js) < 2:
        return []
    pts = [(b.head_local if end == "head" else b.tail_local).copy() for b, end in js]
    near = ON_LIMB * (sum((b - a).length for a, b in zip(pts, pts[1:])) or 1.0)

    def on_line(p):
        for a, b in zip(pts, pts[1:]):
            d = b - a
            t = max(0.0, min(1.0, (p - a).dot(d) / max(d.length_squared, 1e-12)))
            if (p - a - d * t).length <= near:
                return True
        return False
    # a first joint on a bone's TAIL names the parent side (a chest that ends at the shoulder):
    # that bone is not part of the limb by that alone
    limb = {b.name for i, (b, end) in enumerate(js) if not (i == 0 and end == "tail")}
    limb |= {b.name for b in bones if on_line(b.head_local) and on_line(b.tail_local)}
    for n in list(limb):
        limb |= {c.name for c in bones[n].children_recursive}
    reads, follows = {}, {}          # bone -> the bones it reads; bone -> the bones its constraints follow
    for pb in rig.pose.bones:
        for con in pb.constraints:
            subs = [getattr(con, "subtarget", ""), getattr(con, "pole_subtarget", "")]
            if con.type == 'ARMATURE':
                subs += [t.subtarget for t in con.targets]
            follows.setdefault(pb.name, set()).update(s for s in subs if s in bones)
    for n, subs in follows.items():
        reads.setdefault(n, set()).update(subs)
    if rig.animation_data is not None:
        for fc in rig.animation_data.drivers:
            m = re.match(r'pose\.bones\["([^"]+)"\]', fc.data_path)
            if m is None:
                continue
            for var in fc.driver.variables:
                for t in var.targets:
                    if t.id != rig:
                        continue
                    r = re.search(r'pose\.bones\["([^"]+)"\]', t.data_path or "")
                    names = (r.group(1) if r else "", t.bone_target)
                    reads.setdefault(m.group(1), set()).update(x for x in names if x in bones)
    parents = set()          # kept apart: what else hangs from a root or a control group is not the limb's
    while True:
        new = set()
        for n in limb | parents:
            new |= reads.get(n, set())
        for b in bones:
            carried = b.parent is not None and b.parent.name in limb
            if not b.use_deform and (follows.get(b.name, set()) & limb or carried):
                new.add(b.name)
        up = set()
        for n in limb | new:
            p = bones[n].parent
            while p is not None and not p.use_deform:
                up.add(p.name)
                p = p.parent
        if new <= limb and up <= parents:
            break
        limb |= new
        parents |= up
    return sorted(set(bones.keys()) - limb - parents)


def outside_limb_sentence(n):
    """the plain words for `n` bones outside the limb; "" for none"""
    if not n:
        return ""
    if n == 1:
        return rpt_("%d bone is not part of this limb and will be saved with it. One limb per asset for now.") % n
    return rpt_("%d bones are not part of this limb and will be saved with it. One limb per asset for now.") % n


# --------------------------------------------------------------------------------------------- validation
def validate(c, arm=None):
    """-> (errors, warnings): plain-word sentences. Errors stop Save Armature Asset; warnings are shown and pass.
    `arm` = the armature data when the bones should be checked."""
    err, warn = [], []
    if not str(c.get("name", "")).strip():
        err.append(rpt_("The asset has no name. Give it one in the asset details."))
    v = variant_of(c)
    js = v["joints"]
    if not js:
        err.append(rpt_("The asset has no joints yet. Click the end of a bone to add one."))
    elif len(js) < 3:
        if len(js) == 1:
            msg = rpt_("The asset has %d joint: it needs at least three (a root, a bend and a tip) "
                       "so the drop can place it.")
        else:
            msg = rpt_("The asset has %d joints: it needs at least three (a root, a bend and a tip) "
                       "so the drop can place it.")
        err.append(msg % len(js))
    ids = [j["id"] for j in js]
    if len(set(ids)) != len(ids):
        twice = ", ".join(sorted({i for i in ids if ids.count(i) > 1}))
        err.append(rpt_("Two joints have the same name (%s). Rename one.") % twice)
    # the drop still builds with two joints on one spot, but one of them does nothing: usually a wrong click
    if arm is not None:
        at = [getattr(arm.bones[j["bone"]], "head_local" if j.get("end") == "head" else "tail_local")
              for j in js if j.get("bone") in arm.bones]
        if len(at) == len(js):
            for i, k in [(i, k) for i in range(len(js)) for k in range(i + 1, len(js))]:
                if (at[i] - at[k]).length < 1e-5:
                    warn.append(rpt_("%s and %s are at the same place. Put one of them on another bone end.")
                                % (js[i].get("label") or js[i]["id"], js[k].get("label") or js[k]["id"]))
    plug = c.get("plug") or {}
    if js and c["kind"] != "spine" and not plug.get("joint"):
        err.append(rpt_("No plug: mark the joint where the asset attaches to the rest of the rig "
                        "(usually the first one)."))
    elif plug.get("joint") and plug["joint"] not in ids:
        err.append(rpt_("The plug joint %r is not one of the joints any more. Mark a plug again.") % plug["joint"])
    if plug.get("joint") and not plug.get("accepts"):
        err.append(rpt_("The plug accepts no socket kind. Choose which sockets the asset plugs into."))
    for s in v.get("sockets", []):
        if s.get("joint") and s["joint"] not in ids:
            err.append(rpt_("The socket %r sits on a joint that was removed. "
                            "Remove the socket or put it on another joint.") % s.get("id"))
        if not s.get("kind"):
            err.append(rpt_("The socket %r has no kind.") % s.get("id"))
    b = c.get("builder", {})
    if b.get("kind") not in BUILDERS:
        err.append(rpt_("The asset has no builder (armature, recipe or graph)."))
    if arm is not None and b.get("kind") == "armature":
        names = set(arm.bones.keys())
        for j in js:
            if j.get("bone") and j["bone"] not in names:
                err.append(rpt_("Joint %r is bound to the bone %r, which is not in the armature any more.")
                           % (j["id"], j["bone"]))
            if not j.get("bone"):
                err.append(rpt_("Joint %r is not on a bone end. Click a bone end to place it.") % j["id"])
        if not any(bb.use_deform for bb in arm.bones):
            warn.append(rpt_("No bone deforms: the asset builds, but it cannot skin a mesh by itself."))
        if len(arm.bones) == 0:
            err.append(rpt_("The armature has no bones."))
    if b.get("kind") == "graph":
        pay = b.get("payload") or {}
        per = pay.get("per_variant") or {}
        trees = [x.get("node_tree") for x in per.values() if isinstance(x, dict)]
        if pay.get("node_tree"):
            trees = [pay.get("node_tree")]
        if not any(trees):
            err.append(rpt_("The graph builder names no node tree. A graph asset carries its node tree with it: "
                            "set the name of the tree in the builder data."))
        if pay.get("whole_armature_only"):
            warn.append(rpt_("This graph asset builds a whole armature only: "
                             "it is not offered sockets or an existing rig to build into."))
        warn.append(rpt_("The graph builder is only a hook in this version: nothing is built from it."))
    return err, warn


# --------------------------------------------------------------------------------------------- the first guess
KIND_WORDS = {"arm": ("arm", "hand", "wrist", "elbow", "shoulder", "clavicle"),
              "leg": ("leg", "thigh", "shin", "calf", "knee", "foot", "ankle", "toe", "hip"),
              "tail": ("tail",),
              "spine": ("spine", "torso", "chest", "pelvis", "hips")}
FINDER_DEFAULTS["leg"] = dict(use="limb", radius_min_rel=0.0, radius_max_rel=0.14, jump=1.35, jump_down=0.0,
                              step_limit=1.5, min_frac=0.85, short_frac=0.8, max_frac=1.3, hand_frac=0.2,
                              elbow_frac=0.5, bend_hint=[0.0, -1.0, 0.0], side="auto", max_patch_fraction=0.45)


def default_names(kind, n):
    """the names of n joints by kind: the short list of the kind when it has exactly n names, else its first name,
    numbered joints and its last name; a generic chain is Joint 1 to Joint N"""
    if kind in ("chain", "other"):
        return ["joint_%d" % (i + 1) for i in range(max(n, 0))]
    lst = NAMES_BY_KIND.get(kind, NAMES_BY_KIND["chain"])
    if n == len(lst):
        return list(lst)
    if n <= 0:
        return []
    if n == 1:
        return [lst[0]]
    stem = "tail_%d" if kind == "tail" else "joint_%d"
    mid = [stem % i for i in range(1, n - 1)]
    return [lst[0]] + mid + [lst[-1]]


# a kind needs this many matching words in the bone names, else the guess is a generic chain (a neck is not a spine)
GUESS_MIN_SCORE = 2


def guess_kind(names):
    text = " ".join(n.lower() for n in names)
    best, score = "chain", 0
    for k, words in KIND_WORDS.items():
        sc = sum(text.count(w) for w in words)
        if sc > score:
            best, score = k, sc
    return best if score >= GUESS_MIN_SCORE else "chain"


SIDE_ANGLE = math.radians(40)          # a short child that turns away by more than this is a side branch
SIDE_SHARE = 0.35                      # ... when everything below it is shorter than this share of the chain so far
# a child that turns away from its parent by more than this (a feather off a wing bone) is a side branch,
# not the chain going on
CONTINUE_ANGLE = math.radians(80)


def longest_chain(arm):
    """The chain the artist most likely means: the longest chain (summed bone length) of deform bones from a root
    (every bone when none deforms), each bone followed by the child that starts where it ends (parented and connected,
    or parented with a gap of up to a quarter of the bone) and goes on in its direction; a child that turns away by
    more than CONTINUE_ANGLE is a side branch (a feather) and ends the chain, a twist bone that starts in the middle
    of the bone is not the chain. -> [Bone]"""
    pool = [b for b in arm.bones if b.use_deform] or list(arm.bones)
    names = {b.name for b in pool}
    memo = {}

    def goes_on(b, c):
        if (Vector(c.head_local) - Vector(b.tail_local)).length > 0.1 * max(c.length, b.length):
            return False
        d1, d2 = Vector(b.tail_local) - Vector(b.head_local), Vector(c.tail_local) - Vector(c.head_local)
        return d1.length < 1e-9 or d2.length < 1e-9 or d1.angle(d2, 0.0) <= CONTINUE_ANGLE

    def down(b):
        if b.name in memo:
            return memo[b.name]
        kids = [down(c) for c in b.children if c.name in names and goes_on(b, c)]
        tail = max(kids, key=lambda p: sum(x.length for x in p)) if kids else []
        memo[b.name] = [b] + tail
        return memo[b.name]

    def turn(b, c):
        d1, d2 = Vector(b.tail_local) - Vector(b.head_local), Vector(c.tail_local) - Vector(c.head_local)
        return d1.angle(d2, 0.0) if d1.length > 1e-9 and d2.length > 1e-9 else 0.0

    def follow(b):
        """the chain from b downwards; among several children, one that turns by more than SIDE_ANGLE and has less
        than SIDE_SHARE of the chain so far below it is a side branch (a feather), not the chain"""
        out, acc = [b], b.length
        while True:
            kids = [c for c in out[-1].children if c.name in names and goes_on(out[-1], c)]
            # a lone child is the chain (a short toe after a bent fetlock); among several, short ones that turn away
            # are side branches
            if len(kids) > 1:
                kids = [c for c in kids
                        if not (turn(out[-1], c) > SIDE_ANGLE and sum(x.length for x in down(c)) < SIDE_SHARE * acc)]
            if not kids:
                return out
            c = max(kids, key=lambda k: sum(x.length for x in down(k)))
            out.append(c)
            acc += c.length
    roots = [b for b in pool if b.parent is None or b.parent.name not in names]
    return max((follow(r) for r in roots), key=lambda p: sum(x.length for x in p)) if roots else []


# a joint that turns the chain by at least this much is a joint of the asset (a fetlock stays),
# a collinear one (a twist split) is not
STRONG_BEND = math.radians(10)


def reduce_joints(points, kind):
    """An arm or a leg is a root, its bends and a tip: from the chain's joints keep the start, the end and every joint
    that bends the chain by at least STRONG_BEND, so no middle joint (a fetlock) is dropped; when that leaves fewer
    than four (a straight chain, a twist split) the strongest bend and the joint nearest to the hand or foot
    proportion are added. Other kinds keep every joint. -> list of indexes into points"""
    n = len(points)
    if kind not in ("arm", "leg") or n <= 4:
        return list(range(n))
    arc = [0.0]
    for a, b in zip(points, points[1:]):
        arc.append(arc[-1] + (b - a).length)
    L = arc[-1]
    ang = {}
    for i in range(1, n - 1):
        a, b = (points[i] - points[i - 1]), (points[i + 1] - points[i])
        ang[i] = a.angle(b, 0.0) if a.length > 1e-9 and b.length > 1e-9 else 0.0
    keep = {0, n - 1} | {i for i, x in ang.items() if x >= STRONG_BEND}
    hand = FINDER_DEFAULTS[kind if kind == "leg" else "limb"]["hand_frac"]
    wrist = min(range(1, n - 1), key=lambda i: abs(arc[i] / L - (1.0 - hand)))
    keep.add(wrist)                                              # the wrist or ankle
    # no bend before it: the elbow or knee, from the strongest bend there, else from the proportion
    if not any(0 < i < wrist for i in keep):
        cand = [(x, i) for i, x in ang.items() if 0 < i < wrist]
        if cand and max(cand)[0] > math.radians(3):
            keep.add(max(cand)[1])
        elif wrist > 1:
            keep.add(min(range(1, wrist), key=lambda i: abs(arc[i] - 0.545 * arc[wrist])))
    return sorted(keep)


def guess_from_armature(src, name=None):
    """A first contract for an armature: the longest deform chain gives the joints (bound to the bone ends), named by
    kind and position; the kind from the bone names; the finder hints of that kind; proportions for a chain. Nothing
    is written to the armature. -> contract dict"""
    arm = src.data
    chain = longest_chain(arm)
    names = [b.name for b in arm.bones]
    kind = guess_kind(names)
    pts, ends = [], []
    if chain:
        pts.append(Vector(chain[0].head_local))
        ends.append((chain[0].name, "head"))
        for b in chain:
            pts.append(Vector(b.tail_local))
            ends.append((b.name, "tail"))
    keep = reduce_joints(pts, kind)
    nm = default_names(kind, len(keep))
    c = new_contract(name or (src.name if src is not None else "Asset"), kind)
    c["label"] = dict((k, l) for k, l, _d in KINDS).get(kind, "Asset") if name is None else name
    # what the first guess took the part for (the header says "Guess: chain" when it was not sure)
    c["guess"] = kind
    v = c["variants"][0]
    v["joints"] = [dict(id=nm[k], label=label_from_id(nm[k]), bone=ends[i][0], end=ends[i][1])
                   for k, i in enumerate(keep)]
    sel = [pts[i] for i in keep]
    length = sum((b - a).length for a, b in zip(sel, sel[1:])) if len(sel) > 1 else 0.7
    use = "trunk" if kind == "spine" else ("chain" if kind in ("tail", "chain", "other") else "limb")
    base = dict(FINDER_DEFAULTS["leg" if kind == "leg" else use])
    base["length"] = round(length, 4)
    if use == "chain" and len(sel) > 2:
        arc = [0.0]
        for a, b in zip(sel, sel[1:]):
            arc.append(arc[-1] + (b - a).length)
        base["proportions"] = [round(x / max(arc[-1], 1e-9), 5) for x in arc]
    v["finder"] = base
    c["sides"]["mode"] = "C" if kind in ("spine", "tail") else "LR"
    if kind in ("spine", "tail"):
        v["finder"]["side"] = "C"
    socket_kind = {"arm": "limb_root", "leg": "leg_root", "tail": "tail_root"}.get(kind, "other")
    c["plug"] = dict(joint=(v["joints"][0]["id"] if v["joints"] and kind != "spine" else ""),
                     accepts=[socket_kind] if kind != "spine" else [])
    right = sum(1 for n in names if re.search(r"[._\- ][Rr]$", n))
    left = sum(1 for n in names if re.search(r"[._\- ][Ll]$", n))
    c["sides"]["author"] = "R" if right > left else "L"
    return c


# --------------------------------------------------------------------------------------------- the asset's own armature
class open_source:
    """context manager: the armature object of an asset as a source for the armature builder. A local asset is the
    object itself; an asset in a library file is loaded (never linked into a scene) and removed again afterwards; the
    custom shapes it brought stay, because the built bones use them."""

    def __init__(self, defn):
        self.defn = defn
        self.obj = None
        self.loaded = False

    def __enter__(self):
        import bpy
        d = self.defn
        if d.get("path"):
            before = {o.name for o in bpy.data.objects}
            with bpy.data.libraries.load(d["path"], link=False) as (src, dst):
                if d["asset"] not in src.objects:
                    raise KeyError(rpt_("no object %r in %s") % (d["asset"], d["path"]))
                dst.objects = [d["asset"]]
            self.obj = dst.objects[0]
            self.loaded = True
            self._dedupe_shapes(before)
        else:
            self.obj = bpy.data.objects.get(d["asset"])
            if self.obj is None:
                raise KeyError(rpt_("the asset %r is not in this file any more") % d["asset"])
        if self.obj.type != 'ARMATURE':
            raise RuntimeError(rpt_("the asset %r is not an armature") % d["asset"])
        return self.obj

    def _dedupe_shapes(self, before):
        """A library read appends the asset's custom shape objects again (WGT-x, WGT-x.001 ...). The ones the file
        already had (`before`: object names) are used instead, and the fresh copies go away, so a second drop leaves
        no extra shape objects behind."""
        import bpy
        have = {o.name: o for o in bpy.data.objects if o.name in before and o.library is None}
        fresh = [o for o in bpy.data.objects if o.name not in before and o is not self.obj]
        for pb in self.obj.pose.bones:
            sh = pb.custom_shape
            if sh is None or sh not in fresh:
                continue
            base = re.sub(r"\.\d{3}$", "", sh.name)
            if base in have and have[base].type == sh.type:
                pb.custom_shape = have[base]
        for o in fresh:
            if o.type != 'ARMATURE' and o.users == 0:
                try:
                    bpy.data.objects.remove(o)
                except Exception:          # a leftover shape object is harmless, a failed drop is not
                    pass

    def __exit__(self, *a):
        import bpy
        if self.loaded and self.obj is not None:
            arm = self.obj.data
            try:
                bpy.data.objects.remove(self.obj)
                if arm.users == 0:
                    bpy.data.armatures.remove(arm)
            except Exception:          # leaving the block must not hide the builder's own error
                pass
        return False
