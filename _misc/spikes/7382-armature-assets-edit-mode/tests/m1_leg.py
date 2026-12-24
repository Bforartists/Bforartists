# SPDX-License-Identifier: GPL-2.0-or-later
"""M1 for the leg part: the finder with the leg's own limits against the Rigify reference (hip, knee, ankle, toe tip), 8 views, both legs,
aims thigh / shin / foot. Headless. -- <subject light|heavy|female|male> [persp|ortho]   (env BFA_PROXY: never | auto | always)"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tcommon import *
import bfa_rigging
from bfa_rigging import limb, placement, drop
subject = args()[0]; mode = args()[1] if len(args()) > 1 else "persp"
S = SUBJECTS[subject]
bpy.ops.wm.open_mainfile(filepath=os.path.join(W, "blend", S["blend"]))
body = bpy.data.objects[S["obj"]]
dg = bpy.context.evaluated_depsgraph_get()
RF = {"light": "biped_light", "heavy": "biped_heavy", "female": "body_female_stylized", "male": "body_male_stylized"}[subject]
RR = json.load(open(os.path.join(W, "results", "ref_rigify_%s.json" % RF)))
OFF = Vector(RR["DEF-upper_arm.L"]["head"]) - refs(subject, body)["L"]["shoulder"]        # the rig file keeps the rig a few metres away from the mesh file's frame: take the arm reference as the anchor
def ref(side):
    g = lambda n, k="head": Vector(RR[n + "." + side][k]) - OFF
    return dict(hip=g("DEF-thigh"), knee=g("DEF-shin"), ankle=g("DEF-foot"), toe_tip=g("DEF-toe", "tail"))
PROXY = os.environ.get("BFA_PROXY", "auto")
cache = limb.LimbCache(dg, body, proxy=PROXY)
TRUNK = os.environ.get("BFA_LEG_TRUNK") == "1"          # the spine is known: the legs start below the crotch it found (zmax), as in the flow
ZMAX = None
XC = None
if TRUNK:
    c_ = (ref("L")["hip"] + ref("L")["hip"]) / 2 + Vector((0, 0, 0.35))
    o_, d_ = Vector((c_.x, c_.y - 3, c_.z)), Vector((0, 1, 0))
    h_ = [h for h in placement.all_hits(dg, o_, d_, 10.0) if h["obj"] == body][0]
    tr_ = limb.find_trunk(cache, h_["face"], h_["location"])
    ZMAX = tr_["zc"] + 0.03 / cache.scale if tr_["ok"] else None
    XC = tr_.get("xc")
    print("TRUNK zc", tr_.get("zc"), "ok", tr_["ok"], tr_["reason"])
def _seg(p, a, b):
    ab = b - a; t = max(0.0, min(1.0, (p - a).dot(ab) / ab.length_squared)); return (p - (a + ab * t)).length
VIEWS = ["front", "back", "left_side", "top", "three_q_fl", "three_q_fr", "low_front_up", "three_q_bl"]
focus = body.matrix_world @ Vector((0, 0, 0.9))
res = dict(subject=subject, mode=mode, trunk_known=TRUNK, zmax=ZMAX, is_proxy=cache.is_proxy, verts=len(body.data.vertices), drops=[])
for side in "LR":
    J = ref(side)
    aims = dict(thigh=(J["hip"] + J["knee"]) / 2, shin=(J["knee"] + J["ankle"]) / 2, foot=(J["ankle"] + J["toe_tip"]) / 2)
    for vname in VIEWS:
        view = HV.MatView(vname, focus, mode == "persp")
        for aim, pt in aims.items():
            xy = view.project(pt)
            if xy is None:
                continue
            o, d = view.ray_at(xy)
            hits = [h for h in placement.all_hits(dg, o, d, 1e3) if h["obj"] == body]
            rec = dict(side=side, view=vname, aim=aim)
            if not hits:
                rec.update(found=False, reason="misses"); res["drops"].append(rec); continue
            h = hits[0]
            rec["hit_to_aim_mm"] = round(min(_seg(h["location"], a_, b_) for a_, b_ in [(J["hip"], J["knee"]), (J["knee"], J["ankle"]), (J["ankle"], J["toe_tip"])]) * 1000, 1)
            cache.reset()
            lp = cache.M.inverted() @ h["location"]
            xl = (XC, 1.0 if lp.x >= XC else -1.0) if XC is not None else drop.leg_side_limit(cache, None, lp)          # review round 4: a leg stays on its side of the midline
            r = limb.find_limb(cache, h["face"], h["location"], part="leg", zmax=ZMAX, xlim=xl)
            rec.update(found=r["ok"], reason=r["reason"], ms=round(r["ms"], 1), patch=r.get("patch_verts"), length=round(r.get("length", 0), 3))
            if r["ok"]:
                jn = {n: p for n, p, _s in r["joints"]}
                err = {k: round((jn[k] - J[k]).length * 1000, 1) for k in ("hip", "knee", "ankle", "toe_tip")}
                other = ref("R" if side == "L" else "L")
                rec.update(err=err, wrong_limb=err["hip"] > 150.0, other_hip_mm=round((jn["hip"] - other["hip"]).length * 1000, 1), hinted=r.get("hinted"), root=r.get("root_end"))
            res["drops"].append(rec)
D = res["drops"]
on = [x for x in D if x.get("hit_to_aim_mm", 1e9) <= 130.0]
def st(xs):
    return dict(n=len(xs), found=sum(1 for x in xs if x.get("found")), wrong=sum(1 for x in xs if x.get("wrong_limb")),
                hip=med([x["err"]["hip"] for x in xs if "err" in x]), knee=med([x["err"]["knee"] for x in xs if "err" in x]),
                ankle=med([x["err"]["ankle"] for x in xs if "err" in x]), toe=med([x["err"]["toe_tip"] for x in xs if "err" in x]), ms=med([x["ms"] for x in xs if "ms" in x]))
res["all"] = st(D); res["cursor_on_limb"] = st(on)
res["by_aim"] = {a: st([x for x in on if x["aim"] == a]) for a in ("thigh", "shin", "foot")}
reasons = {}
for x in on:
    if not x.get("found"): reasons[x["reason"][:60]] = reasons.get(x["reason"][:60], 0) + 1
res["refusals_on_limb"] = reasons
write_json("m1_leg_%s_%s%s%s.json" % (subject, mode, "" if PROXY == "auto" else "_" + PROXY, "_trunk" if TRUNK else ""), res)
print("LEG", subject, json.dumps(res["all"]), "\nON", json.dumps(res["cursor_on_limb"]), "\nAIM", json.dumps(res["by_aim"]), "\nREFUSED", json.dumps(reasons))
