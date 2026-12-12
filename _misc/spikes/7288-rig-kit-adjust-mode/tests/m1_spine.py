# SPDX-License-Identifier: GPL-2.0-or-later
"""M1 for the spine part: the trunk finder against the Rigify reference (pelvis, neck base, shoulders, hips), 8 views, cursor on the chest, belly and back.
Headless. -- <subject light|heavy|female|male> [persp|ortho]   (env BFA_PROXY, BFA_SPINE = "radius_min,radius_max,jump,jump_down,step")"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tcommon import *
import bfa_rigging
from bfa_rigging import limb, placement
subject = args()[0]; mode = args()[1] if len(args()) > 1 else "persp"
S = SUBJECTS[subject]
bpy.ops.wm.open_mainfile(filepath=os.path.join(W, "blend", S["blend"]))
body = bpy.data.objects[S["obj"]]
dg = bpy.context.evaluated_depsgraph_get()
RF = {"light": "biped_light", "heavy": "biped_heavy", "female": "body_female_stylized", "male": "body_male_stylized"}[subject]
RR = json.load(open(os.path.join(W, "results", "ref_rigify_%s.json" % RF)))
OFF = Vector(RR["DEF-upper_arm.L"]["head"]) - refs(subject, body)["L"]["shoulder"]
g = lambda n, k="head": Vector(RR[n][k]) - OFF
REF = dict(pelvis=g("DEF-spine"), neck=g("DEF-spine.004"), shoulder_L=g("DEF-upper_arm.L"), shoulder_R=g("DEF-upper_arm.R"), hip_L=g("DEF-thigh.L"), hip_R=g("DEF-thigh.R"))
fsp = dict(limb.SPINE)
if os.environ.get("BFA_SPINE"):
    a = [float(x) for x in os.environ["BFA_SPINE"].split(",")]
    fsp.update(radius_min=a[0], radius_max=a[1], jump=a[2], jump_down=a[3], step_limit=a[4])
PROXY = os.environ.get("BFA_PROXY", "auto")
cache = limb.LimbCache(dg, body, proxy=PROXY)
VIEWS = ["front", "back", "three_q_fl", "three_q_fr", "three_q_bl", "low_front_up"]
focus = body.matrix_world @ Vector((0, 0, 0.9))
pel, neck = REF["pelvis"], REF["neck"]
aims = dict(chest=pel * 0.35 + neck * 0.65, belly=pel * 0.7 + neck * 0.3)
res = dict(subject=subject, mode=mode, is_proxy=cache.is_proxy, drops=[])
for vname in VIEWS:
    view = HV.MatView(vname, focus, mode == "persp")
    for aim, pt in aims.items():
        xy = view.project(pt)
        if xy is None: continue
        o, d = view.ray_at(xy)
        hits = [h for h in placement.all_hits(dg, o, d, 1e3) if h["obj"] == body]
        rec = dict(view=vname, aim=aim)
        if not hits:
            rec.update(found=False, reason="misses"); res["drops"].append(rec); continue
        h = hits[0]
        cache.reset()
        r = limb.find_trunk(cache, h["face"], h["location"], fspec=fsp)
        rec.update(found=r["ok"], reason=r["reason"], ms=round(r["ms"], 1), patch=r.get("patch_verts"), length=round(r.get("length", 0), 3))
        if r["ok"]:
            jn = {n: p for n, p, _s in r["joints"]}
            sk = {n: (p, est) for n, p, _k, _s, est in r["socket_points"]}
            err = dict(pelvis=(jn["pelvis"] - REF["pelvis"]).length, neck=(sk["neck"][0] - REF["neck"]).length)
            for n in ("shoulder_L", "shoulder_R", "hip_L", "hip_R"):
                err[n] = (sk[n][0] - REF[n]).length
            rec.update(err={k: round(v * 1000, 1) for k, v in err.items()}, estimated=[n for n, (p, e) in sk.items() if e], crotch=r.get("crotch"))
        res["drops"].append(rec)
D = res["drops"]; F = [x for x in D if x.get("found")]
def m(k): return med([x["err"][k] for x in F])
res["found"] = len(F); res["n"] = len(D)
res["median_err_mm"] = {k: m(k) for k in ("pelvis", "neck", "shoulder_L", "shoulder_R", "hip_L", "hip_R")} if F else {}
res["ms_med"] = med([x["ms"] for x in D if "ms" in x]); res["estimated_counts"] = {}
for x in F:
    for n in x["estimated"]: res["estimated_counts"][n] = res["estimated_counts"].get(n, 0) + 1
reasons = {}
for x in D:
    if not x.get("found"): reasons[x["reason"][:70]] = reasons.get(x["reason"][:70], 0) + 1
res["refusals"] = reasons
write_json("m1_spine_%s_%s%s.json" % (subject, mode, "" if PROXY == "auto" else "_" + PROXY), res)
print("SPINE", subject, "found", len(F), "of", len(D), "ms", res["ms_med"], json.dumps(res["median_err_mm"]), "est", json.dumps(res["estimated_counts"]), "\nREFUSED", json.dumps(reasons))
# one detailed drop for the notes
if F:
    h = [h for h in placement.all_hits(dg, *HV.MatView("front", focus, True).ray_at(HV.MatView("front", focus, True).project(aims["chest"])), 1e3) if h["obj"] == body][0]
    cache.reset(); r = limb.find_trunk(cache, h["face"], h["location"], fspec=fsp)
    print("DETAIL joints", [(n, [round(v, 3) for v in p]) for n, p, _s in r["joints"]], "\nDETAIL socks", [(n, [round(v, 3) for v in p], e) for n, p, k, s_, e in r["socket_points"]], "\nZ", r.get("zlo"), r.get("zc"), r.get("zhi"), "(local)", "\nREF", {k: [round(v, 3) for v in p] for k, p in REF.items()}, "crotch", r.get("crotch"))
