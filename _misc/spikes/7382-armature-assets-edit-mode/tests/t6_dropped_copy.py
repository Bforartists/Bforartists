# SPDX-License-Identifier: GPL-2.0-or-later
"""T6 (#7324): Edit Part on a dropped copy. A part is built into a rig that also holds a torso; Edit Part (the Rig tab's operator) opens the arm's contract on the rig's bones (the part's own
bones only); Mark as Part copies the arm's bones into a new armature object (the part cut out of the rig again), which is an asset and builds again. Headless."""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tcommon import *
import bfa_rigging
from bfa_rigging import drop, contract as C, refit, partedit as P
from mathutils import Vector, Matrix
bfa_rigging.register()
res = dict(checks=[])


def check(name, ok, **kw):
    res["checks"].append(dict(name=name, ok=bool(ok), **kw))
    print("CHECK", "PASS" if ok else "FAIL", name, json.dumps(kw, default=str)[:300])


def load(f, n):
    with bpy.data.libraries.load(os.path.join(W, "library", "live", f), link=False) as (s, d):
        d.objects = [n]
    return d.objects[0]


t = load("torso_simple.blend", "Torso simple"); ct = C.read(t)
tj = [j["id"] for j in ct["variants"][0]["joints"]]
lm = {k: Vector(p) for k, p in zip(tj, [(0, 0, 0.93), (0, 0, 1.05), (0, 0, 1.2), (0, 0, 1.33), (0, 0, 1.5)])}
rep = refit.build_armature_part(ct, ct["variants"][0]["id"], t, lm, side="C", name="Rig", frame=Matrix.Identity(4))
rig = bpy.data.objects[rep["armature"]]
a = load("hand_arm.blend", "Hand arm"); ca = C.read(a); va = ca["variants"][0]
sp = rig.matrix_world @ rig.data.bones["shoulder_sock.R"].head_local
lmk = {j["id"]: sp + Vector((-x, y, z)) for j, (x, y, z) in zip(va["joints"], [(0, 0, 0), (0.27, 0.01, 0), (0.52, 0, 0), (0.62, 0, 0)])}
r = refit.build_armature_part(ca, va["id"], a, lmk, armature=rig, socket_bone="shoulder_sock.R", side="R")
bpy.context.view_layer.objects.active = rig
for o in bpy.context.view_layer.objects:
    o.select_set(o == rig)
n_rig = len(rig.data.bones)
rig.data.bones.active = rig.data.bones[r["name_map"]["DEF-upper.L"]]
check("two parts in one rig", n_rig > len(r["bones"]) and len([c for c in rig.data.collections_all if "bfa_rigging_builder" in c]) == 2, bones=n_rig)
ret = bpy.ops.bfa_rig.part_edit()
check("Edit Part on the dropped arm opens Part Edit on the rig, the arm's bones only", P.active() and P.PE["coll"] == "Hand arm.R" and len(P.PE["subset"]) == len(r["bones"]) and P.PE["c"]["name"] == "Hand arm",
      coll=P.PE.get("coll"), subset=len(P.PE.get("subset") or []), joints=[(j["id"], j["bone"]) for j in P.view()["joints"]])
check("the joints are bound to the rig's own bone names (side R)", all(j["bone"].endswith(".R") for j in P.view()["joints"]) and P.world_pos(P.view()["joints"][1]["bone"], "tail") is not None)
check("candidates are the part's bone ends only", all(n in P.PE["subset"] for n, e, p in P.candidates()))
P.PE["c"]["name"] = "Arm cut from a rig"
ok, m = P.mark_as_part(bpy.context)
new = P.rig_of()
check("Mark as Part copies the arm's bones into a new armature object that is an asset", ok and new is not rig and new.asset_data is not None and len(new.data.bones) == len([b for b in r["bones"]]) , bones=len(new.data.bones), expected=len(r["bones"]), msg=m)
c2 = C.read(new)
check("the new part's contract holds the arm, built by the armature builder", c2["builder"]["kind"] == "armature" and [j["id"] for j in c2["variants"][0]["joints"]] == [j["id"] for j in va["joints"]])
P.end_session()
d = drop.definition_from_object(new)
src = new
rep2 = refit.build_armature_part(c2, c2["variants"][0]["id"], src, {j["id"]: Vector(p) + Vector((1, 0, 0)) for j, p in zip(va["joints"], [(0, 0, 1), (0.3, 0, 1), (0.55, 0, 1), (0.65, 0, 1)])}, side="L", name="Again")
check("the cut-out part keeps its side (author R) and builds again on L with L names", c2["sides"]["author"] == "R" and all(n.endswith(".L") or n.startswith("SOCK") or ".L" in n for n in rep2["bones"] if "." in n), author=c2["sides"]["author"], names=rep2["bones"][:4])
check("the part cut out of the rig builds again", rep2["fits"] and rep2["fits"][0]["rest_error_mm"] < 1.0, fits=rep2["fits"], names=rep2["bones"][:3])
res["all_ok"] = all(x["ok"] for x in res["checks"])
write_json("t6_dropped_copy.json", res)
print("T6 all_ok", res["all_ok"])
