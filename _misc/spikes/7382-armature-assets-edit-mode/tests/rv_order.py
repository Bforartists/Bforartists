"""Review: the leg first, then the arm on the same side, in Armature Edit Mode: does rule 2 (the end by the rest of the armature) turn an arm whose hand hangs by the hip?"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from m2_common import *
import intree_swap; intree_swap.swap(quiet=True)
from bfa_rigging import entry
bfa_rigging.register()
for sub in ("light", "heavy", "female", "male"):
    S = SUBJECTS[sub]; bpy.ops.wm.open_mainfile(filepath=os.path.join(W, "blend", S["blend"]))
    body = bpy.data.objects[S["obj"]]; R = refs(sub, body)["L"]
    if "hip" not in R:
        rf = json.load(open(os.path.join(W, "results", "ref_rigify_%s.json" % S["blend"][6:-6]))); off = Vector(rf["DEF-upper_arm.L"]["head"]) - R["shoulder"]
        R["hip"], R["knee"] = Vector(rf["DEF-thigh.L"]["head"]) - off, Vector(rf["DEF-shin.L"]["head"]) - off
    for first in (None, "leg"):
        bpy.ops.wm.open_mainfile(filepath=os.path.join(W, "blend", S["blend"])); body = bpy.data.objects[S["obj"]]
        bpy.ops.bfa_rig.armature_assets_add(); rig = bpy.context.object
        def go(asset, var, p, build=True):
            defn = drop.read_definition_from_file(ASSET, asset); view = HV.MatView("front", p, True, dist=5.0); o, d = view.ray_at(view.project(p))
            rig.update_from_editmode(); drop._guess_memo.clear()
            st = drop.make_state(bpy.context.evaluated_depsgraph_get(), bpy.context.scene, defn, var, o, d, sockets=[s for s in drop.find_sockets(bpy.context.scene, defn["plug"]) if s["armature"] == rig.name], allowed={body.name}); st["attach"] = None
            if build and st["kind"] == "ok": drop.build_from_state(bpy.context, st, defn)
            return st
        if first: go("Part Leg", "leg", (R["hip"] + R["knee"]) / 2)
        out = []
        for a, b in (("shoulder", "elbow"), ("elbow", "wrist")):
            st = go("Part Arm", "arm", (R[a] + R[b]) / 2, build=False)
            J = st["tube"]["joints"] if st["kind"] == "ok" else None
            out.append((a, st["kind"], J and "RIGHT" if J and (J[0][1] - R["shoulder"]).length < (J[-1][1] - R["shoulder"]).length else "WRONG", "adjust" if st.get("needs_adjust") else "builds at once", (st.get("bias") or {}).get("rule"), (st.get("bias") or {}).get("turned")))
        print("ORDER", sub, "first:", first, out)
