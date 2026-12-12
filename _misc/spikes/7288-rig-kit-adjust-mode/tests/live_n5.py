# SPDX-License-Identifier: GPL-2.0-or-later
"""N5 (round 4, point 4 of the first hands-on): a second arm on the other side of the same mesh. Light biped, bare. Drag the arm onto the left upper arm, release; drag the
arm onto the right upper arm: it must be built INTO the same armature (one armature, two arms, both deform, the first arm's weights intact outside the second
arm's neighbourhood). The baseline run (round 3's add-on) shows what the maintainer saw. -- <backend> <tag>"""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
try:
    import live_boot
except BaseException:
    import traceback; traceback.print_exc(); os._exit(1)
import live_lib as L
import bpy
from mathutils import Vector
from bfa_rigging import drop
from m2_common import weights, validate


def test():
    wm = bpy.context.window_manager
    yield from L.dismiss_splash()
    wm.bfa_rig_kit = True
    yield L.sleep(1.0)
    body = bpy.data.objects["BIPED Light"]
    ref = json.load(open(os.path.join(L.W, "blend", "ref_light.json")))
    J = {s: {k: body.matrix_world @ Vector(v) for k, v in ref[s].items() if v} for s in "LR"}
    L.set_selected([body])
    yield from L.frame_on([body], 'FRONT', height_px=430)
    aim = {s: L.view_to_window((J[s]["shoulder"] + J[s]["elbow"]) / 2) for s in "LR"}
    L.OUT["aim_px"] = aim
    results = {}
    for side in "LR":
        L.set_selected([body])              # a mesh selected at the start of the drag is the only target (the filter); the armature selected after a build is not a mesh
        yield from L.drag_part("arm", aim[side])
        yield L.until(lambda: L.state().get("kind") in ("ok", "doubtful"), 3.0)
        yield L.sleep(0.4)
        st = L.state()
        results[side] = dict(kind=st.get("kind"), reason=st.get("reason"), attach=(None if not st.get("attach") else {k: v for k, v in st["attach"].items() if k in ("kind", "bone", "rig", "dist", "why")}))
        L.screenshot("%s_mid_drag_%s" % ("01" if side == "L" else "03", side))
        yield from L.release_and_wait()
        L.screenshot("%s_after_release_%s" % ("02" if side == "L" else "04", side))
        if side == "L":
            W1 = weights(body)
    L.OUT["drops"] = results
    rigs = [o for o in bpy.data.objects if o.type == 'ARMATURE']
    L.check("the second arm was offered (state ok) before the release", results["R"]["kind"] == "ok", state=results["R"])
    L.check("one armature, not two", len(rigs) == 1, armatures=[o.name for o in rigs])
    if len(rigs) >= 1:
        rig = rigs[0]
        v = validate(rig)
        L.OUT["parts"] = v["parts"]
        L.check("two arms in it", sorted(p for p in v["parts"]) == ["Arm.L", "Arm.R"], parts=v["parts"])
        W2 = weights(body)
        segs = [(rig.matrix_world @ rig.data.bones[n].head_local, rig.matrix_world @ rig.data.bones[n].tail_local) for n in ("DEF-upper_arm.R", "DEF-forearm.R", "DEF-hand.R") if n in rig.data.bones]
        first = [g.name for g in body.vertex_groups if ".L" in g.name]
        ch = [abs(W1[i].get(g, 0.0) - W2[i].get(g, 0.0)) for i, vv in enumerate(body.data.vertices) for g in first if min(L.seg_dist(body.matrix_world @ vv.co, a, b) for a, b in segs) >= 0.30]
        L.OUT["first_arm_weight_change_outside_0.30m"] = dict(values=len(ch), changed=sum(1 for x in ch if x > 1e-6), max=max(ch) if ch else None)
        L.check("the first arm's weights are unchanged outside the second arm's neighbourhood", ch and max(ch) < 1e-6, **L.OUT["first_arm_weight_change_outside_0.30m"])
        for side in "LR":
            p = L.pose_probe(body, rig, "ik_hand." + side, ["DEF-upper_arm." + side, "DEF-forearm." + side, "DEF-hand." + side], move=Vector((0.0, -0.15, 0.15)))
            L.OUT["pose_" + side] = p
            L.check("arm %s deforms (near vertices follow, vertices 30 cm away move at most 20 mm: the weights now fall off smoothly)" % side, p["near_followed_over_5mm"] >= 0.9 * p["near_vertices"] and p["far_max_mm"] <= 20.0, **p)
    L.screenshot("05_end")


L.run(test)
