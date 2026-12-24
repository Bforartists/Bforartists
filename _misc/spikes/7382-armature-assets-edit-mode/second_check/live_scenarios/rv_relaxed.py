"""Review: the light biped with its arms hanging (vertices turned about the shoulder), alone and after a leg was built into the armature being edited."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from m2_common import *
import intree_swap; intree_swap.swap(quiet=True)
import math
from bfa_rigging import entry
bfa_rigging.register()
S = SUBJECTS["light"]
for deg in (0, 45, 65, 75):
    for first in (None, "leg"):
        bpy.ops.wm.open_mainfile(filepath=os.path.join(W, "blend", S["blend"])); body = bpy.data.objects[S["obj"]]; R = refs("light", body)["L"]
        sh = R["shoulder"]; Mi = body.matrix_world.inverted()
        def turn(p, s=1):
            q = body.matrix_world @ p if s else p.copy()
            sx = 1 if q.x > 0 else -1; x = abs(q.x)
            if q.z < sh.z - .22 and x < .3: k = 0
            else: k = min(1, max(0, (x - sh.x + .03) / .07)); k = k * k * (3 - 2 * k)
            a = -math.radians(deg) * k; dx, dz = x - sh.x, q.z - sh.z
            q.x = sx * (sh.x + dx * math.cos(a) - dz * math.sin(a)) ; q.z = sh.z + dx * math.sin(a) + dz * math.cos(a)
            return q
        for v in body.data.vertices: v.co = Mi @ turn(v.co)
        body.data.update(); R["elbow"], R["wrist"] = turn(R["elbow"], 0), turn(R["wrist"], 0)
        bpy.context.view_layer.update()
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
            st = go("Part Arm", "arm", (R[a] + R[b]) / 2, build=False); J = st["tube"]["joints"] if st["kind"] == "ok" else None
            out.append((a, st["kind"], (st.get("guess") or {}).get("kind"), "-" if not J else "RIGHT" if (J[0][1] - sh).length < (J[-1][1] - sh).length else "WRONG", "adjust" if st.get("needs_adjust") else "at once", (st.get("bias") or {}).get("rule"), (st.get("bias") or {}).get("turned"), st.get("reason", "")[:50]))
        print("RELAXED", deg, "first:", first, "wrist", [round(x, 2) for x in R["wrist"]], out)
