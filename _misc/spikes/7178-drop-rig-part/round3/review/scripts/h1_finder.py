# SPDX-License-Identifier: GPL-2.0-or-later
"""Review headless H1: the limb finder with the review's own grid. For every aim point on an arm or leg (both sides), cursor rays come
from 10 directions around the aim (6 horizontal, 2 raised, 2 lowered); each ray goes through the add-on's own make_state (first hit,
body rule, limb.find_limb), cold cache per drop. Errors against the Rigify references of the file. No GPU.
-- <subject light|heavy|female|male>"""
import sys as _s; _s.dont_write_bytecode = True  # Blender ignores PYTHONDONTWRITEBYTECODE: never write caches into the add-on folder
import bpy, sys, os, json, math, time, statistics
from mathutils import Vector
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
W = os.path.dirname(R)
sys.path.insert(0, os.environ.get("REVIEW_ADDON_ROOT") or W)
import bfa_rigging
from bfa_rigging import drop, limb

SUBJ = sys.argv[sys.argv.index("--") + 1]
OBJ = {"light": "BIPED Light", "heavy": "BIPED Heavy", "female": "GEO-body_female_stylized", "male": "GEO-body_male_stylized"}[SUBJ]
REF = {"light": "ref_light.json", "heavy": "ref_heavy.json", "female": "ref_body_female_stylized.json", "male": "ref_body_male_stylized.json"}[SUBJ]
body = bpy.data.objects[OBJ]
Rj = json.load(open(os.path.join(W, "blend", REF)))
J = {s: {k: body.matrix_world @ Vector(v) for k, v in Rj[s].items() if v} for s in "LR"}
defn = drop.read_definition_from_file(os.path.join(W, "bfa_rigging", "parts.blend"), "Part Arm")
dg = bpy.context.evaluated_depsgraph_get()
scene = bpy.context.scene


def dirs():
    out = []
    for k in range(6):
        a = 2 * math.pi * k / 6 + 0.3
        out.append(Vector((math.cos(a), math.sin(a), 0.0)))
    for el in (40, -40):
        for a in (0.3 + math.pi / 2, 0.3 - math.pi / 2):          # from the front and the back, raised / lowered
            e = math.radians(el)
            out.append(Vector((math.cos(a) * math.cos(e), math.sin(a) * math.cos(e), math.sin(e))))
    return out


aims = []
for s in "LR":
    j = J[s]
    aims += [(s, "arm", "shoulder", j["shoulder"]), (s, "arm", "upper_arm", j["shoulder"].lerp(j["elbow"], 0.5)),
             (s, "arm", "forearm", j["elbow"].lerp(j["wrist"], 0.5)), (s, "arm", "hand", j["wrist"].lerp(j["hand_tip"], 0.5))]
    if "hip" in j:
        knee = j["knee"]
        ankle = knee + (knee - j["hip"]) * 0.95            # no ankle in the reference: a point below the knee for the shin aim
        aims += [(s, "leg", "thigh", j["hip"].lerp(knee, 0.5)), (s, "leg", "shin", knee.lerp(ankle, 0.4))]

allrefs = [(s + ":" + k, p) for s in "LR" for k, p in J[s].items()]
rows = []
for side, limb_kind, aim_name, aim in aims:
    for d in dirs():
        o = aim + d * 3.0
        dd = -d
        drop._caches.clear()
        t0 = time.perf_counter()
        st = drop.make_state(dg, scene, defn, "arm", o, dd, sockets=[])
        ms = (time.perf_counter() - t0) * 1000.0
        t = st.get("tube") or {}
        row = dict(side=side, limb=limb_kind, aim=aim_name, dir=[round(x, 2) for x in d], kind=st["kind"], reason=st.get("reason"), ms=round(ms, 2),
                   search_ms=round(t.get("ms", 0.0), 2), patch=t.get("patch_verts"), length=round(t.get("length", 0.0), 3))
        hits = [h for h in __import__("bfa_rigging").placement.all_hits(dg, o, dd, 10.0)]
        row["first_hit_obj"] = hits[0]["obj"].name if hits else None
        if hits:
            hp = hits[0]["location"]
            row["first_hit_near"] = min(allrefs, key=lambda r: (r[1] - hp).length)[0]
            # is the first hit on the aimed limb: within 70 mm of the aimed limb's reference segments
            if limb_kind == "arm":
                segs = [(J[side]["shoulder"], J[side]["elbow"]), (J[side]["elbow"], J[side]["wrist"]), (J[side]["wrist"], J[side]["hand_tip"])]
            else:
                segs = [(J[side]["hip"], J[side]["knee"]), (J[side]["knee"], J[side]["knee"] + (J[side]["knee"] - J[side]["hip"]))]

            def sd(p, a, b):
                ab = b - a
                tt = max(0.0, min(1.0, (p - a).dot(ab) / ab.length_squared))
                return (p - (a + ab * tt)).length
            row["hit_on_limb"] = min(sd(hp, a, b) for a, b in segs) < 0.07 + (0.06 if SUBJ == "heavy" else 0.0)
        if st["kind"] == "ok":
            js = {n: p for n, p, _s in t["joints"]}
            names = [n for n, _p, _s in t["joints"]]
            root, mid, end = t["joints"][0][1], t["joints"][1][1], t["joints"][2][1]
            row["root_nearest_ref"] = min(allrefs, key=lambda r: (r[1] - root).length)[0]
            if limb_kind == "arm":
                row["err_mm"] = [round((root - J[side]["shoulder"]).length * 1000, 1), round((mid - J[side]["elbow"]).length * 1000, 1), round((end - J[side]["wrist"]).length * 1000, 1)]
            else:
                row["err_mm"] = [round((root - J[side]["hip"]).length * 1000, 1), round((mid - J[side]["knee"]).length * 1000, 1)]
            row["wrong_limb"] = row["err_mm"][0] > 150.0
            row["torso_like"] = t.get("length", 0) > 0.95 or (row["root_nearest_ref"].split(":")[1] not in ("shoulder", "hip") and row["err_mm"][0] > 150.0)
        rows.append(row)


def summ(sel):
    found = [r for r in sel if r["kind"] == "ok"]
    good = [r for r in found if not r.get("wrong_limb")]
    out = dict(drops=len(sel), found=len(found), wrong_green=sum(1 for r in found if r.get("wrong_limb")),
               on_limb=sum(1 for r in sel if r.get("hit_on_limb")), on_limb_found=sum(1 for r in sel if r.get("hit_on_limb") and r["kind"] == "ok"),
               on_limb_wrong=sum(1 for r in sel if r.get("hit_on_limb") and r.get("wrong_limb")))
    for i, nm in enumerate(("root", "mid", "end")):
        v = [r["err_mm"][i] for r in good if len(r["err_mm"]) > i]
        if v:
            out["median_%s_mm" % nm] = round(statistics.median(v), 1)
            out["max_%s_mm" % nm] = round(max(v), 1)
    ms = [r["ms"] for r in sel]
    out["ms_median"] = round(statistics.median(ms), 1); out["ms_max"] = round(max(ms), 1)
    return out


summary = {}
for limb_kind in ("arm", "leg"):
    for aim_name in ("shoulder", "upper_arm", "forearm", "hand", "thigh", "shin"):
        sel = [r for r in rows if r["limb"] == limb_kind and r["aim"] == aim_name]
        if sel:
            summary["%s/%s" % (limb_kind, aim_name)] = summ(sel)
summary["reasons_not_found"] = {}
for r in rows:
    if r["kind"] != "ok":
        k = (r["reason"] or "")[:60]
        summary["reasons_not_found"][k] = summary["reasons_not_found"].get(k, 0) + 1
summary["wrong_green_examples"] = [dict(aim=r["aim"], side=r["side"], dir=r["dir"], err=r["err_mm"], root_near=r["root_nearest_ref"], length=r["length"], patch=r["patch"])
                                   for r in rows if r.get("wrong_limb")][:12]
summary["same_seed_spread_check"] = "not repeated (view independence is by construction)"
json.dump(dict(subject=SUBJ, summary=summary, rows=rows), open(os.path.join(R, "results", "h1_%s.json" % SUBJ), "w"), indent=1, default=str)
print("H1", SUBJ, json.dumps(summary, indent=1, default=str))
