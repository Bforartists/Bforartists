"""Remembered pose after custom-property edits: is the kit's 420 / 268 / 70 / 14 mm the tool, or the edit showing up late?
Same sequence as rig_tests.memory(): rest FK, hand drag, edit, zero-length hips drag through the memory path.
Variant A: the edit as the kit makes it (plain assignment + view_layer.update()). Variant B: the edit with a depsgraph tag (as a UI edit does).
For each: was the remembered pose used, how far the zero-length drag moves the rig, and how far the edit alone moves the rig once evaluated."""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rv
from rv import np, bpy, log, pp
import rigtools as rt

C = rv.Ctx(); R = C.R; ob = C.ob; H = R.height
EDITS = [("c_foot_fk.l", "stretch_length", 4.0), ("c_hand_fk.l", "stretch_length", 4.0), ("c_hand_fk.r", "stretch_length", 4.0), ("c_foot_ik.l", "stretch_length", 4.0),
         ("c_hand_fk.r", "fingers_grasp", 2.0), ("c_shoulder.r", "arm_twist", 6.0), ("c_shoulder.l", "arm_twist", 0.5), ("c_thigh_b.l", "thigh_twist", 0.5),
         ("c_ring1_base.r", "bend_all", 1.0), ("c_head.x", "head_free", 0.0), ("c_leg_pole.l", "pole_parent", 0.0), ("c_foot_ik.l", "auto_stretch", 1.0)]
rows = []
for mode in ("fk", "ik"):
    for b, k, val in EDITS:
        for tagged in (False, True):
            props = C.snap_props(); C.reset(mode); bpy.context.scene.frame_set(1); C.update()
            pose = C.read(); sess = pp.DragSession(R, C.SLV, "keep").press(pose.copy(), R.role("hand")); t0 = pose.P[R.role("hand")].copy()
            for s in np.linspace(0, 1, 21)[1:]: sess.move(t0 + R.fwd * 0.06 * H * s); sess.write_step()
            sess.release(); mem = (sess.pose.copy(), sess.key_end)
            ob.pose.bones[b][k] = type(ob.pose.bones[b][k])(val)
            if tagged: ob.update_tag()
            bpy.context.view_layer.update()
            D0 = C.def_pts(); M0 = C.mesh_pts(); ctr = [it[0] for it in R.plan("keep")]; key = R.state_key(ctr)
            used = bool(mem[1].shape == key.shape and np.abs(mem[1] - key).max() < 1e-9)
            # what the edit alone does once evaluated (no tool involved): force a re-evaluation and measure
            ob.update_tag(); bpy.context.view_layer.update(); D_eval = C.def_pts(); M_eval = C.mesh_pts()
            edit_alone_rig = rv.np.linalg.norm(D_eval - D0, axis=1).max() * 1e3; edit_alone_mesh = np.linalg.norm(M_eval - M0, axis=1).max() * 1e3
            # the zero-length drag through the memory path (as the kit does it), from the state after the edit as seen at that moment
            p = mem[0].copy() if used else R.read_pose()[0]
            z = pp.DragSession(R, C.SLV, "keep").press(p.copy(), R.role("hips")); z.move(p.P[R.role("hips")].copy()); z.write_step(); z.release()
            D1 = C.def_pts(); M1 = C.mesh_pts()
            touch_vs_before = np.linalg.norm(D1 - D0, axis=1).max() * 1e3
            touch_vs_evaluated = np.linalg.norm(D1 - D_eval, axis=1).max() * 1e3
            touch_mesh_vs_evaluated = np.linalg.norm(M1 - M_eval, axis=1).max() * 1e3
            # and a real hand drag from the remembered pose vs from a re-read pose (only matters when used is True)
            r = dict(mode=mode, bone=b, prop=k, value=val, tagged=tagged, remembered_used=used, edit_alone_rig_mm=float(edit_alone_rig), edit_alone_mesh_mm=float(edit_alone_mesh),
                     touch_rig_vs_before_mm=float(touch_vs_before), touch_rig_vs_edit_evaluated_mm=float(touch_vs_evaluated), touch_mesh_vs_edit_evaluated_mm=float(touch_mesh_vs_evaluated))
            rows.append(r)
            log("MEM %s %-14s %-15s=%-4g tagged %-5s used %-5s | edit alone rig %8.1f mesh %8.1f | touch vs before %8.1f | touch vs edit evaluated rig %7.3f mesh %7.3f" % (
                mode, b, k, val, tagged, used, edit_alone_rig, edit_alone_mesh, touch_vs_before, touch_vs_evaluated, touch_mesh_vs_evaluated))
            C.restore_props(props)
rv.dump("mem_props.json", dict(rows=rows))
log("DONE")
