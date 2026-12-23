"""Review test 5: our own kit arm, operators before and after: accuracy at new poses, time with the skin on, what else changes,
and what each snap does when pressed in the other mode or at a half-way switch. Usage: -- <kit .blend>"""
import os, sys, time; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
bpy.ops.wm.open_mainfile(filepath=sys.argv[sys.argv.index("--") + 1], use_scripts=False)
from rv_lib import *
import ops_before
rig = next(o for o in bpy.data.objects if o.type == 'ARMATURE' and "bfa_rig_version" in o.data)
bpy.context.view_layer.objects.active = rig; rig.select_set(True); bpy.ops.object.mode_set(mode='POSE'); pb = rig.pose.bones
print("T5 skin points", {o.name: len(o.data.vertices) for o in skinned(rig)}, "bones", len(pb))
saved = {p.name: p.matrix_basis.copy() for p in pb}
for tag, ops in (("before", ops_before), ("after", bfa_rig_ops)):
    d = ops.Desc(rig); part = next(c for c in d.part_by_id.values() if "bfa_rig_switch_bone" in c)
    sw, path, fkv, ikv = ops.switch_info(d, part); C = d.controls(part)
    fk = {b["bfa_rig_joint"]: b.name for b in C if b.get("bfa_rig_mode") == "fk"}
    ik = next(b.name for b in C if b.get("bfa_rig_mode") == "ik" and b.get("bfa_rig_role", "joint") == "joint"); pole = next(b.name for b in C if b.get("bfa_rig_role") == "pole")
    def reset(v):
        for n, m in saved.items(): pb[n].matrix_basis = m
        ops.write_path(sw, path, v); upd(rig)
    def go(v): ops.write_path(sw, path, v); return bones_state(rig)
    for name, up, el, hand in (("extreme", 60, -120, 40), ("nearly straight", 20, -4, 0), ("bend", 10, -50, 20)):
        reset(fkv); turn(rig, fk["shoulder"], Vector((0, 1, 0)), up); turn(rig, fk["elbow"], Vector((0, 0, 1)), el); turn(rig, fk["wrist"], Vector((1, 0, 0)), hand) if "wrist" in fk else 0
        want, ch = go(fkv), channels(rig); t = time.time(); w, _ = ops.do_snap_fk_to_ik(bpy.context, d, part); dt = time.time() - t; c2 = changed(ch, channels(rig))
        mm, deg, b = bone_diff(want, go(ikv), rig); print("T5", tag, "fk_to_ik", name, "%.3f mm %.2f deg" % (mm, deg), "%.0f ms" % (dt * 1000), "changed", c2)
        reset(ikv); shift(rig, ik, Vector((-.05 - .1 * (name == "extreme"), -.1, .1))); shift(rig, pole, Vector((0, .1, .3)))
        want, ch = go(ikv), channels(rig); t = time.time(); ops.do_snap_ik_to_fk(bpy.context, d, part); dt = time.time() - t; c2 = changed(ch, channels(rig))
        mm, deg, b = bone_diff(want, go(fkv), rig); print("T5", tag, "ik_to_fk", name, "%.3f mm %.2f deg" % (mm, deg), "%.0f ms" % (dt * 1000), "changed", c2)
    # Snap FK to IK pressed while the arm shows FK, and at a half-way switch: does the visible arm stay?
    for v in (fkv, 0.5, ikv):
        reset(v); shift(rig, ik, Vector((-.1, -.15, .1))); turn(rig, fk["elbow"], Vector((0, 0, 1)), -30)
        want = go(v); ops.do_snap_ik_to_fk(bpy.context, d, part); a = bone_diff(want, bones_state(rig), rig)[0]; f = bone_diff(want, go(fkv), rig)[0]
        reset(v); shift(rig, ik, Vector((-.1, -.15, .1))); turn(rig, fk["elbow"], Vector((0, 0, 1)), -30)
        want = go(v); ops.do_snap_fk_to_ik(bpy.context, d, part); print("T5", tag, "pressed with switch at", v, "| Snap FK to IK moves the shown arm %.1f mm, FK afterwards is %.1f mm from what was shown | Snap IK to FK moves it %.1f mm" % (a, f, bone_diff(want, bones_state(rig), rig)[0]))
