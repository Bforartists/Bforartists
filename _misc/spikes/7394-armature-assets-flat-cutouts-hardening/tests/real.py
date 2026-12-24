# SPDX-License-Identifier: GPL-2.0-or-later
"""Drops on the real cutout characters, one half of their SPLIT.json.   run_bfa.sh - tests/real.py <tag> <tune|holdout>    (add-on: RV_ADDON, else the work folder's)
Arm and leg drops at 30 / 50 / 70 % of each true segment, where one of the limb's own pieces (or a garment on it) is in front. Right = every true joint within 5 % of the
limb length, exactly the limb's pieces and garments (fingers count), and nothing left to answer. Then at most 2 corrections of an ideal user, chosen greedily: a click (a
piece in or out, one segment on, flip, place the asked joint) or one handle drag. Spine drops on the torso: right = a torso layer, every torso layer, hips / belt and head piece taken,
no limb piece, the line runs towards the head. Where a limb has no hand piece the truth has three joints: the wrist is not scored.
The front-most piece at a drop point is taken from the add-on's own reading of the pictures; everything scored comes from the truth file."""
import sys, os, json, traceback
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from flib import *

register()
TAG, HALF = ARGS[0], ARGS[1]
ROOT = os.path.join(os.path.dirname(os.path.dirname(HERE)), "shared_input", "cc0_cutouts")
SPLIT = json.load(open(os.path.join(ROOT, "SPLIT.json")))
N = Vector((0.0, -1.0, 0.0))
TORSO = ("torso", "shirt", "chest", "trunk", "body")
TRUNK = ("hips", "pelvis", "belt", "waist", "belly")          # further pieces of the trunk: a spine has to take them too
HEADISH = ("head", "neck", "hair", "ear", "eye", "pupil", "mouth", "nose", "brow", "jaw", "horn", "hat", "helmet", "face", "tooth", "teeth", "tongue", "beard", "crest", "skull")


def norm(i):
    return i.split("#")[0]


def side_of_name(n):
    return n[-2:] if n[-2:] in (".L", ".R") else ""


def garments(limb, others, limbs):
    """(pieces that must come with the limb besides its own, pieces that may)"""
    kind, side = limb[:3], side_of_name(limb)
    need, may = set(), set()
    listed = {p for v in limbs.values() for p in v["pieces"]}
    for n in others:
        if side_of_name(n) != side or n in listed:
            continue
        if kind == "arm" and n.startswith(("sleeve", "finger", "thumb", "cuff", "glove", "claw")):
            need.add(n)
        elif kind == "leg" and n.startswith(("thigh", "shin", "knee", "boot", "shoe", "toe", "claw")):
            need.add(n)
        elif (kind == "arm" and n.startswith("shoulder")) or (kind == "leg" and n.startswith(("hip", "ankle"))):
            may.add(n)
    return need, may


def bad_joints(pts, truth):
    """shares of the limb length, one per true joint"""
    t = [Vector(v["co"]) for v in truth.values()]
    L = sum((b - a).length for a, b in zip(t, t[1:]))
    if len(t) == 2 and len(pts) > 2:          # a stub with no joints in the truth: its root and tip
        pts = [pts[0], pts[-1]]
    if len(pts) != len(t):
        pts = [pts[0], pts[1], pts[-1]] if len(t) == 3 and len(pts) == 4 else pts
    if len(pts) != len(t):
        return [9.0] * len(t)
    out = []
    for a, p in zip(t, pts):
        d = Vector(p) - a
        out.append((d - N * d.dot(N)).length / L)
    return out


def truth_point(truth, names, k):
    """where the true joint of the model's index k is"""
    t = [Vector(v["co"]) for v in truth.values()]
    if len(t) == len(names):
        return t[k]
    if len(t) == 2:
        return t[0].lerp(t[1], k / (len(names) - 1))
    return [t[0], t[1], t[1].lerp(t[2], 0.8), t[2]][k]


def judge(m, drags, truth, need, may):
    pts = list(FU.world_joints(m))
    for k in drags:
        if k < len(pts):
            pts[k] = truth_point(truth, m["names"], k)
    ask = [k for k in m["ask"] if k not in drags]
    got = {norm(i) for i in m["chosen"]}
    e = bad_joints(pts, truth) if pts else [9.0] * len(truth)
    return e, ask, sorted(got - need - may), sorted(need - got)


def score(*a):
    e, ask, extra, missing = judge(*a)
    return (sum(v > .05 for v in e) + len(ask) + len(extra) + len(missing), round(max(e), 4))


def do(m, drags, op, truth):
    if op[0] == "drag":
        drags.add(op[1])
    elif op[0] == "place":
        FC.click_joint(m, op[1], m["F"].q_of(truth_point(truth, m["names"], op[1])))
    elif op[0] == "flip":
        m["flip"] = not m["flip"]
        m["clicked"] = {}
        drags.clear()
        FC.recompute(m)
    else:
        dict(toggle=FC.toggle, shift=FC.shift)[op[0]](m, op[1])


def ideal(m, truth, need, may):
    used, drags = [], set()
    for _ in range(2):
        now = score(m, drags, truth, need, may)
        if now[0] == 0:
            break
        keep, kd = FC.copy_of(m), set(drags)
        ask = [k for k in m["ask"] if k not in drags]
        ops = [("place", ask[0])] if ask else []
        ops += [("toggle", i) for i in m["comp"]] + [("shift", i) for i in m["chosen"]] + [("flip",)]
        if m["joints"] and not any(u[0] == "drag" for u in used):
            ops += [("drag", k) for k in range(len(m["names"]))]
        best = None
        for op in ops:
            do(m, drags, op, truth)
            s = score(m, drags, truth, need, may)
            if s < (best[0] if best else now):
                best = (s, op)
            FC.set_from(m, keep)
            drags.clear(); drags.update(kd)
        if best is None:
            break
        do(m, drags, best[1], truth)
        used.append(best[1])
    return used, bool(m["joints"]) and score(m, drags, truth, need, may)[0] == 0


def front_at(p):
    dg = bpy.context.evaluated_depsgraph_get()
    F = flat.scene_of(dg, bpy.context.scene, N)
    q = F.pick_all(p + N * 20.0, -N)
    return norm(q[0][1].id) if q else None


def drop_at(kind, p):
    part = dict(arm="Part Arm", leg="Part Leg", spine="Part Spine")[kind]
    return state(defn(part), kind, p + N * 20.0, -N)


def limb_rows(case, T):
    rows = []
    for limb, spec in T["limbs"].items():
        kind = "leg" if limb.startswith("leg") else "arm"
        truth = spec["joints"]
        more, may = garments(limb, T["other_pieces"], T["limbs"])
        need = set(spec["pieces"]) | more
        J = [Vector(v["co"]) for v in truth.values()]
        sure = [v["certain"] for v in truth.values()]
        for si, (a, b) in enumerate(zip(J, J[1:])):
            for f in (.3, .5, .7):
                p = a.lerp(b, f)
                if front_at(p) not in need:
                    continue
                r = dict(case=case, limb=limb, kind=kind, seg=si, f=f)
                rows.append(r)
                try:
                    st = drop_at(kind, p)
                    m = st.get("flat")
                    if m is None:
                        r.update(result="refused", reason=str(st.get("flat_refused") or st.get("reason")), good=False, good2=False)
                        continue
                    e, ask, extra, missing = judge(m, set(), truth, need, may)
                    r.update(result="ask" if ask else "ok", joints_good=not ask and max(e) <= .05, pieces_good=not extra and not missing,
                             sure_joints_good=not ask and all(v <= .05 for v, s in zip(e, sure) if s), worst=round(max(e) * 100, 1),
                             bad=[i for i, v in enumerate(e) if v > .05], extra=extra, missing=missing, unsure=sum(not s for s in sure), joints=len(sure))
                    r["good"] = r["joints_good"] and r["pieces_good"]
                    used, good2 = ideal(m, truth, need, may)
                    r.update(good2=good2 or r["good"], used=[str(u[0]) for u in used])
                except Exception as ex:
                    r.update(result="exception", reason=repr(ex), good=False, good2=False)
                    traceback.print_exc()
    return rows


def spine_rows(case, T):
    rows = []
    listed = {p for v in T["limbs"].values() for p in v["pieces"]}
    torso = [n for n in T["other_pieces"] if n.startswith(TORSO)]
    head = [n for n in T["other_pieces"] if n.startswith(HEADISH)]
    limbs = set(listed)
    for limb, spec in T["limbs"].items():
        limbs |= garments(limb, T["other_pieces"], T["limbs"])[0]
    trunk = [n for n in T["other_pieces"] if n.startswith(TRUNK)]
    main = next((n for n in torso if n in ("torso", "chest", "body")), torso[0] if torso else None)
    if main is None:
        return rows
    ob = bpy.data.objects[main]
    box = [ob.matrix_world @ Vector(c) for c in ob.bound_box]
    lo = Vector((min(v.x for v in box), 0, min(v.z for v in box)))
    hi = Vector((max(v.x for v in box), 0, max(v.z for v in box)))
    heads = [bpy.data.objects[n] for n in head if n in bpy.data.objects]
    hc = sum((o.matrix_world @ Vector(c) for o in heads for c in o.bound_box), Vector()) / max(1, 8 * len(heads))
    for fx in (.35, .5):
        for fz in (.3, .5, .7):
            p = Vector((lo.x + (hi.x - lo.x) * fx, 0.0, lo.z + (hi.z - lo.z) * fz))
            if front_at(p) not in torso:
                continue
            r = dict(case=case, kind="spine", fx=fx, fz=fz)
            rows.append(r)
            try:
                st = drop_at("spine", p)
                m = st.get("flat")
                if m is None:
                    r.update(result="refused", reason=str(st.get("flat_refused") or st.get("reason")), good=False, good2=False)
                    continue
                taken = {norm(i) for i in m["chosen"]}
                missing = sorted((set(head) | set(torso) | set(trunk)) - taken)
                extra = sorted(taken & limbs)
                J = list(FU.world_joints(m))
                axis_ok = not heads or (J[-1] - hc).to_2d().length >= 0 and Vector((J[-1].x - hc.x, J[-1].z - hc.z)).length < Vector((J[0].x - hc.x, J[0].z - hc.z)).length
                right = norm(m.get("torso", "")) in torso
                good = right and axis_ok and not missing and not extra
                r.update(result="ok", good=good, good2=right and axis_ok and len(missing) + len(extra) <= 2, missing=missing, extra=extra, axis=bool(axis_ok))
            except Exception as ex:
                r.update(result="exception", reason=repr(ex), good=False, good2=False)
                traceback.print_exc()
    return rows


def count(rows):
    return dict(n=len(rows), good=sum(r["good"] for r in rows), after2=sum(r["good2"] for r in rows), ask=sum(r["result"] == "ask" for r in rows),
                refused=sum(r["result"] in ("refused", "exception") for r in rows), silent=sum(r["result"] == "ok" and not r["good"] for r in rows),
                joints=sum(r.get("joints_good", r["good"]) for r in rows), pieces=sum(r.get("pieces_good", r["good"]) for r in rows),
                sure_joints=sum(r.get("sure_joints_good", r["good"]) for r in rows))


rows = []
for case in SPLIT[HALF]:
    open_blend(os.path.join(ROOT, "characters", case, case + ".blend"))
    T = json.load(open(os.path.join(ROOT, "characters", case, case + ".json")))
    q = limb_rows(case, T) + spine_rows(case, T)
    rows += q
    for kind in ("arm", "leg", "spine"):
        k = [r for r in q if r["kind"] == kind]
        print("RES %-16s %-5s %s extra %s missing %s %s" % (case, kind, count(k), sorted({x for r in k for x in r.get("extra", ())})[:8],
              sorted({x for r in k for x in r.get("missing", ())})[:8], sorted({r["reason"][:50] for r in k if "reason" in r}) or ""), flush=True)
os.makedirs(os.path.join(os.path.dirname(HERE), "results"), exist_ok=True)
json.dump(rows, open(os.path.join(os.path.dirname(HERE), "results", "real_%s_%s.json" % (HALF, TAG)), "w"), indent=1, default=str)
for kind in ("arm", "leg", "spine", None):
    k = [r for r in rows if kind is None or r["kind"] == kind]
    print("RES TOTAL", HALF, TAG, kind or "all", count(k))
