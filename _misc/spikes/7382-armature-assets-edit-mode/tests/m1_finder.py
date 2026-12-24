# SPDX-License-Identifier: GPL-2.0-or-later
"""M1: the view-independent limb finder against the Rigify reference joints. Headless.
 -- <subject light|heavy|female|male> [persp|ortho]
For each of 8 views, each side and 3 cursor aims (shoulder, upper arm, forearm): the cursor ray goes through the reference point, its first
hit on the body seeds the finder (cold: the thickness cache is cleared before every drop). Reports joint errors (mm) against the
reference, wrong-limb counts (shoulder more than 150 mm off the intended shoulder), time, and the spread across views."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tcommon import *
import bfa_rigging
from bfa_rigging import limb, placement

subject = args()[0]
mode = args()[1] if len(args()) > 1 else "persp"
if len(args()) > 2:
    limb.ROOT_MODE = args[2] if False else args()[2]
S = SUBJECTS[subject]
bpy.ops.wm.open_mainfile(filepath=os.path.join(W, "blend", S["blend"]))
body = bpy.data.objects[S["obj"]]
dg = bpy.context.evaluated_depsgraph_get()
R = refs(subject, body)
t0 = time.perf_counter()
PROXY = os.environ.get("BFA_PROXY", "auto")      # round 4: never | auto | always
cache = limb.LimbCache(dg, body, proxy=PROXY)
cache_ms = (time.perf_counter() - t0) * 1000
def _seg(p, a, b):
    ab = b - a
    t = max(0.0, min(1.0, (p - a).dot(ab) / ab.length_squared))
    return (p - (a + ab * t)).length


VIEWS = ["front", "back", "left_side", "top", "three_q_fl", "three_q_fr", "low_front_up", "three_q_bl"]
focus = body.matrix_world @ Vector((0, 0, 0.9))
res = dict(subject=subject, mode=mode, proxy_mode=PROXY, is_proxy=cache.is_proxy, proxy_info=cache.proxy_info, verts=len(body.data.vertices), cache_ms=round(cache_ms, 1), drops=[])
for side in "LR":
    J = R[side]
    aims = dict(shoulder=J["shoulder"], upper_arm=(J["shoulder"] + J["elbow"]) / 2, forearm=(J["elbow"] + J["wrist"]) / 2, hand=(J["wrist"] + J["hand_tip"]) / 2 if "hand_tip" in J else None, thigh=(J["hip"] + J["knee"]) / 2 if "hip" in J and "knee" in J else None)
    aims = {k: v for k, v in aims.items() if v is not None}
    for vname in VIEWS:
        view = HV.MatView(vname, focus, mode == "persp")
        for aim, pt in aims.items():
            xy = view.project(pt)
            if xy is None:
                continue
            o, d = view.ray_at(xy)
            hits = [h for h in placement.all_hits(dg, o, d, 1e3) if h["obj"] == body or (h["obj"] and h["obj"].name == body.name)]
            rec = dict(side=side, view=vname, aim=aim)
            if not hits:
                rec.update(found=False, reason="the ray misses the body")
                res["drops"].append(rec); continue
            h = hits[0]
            segs = [(J["hip"], J["knee"])] if aim == "thigh" else [(J["shoulder"], J["elbow"]), (J["elbow"], J["wrist"])] + ([(J["wrist"], J["hand_tip"])] if "hand_tip" in J else [])
            rec["hit_to_aim_mm"] = round(min(_seg(h["location"], a_, b_) for a_, b_ in segs) * 1000, 1)
            cache.reset()
            cache.patch_cache = {}
            r = limb.find_limb(cache, h["face"], h["location"], part="arm")
            rec.update(found=r["ok"], reason=r["reason"], ms=round(r["ms"], 1), casts=r["casts"], patch=r.get("patch_verts"), hinted=r.get("hinted"), root=r.get("root_end"))
            if r["ok"]:
                jn = {n: p for n, p, _s in r["joints"]}
                if aim == "thigh":      # the arm part on a leg: root against the hip, elbow against the knee
                    err = {"shoulder": round((jn["shoulder"] - J["hip"]).length * 1000, 1), "elbow": round((jn["elbow"] - J["knee"]).length * 1000, 1), "wrist": 0.0}
                else:
                    err = {k: round((jn[k] - J[k]).length * 1000, 1) for k in ("shoulder", "elbow", "wrist")}
                # which limb was found: nearest reference shoulder of the four limbs' joints (own side, other side)
                other = R["R" if side == "L" else "L"]
                axr = (J["wrist"] - J["shoulder"]).normalized() if aim != "thigh" else (J["knee"] - J["hip"]).normalized()
                rec.update(root_along_mm=round((jn["shoulder"] - J["shoulder"]).dot(axr) * 1000, 1), root_radius_mm=round(r["radii"][0] * 1000, 1),
                           root_off_axis_mm=round(((jn["shoulder"] - J["shoulder"]) - axr * (jn["shoulder"] - J["shoulder"]).dot(axr)).length * 1000, 1))
                rec.update(err=err, wrong_limb=err["shoulder"] > 150.0, other_side_shoulder_mm=round((jn["shoulder"] - other["shoulder"]).length * 1000, 1),
                           length_mm=round(r["length"] * 1000, 1),
                           points=[list(p) for p in r["points"][::max(1, len(r["points"]) // 12)]], joints={k: list(v) for k, v in jn.items()})
            res["drops"].append(rec)
D = res["drops"]
found = [x for x in D if x.get("found")]
on_limb = [x for x in D if x.get("hit_to_aim_mm", 1e9) <= (110.0 if x["aim"] == "thigh" else 60.0)]            # the cursor really is on the intended spot (side views hit the other arm or the torso first)
f_on = [x for x in on_limb if x.get("found")]
def stats(xs):
    return dict(n=len(xs), found=sum(1 for x in xs if x.get("found")), wrong_limb=sum(1 for x in xs if x.get("wrong_limb")),
                shoulder_med=med([x["err"]["shoulder"] for x in xs if "err" in x]), elbow_med=med([x["err"]["elbow"] for x in xs if "err" in x]),
                wrist_med=med([x["err"]["wrist"] for x in xs if "err" in x]),
                elbow_max=max([x["err"]["elbow"] for x in xs if "err" in x] or [0]), ms_med=med([x["ms"] for x in xs if "ms" in x]), ms_max=max([x["ms"] for x in xs if "ms" in x] or [0]))
res["summary_all"] = stats(D)
res["summary_cursor_on_limb"] = stats(on_limb)
res["by_aim"] = {a: stats([x for x in on_limb if x["aim"] == a]) for a in ("shoulder", "upper_arm", "forearm", "hand", "thigh")}
res["by_view"] = {v: stats([x for x in on_limb if x["view"] == v]) for v in VIEWS}
# spread across views: for each side and aim, the largest distance between any two views' joints (same limb, different surface points)
spread = {}
for side in "LR":
    for aim in ("shoulder", "upper_arm", "forearm", "hand"):
        rs = [x for x in on_limb if x["side"] == side and x["aim"] == aim and x.get("found") and not x.get("wrong_limb")]
        for k in ("shoulder", "elbow", "wrist"):
            ps = [Vector(x["joints"][k]) for x in rs]
            if len(ps) > 1:
                spread["%s_%s_%s" % (side, aim, k)] = round(max((a - b).length for a in ps for b in ps) * 1000, 1)
res["spread_mm"] = spread
# same surface point from 8 views: the seed is the face, not the view, so the answer is identical (a determinism check of the claim "does not depend on the view")
same = {}
for side in "LR":
    pt = (R[side]["shoulder"] + R[side]["elbow"]) / 2
    xy = HV.MatView("front", focus, True).project(pt)
    o, d = HV.MatView("front", focus, True).ray_at(xy)
    h = [h for h in placement.all_hits(dg, o, d, 1e3) if h["obj"].name == body.name][0]
    outs = []
    for vname in VIEWS:       # the view only decides which pixel; here every view uses the same face
        cache.reset()
        r = limb.find_limb(cache, h["face"], h["location"], part="arm")
        outs.append([list(p) for _n, p, _s in r["joints"]] if r["ok"] else None)
    ok = [o_ for o_ in outs if o_]
    same[side] = dict(found=len(ok), spread_mm=round(max((Vector(a) - Vector(b)).length for oa in ok for ob in ok for a, b in zip(oa, ob)) * 1000, 4) if ok else None)
res["same_point_8_views"] = same
write_json("m1_%s_%s%s.json" % (subject, mode, "" if PROXY == "auto" else "_" + PROXY), res)
print("M1", subject, mode, "cache_ms", res["cache_ms"], json.dumps(res["summary_all"]), "\nON LIMB", json.dumps(res["summary_cursor_on_limb"]))
print("BY_AIM", json.dumps(res["by_aim"])); print("BY_VIEW", json.dumps({v: (s["found"], s["n"], s["wrong_limb"], s["elbow_med"]) for v, s in res["by_view"].items()}))
print("SAME", json.dumps(same))
