"""T3 stretch: pull the tail control away; does the bendy bone's tip follow? (tip distance to the control's head, metres)
Cases: 1 unit and 3 units, Stretch on / off, Keep Volume on / off (cross-section radius at the middle ring), straight6.
Run: run_bfa.sh - tests/t3_stretch.py"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
qb = load_addon(); qb.register()
out = []


def case(cfg, label, pull=(0.0, 0.0, 0.5), side=(0.4, 0.0, 0.0)):
    bpy.ops.wm.open_mainfile(filepath=os.path.join(BLEND, "straight6.blend"))
    arm = bpy.data.objects["Rig"]; tube = bpy.data.objects["Tube"]
    convert(arm, **cfg)
    to_mode(arm, 'POSE')
    ctrls = sorted([b for b in arm.data.bones if not b.use_deform], key=lambda b: b.head_local.z)
    units = sorted([b for b in arm.data.bones if b.use_deform], key=lambda b: b.head_local.z)
    last = arm.pose.bones[ctrls[-1].name]
    # the ctrl's local Y runs along the chain: pull along Y (away) and a bit sideways
    last.location = (side[0], 0.5, 0.0)
    bpy.context.view_layer.update()
    mw = arm.matrix_world
    res = {}
    ub = arm.pose.bones[units[-1].name]
    tip = ub.tail
    target = last.head
    res['tip_to_control_head_m'] = float((tip - target).length)
    res['control_moved_m'] = float((last.head - last.bone.head_local).length)
    res['bendy_length_rest_m'] = float(units[-1].length)
    res['bendy_length_posed_m'] = float((ub.tail - ub.head).length)
    V = eval_verts(tube)
    # cross-section radius at the middle ring (mean distance of its vertices from their centre) relative to rest
    R = V.reshape(tube["rings"], tube["sides"], 3)
    R0 = orig_verts(tube).reshape(tube["rings"], tube["sides"], 3)
    mid = tube["rings"] // 2
    rad = float(np.linalg.norm(R[mid] - R[mid].mean(0), axis=1).mean())
    rad0 = float(np.linalg.norm(R0[mid] - R0[mid].mean(0), axis=1).mean())
    res['mid_section_radius_ratio'] = rad / rad0
    res['cfg'] = cfg; res['label'] = label
    out.append(res)
    print(label, {k: (round(v, 5) if isinstance(v, float) else v) for k, v in res.items() if k not in ('cfg',)})

case(dict(units='ALL'), "1 unit, stretch on")
case(dict(units='ALL', stretch=False), "1 unit, stretch off")
case(dict(units='ALL', keep_volume=True), "1 unit, stretch + keep volume")
case(dict(units='COUNT', unit_count=3), "3 units, stretch on")
case(dict(units='COUNT', unit_count=3, stretch=False), "3 units, stretch off")
save_json("t3_stretch.json", out)
