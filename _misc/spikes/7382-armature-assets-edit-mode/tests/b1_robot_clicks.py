# SPDX-License-Identifier: GPL-2.0-or-later
"""B1 (headless, #7382): a drop on every piece of the robot arm (and on the alien arm and the skeleton arm), from three views: which end became the root, by which guess."""
import sys, os, json, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from m2_common import *
bpy.ops.wm.open_mainfile(filepath=os.path.join(W, "blend", "arms_test.blend"))
drop.register()
defn = definition()
dg = bpy.context.evaluated_depsgraph_get()
from bfa_rigging import guess as G
sets = dict(robot=[o for o in bpy.data.collections["NoRig-Arm-RobotParts"].objects if o.type == 'MESH'],
            alien=[bpy.data.objects["Volume173_Volume172_0"], bpy.data.objects["Volume173_Volume81_copy000_0"]], bones=[bpy.data.objects["Object_4"]])
out = {}
for name, objs in sets.items():
    rows = []
    others = [o for o in bpy.data.objects if o.type == 'MESH' and o not in objs]
    for o_ in others:
        o_.hide_viewport = True
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    # aim points: the centre of every piece (robot), else surface vertices spread along the height of the limb (the drop point can be anywhere, the hand included)
    aims = []
    if name == "robot":
        aims = [(p_.name, sum(G._bbox(p_), Vector()) / 2) for p_ in objs]
    else:
        vs = sorted([p_.matrix_world @ v.co for p_ in objs for v in p_.data.vertices], key=lambda q: q.z)
        aims = [("z%02d" % int(100 * q_), vs[int(q_ * (len(vs) - 1))]) for q_ in (0.01, 0.1, 0.25, 0.4, 0.5, 0.6, 0.75, 0.9, 0.99)]
    for label, c in aims:
        for vname in ("front", "left_side", "three_q_fl"):
            view = HV.MatView(vname, c, True, dist=6.0)
            o, d = view.ray_at(view.project(c))
            st = drop.make_state(dg, bpy.context.scene, defn, "arm", o, d, allowed=set(x.name for x in objs))
            if st["kind"] != "ok":
                rows.append(dict(piece=label, view=vname, kind=st["kind"], reason=st.get("reason", "")[:60])); continue
            J = st["tube"]["joints"]
            rows.append(dict(piece=label, view=vname, kind="ok", guess=(st.get("guess") or {}).get("kind"), root_end=st["tube"].get("root_end"), bias=st.get("bias"),
                             root=[round(x, 2) for x in J[0][1]], tip=[round(x, 2) for x in J[-1][1]], root_above_tip=round(J[0][1].z - J[-1][1].z, 2)))
    for o_ in others:
        o_.hide_viewport = False
    out[name] = rows
    ok = [r for r in rows if r["kind"] == "ok"]
    print(name, "ok", len(ok), "root above tip", sum(1 for r in ok if r["root_above_tip"] > 0), "root below tip", sum(1 for r in ok if r["root_above_tip"] <= 0),
          collections.Counter((r["guess"], tuple(r["root"])) for r in ok).most_common(4))
write_json("b1_robot_clicks_%s.json" % (args()[0] if args() else "now"), out)
