# SPDX-License-Identifier: GPL-2.0-or-later
"""F1 and F2: the drop on every character, straight and after at most 2 clicks of a scripted ideal user (the click that helps the most).
-- <set: simple|hard|new> [case ...]  -> results/f_<set>.json
simple: the study's drop points (middle of each segment, also 2 cm aside). hard and new: 30, 50, 70 % of each segment (also 2 cm aside), points covered by something else left out.
Feet: drops on the foot piece (Leg)."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from flib import *
register()
SET = ARGS[0]
SIMPLE = ["flat_image", "flat_image_bent", "flat_image_onepiece", "flat_image_margin", "flat_image_across", "flat_image_gap", "flat_mesh", "flat_mesh_bent", "flat_mesh_onepiece"]
HARD = ["base", "square", "irregular", "pivot_shoulder", "pivot_wrist", "pivot_both", "overlap_much", "overlap_barely", "alpha_soft", "alpha_texture", "alpha_wash", "alpha_stray",
        "plane_scaled", "plane_rotated", "plane_empties", "side_view", "side_straight", "tilt_z20", "tilt_x30", "ground_xy", "side_yz", "size_017", "size_005", "size_17", "size_170", "backdrop", "sleeve",
        "rigged", "stout", "image_hard", "image_harder"]
if SET == "new":
    NEW = json.load(open(os.path.join(W, "blend", "new", "cases.json")))
CASES = ARGS[1:] or (SIMPLE if SET == "simple" else HARD if SET == "hard" else list(NEW))
SEG = dict(arm=("shoulder", "elbow", "wrist", "hand_tip"), leg=("hip", "knee", "ankle", "toe_tip"))
PIECE = dict(arm=("upper_arm", "forearm", "hand", "sleeve", "cuff", "glove", "arm"), leg=("thigh", "shin", "foot", "shoe", "leg"))


def covered_by_other(p, T, limb, n):
    """is the thing seen at p a part of another limb or of the body (the artist would not drop there)"""
    kind, _, sd = limb.partition(".")
    o, d = ray(p, n, T)
    dg = bpy.context.evaluated_depsgraph_get()
    from bfa_rigging import placement
    nn = flat.normal_for(dg, placement.all_hits(dg, o, d, 1e5), d)
    if nn is None:
        return True
    F = flat.scene_of(dg, bpy.context.scene, nn)
    picks = F.pick_all(o, d)
    if not picks:
        return True
    name = picks[0][1].obj
    if picks[0][1].part is not None:
        return False          # one mesh: no names to tell
    base, _, s = name.rpartition(".") if "." in name else (name, "", "")
    if not base:
        return False          # one mesh: no names to tell
    return not (s == sd and base.split(".")[0] in PIECE[kind]) if s in ("L", "R", "FL", "FR", "HL", "HR") else base in ("torso", "head", "bg", "body", "Body")


def drops(T, limb, folder, case):
    kind = limb[:3]
    names = [k for k in T["joints"][limb]]
    n = Vector(T["normal"])
    up = Vector(T.get("up", (0, 0, 1)))
    side = up.cross(n).normalized()
    out = []
    for si, (a, b) in enumerate(zip(names, names[1:])):
        if SET == "simple":
            if kind == "leg" and si == 2:
                fr = (0.5,)
            else:
                fr = (0.5,)
        else:
            fr = (0.3, 0.5, 0.7)
        for f in fr:
            p = Vector(T["joints"][limb][a]).lerp(Vector(T["joints"][limb][b]), f)
            for j, off in enumerate((Vector(), side * 0.02 * T["size"], up * -0.02 * T["size"])):
                if SET != "simple" and j == 2:
                    continue
                out.append(dict(seg=si, f=f, aside=j, p=p + off))
    return out


def score(m, T, limb):
    pend = len(m["ask"])
    if not m["joints"] or not m["chosen"]:
        return (1e9,)
    e = errors_of(model_points(m), T, limb)
    w = max(e.values())
    L = limb_len(T, limb) / T["size"] * 1000
    return (sum(1 for v in e.values() if v > 0.05 * L) + pend, w)


def ideal(m, T, limb, clicks=2):
    """-> (number of clicks used, list of words)"""
    used = []
    for _ in range(clicks):
        now = score(m, T, limb)
        if now[0] == 0:
            break
        best = None
        state0 = FC.copy_of(m)
        options = []
        F = m["F"]
        if m["ask"]:
            tr = list(T["joints"][limb].values())
            options.append(("place", m["ask"][0], F.q_of(tr[m["ask"][0]])))
        options += [("toggle", i) for i in m["comp"]] + [("shift", i) for i in m["chosen"]] + [("flip",)]
        for op in options:
            apply_op(m, op)
            s = score(m, T, limb)
            if s < (best[0] if best else now) and s[1] <= now[1] * 1.02:       # an artist does not take a click that puts a joint further off
                best = (s, op)
            FC.set_from(m, state0)
        if best is None:
            break
        apply_op(m, best[1])
        used.append(best[1][0] + " " + str(best[1][1] if len(best[1]) > 1 else ""))
    return used


def apply_op(m, op):
    if op[0] == "place":
        FC.click_joint(m, op[1], op[2])
    elif op[0] == "toggle":
        FC.toggle(m, op[1])
    elif op[0] == "shift":
        FC.shift(m, op[1])
    else:
        m["flip"] = not m["flip"]
        m["clicked"] = {}
        FC.recompute(m)


rows = []
for case in CASES:
    folder = SET
    if SET == "new":
        T = open_case("new", case)
    else:
        T = open_case(folder, case)
    D = dict(arm=defn("Part Arm"), leg=defn("Part Leg"))
    n = T["normal"]
    limbs = [l for l in ("arm.L", "arm.R", "leg.L", "leg.R") if l in T["joints"]]
    for limb in T["joints"]:
        kind = limb[:3]
        if kind not in D:
            continue
        for dr in drops(T, limb, folder, case):
            if SET != "simple" and covered_by_other(dr["p"], T, limb, n):
                continue
            r = dict(case=case, limb=limb, seg=dr["seg"], f=dr["f"], aside=dr["aside"], foot=kind == "leg" and dr["seg"] == 2)
            o, d = ray(dr["p"], n, T)
            t0 = time.perf_counter()
            try:
                st = state(D[kind], kind, o, d)
                r["ms"] = round((time.perf_counter() - t0) * 1000, 1)
                L = limb_len(T, limb) / T["size"] * 1000
                r["L"] = round(L)
                m = st.get("flat")
                if m is None:
                    r.update(result="refused" if st.get("flat_refused") else "3d", reason=st.get("flat_refused") or st.get("reason"))
                else:
                    e = errors_of(model_points(m), T, limb)
                    r.update(err={k: round(v, 1) for k, v in e.items()}, ask=list(m["ask"]), chosen=list(m["chosen"]))
                    r["good0"] = not m["ask"] and max(e.values()) <= 0.05 * L
                    r["worst0"] = round(max(e.values()), 1)
                    used = ideal(m, T, limb)
                    e2 = errors_of(model_points(m), T, limb)
                    r.update(clicks=used, worst2=round(max(e2.values()), 1), good2=not m["ask"] and max(e2.values()) <= 0.05 * L, result="ask" if r["ask"] else "built",
                             after=list(m["chosen"]), err2={k: round(v, 1) for k, v in e2.items()})
            except Exception as ex:
                r.update(result="exception", reason=repr(ex), trace=traceback.format_exc())
            rows.append(r)
    q = [r for r in rows if r["case"] == case]
    for kind in ("arm", "leg"):
        s = [r for r in q if r["limb"].startswith(kind)]
        if not s:
            continue
        flatq = [r for r in s if "worst2" in r]
        other = sorted({"%s: %s" % (r["result"], (r.get("reason") or "")[:60]) for r in s if "worst2" not in r})
        print("RES %-20s %s drops %2d good %2d after %2d ask %2d refused %2d worst %s -> %s %s" % (case, kind, len(s), sum(r.get("good0", 0) for r in s), sum(r.get("good2", 0) for r in s),
              sum(r["result"] == "ask" for r in s), sum(r["result"] == "refused" for r in s), max((r["worst0"] for r in flatq), default=None),
              max((r["worst2"] for r in flatq), default=None), other), flush=True)
    for r in q:
        if r["result"] == "exception":
            print(r["trace"]); break
dump("f_%s%s.json" % (SET, "_part" if ARGS[1:] else ""), rows)
