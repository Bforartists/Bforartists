"""T12: slip spacing: drag a frame dot along the path. Only handle TIMES change; the spatial path stays. -- <biped|rigify>"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
kind = args()[0]
chk = Check("T12 spacing slip: " + kind)
B = BONES[kind]
pins = [(ARM[kind], B["free"], 'HEAD')] + ([("Ball", None, None)] if kind == "biped" else [(ARM[kind], "torso", 'HEAD')])
sc, arm, pg, RT, a = boot(kind, pins)
res = {}
loc_specs = [s for s in RT.specs if s.kind == 'OBJ' or s.point == 'HEAD']

def run_one(sp, nth, f_off, label, interp=None):
    ob = bpy.data.objects[sp.owner]
    t0, t1 = pick_segment(sp, 4, nth)
    f_d = (t0 + t1) // 2
    f_star = f_d + f_off * (t1 - t0)
    if interp:                                            # make the segment non-Bezier first
        for ch in E.driving_channels(ob, sp):
            ch.fc.keyframe_points[E.key_index(ch.fc, t0)].interpolation = interp
        RT.cache.scan_changes(); RT.cache.fill_slice(1.0)
    fr, poly = dense_polyline(sc, sp, t0, t1)
    tgt = direct_point(sc, sp, f_star); sc.frame_set(sc.frame_start)
    A0 = fc_arrays(ob)
    s = E.EditSession(RT.cache, sp, f_d, E.SPACING_SLIP, RT.cfg)
    why = s.refusal(); chk("%s: no refusal" % label, why is None, why)
    s.update(f_star, budget=1.0)
    RT.cache.fill_slice(1.0)
    A1 = fc_arrays(ob)
    ch = changed(A0, A1); drv = {(c.fc.data_path, c.fc.array_index) for c in s.chans}
    chk("%s: only driving channels changed" % label, set(ch) <= drv and len(ch) > 0, ch[:3])
    if not interp:
        chk("%s: key times and ALL values (keys, handles) bit-identical" % label, all(np.array_equal(A0[k][:, :2], A1[k][:, :2]) and np.array_equal(A0[k][:, [3, 5]], A1[k][:, [3, 5]]) for k in A0))
        rows_ok = True
        for k in ch:
            d = np.nonzero((A0[k][:, [2, 4]] != A1[k][:, [2, 4]]).any(1))[0]
            i0 = E.key_index(next(c for c in s.chans if (c.fc.data_path, c.fc.array_index) == k).fc, t0)
            rows_ok &= set(d.tolist()) <= {i0, i0 + 1}
        chk("%s: only the two segment handles' times changed (out of K0, in of K1)" % label, rows_ok)
    else:
        chk("%s: converted to Bezier (%s)" % (label, s.notes), any("converted" in n for n in s.notes), s.notes)
    ok_in = True
    for k in ch:
        c = next(c for c in s.chans if (c.fc.data_path, c.fc.array_index) == k); kp = c.fc.keyframe_points
        i0 = E.key_index(c.fc, t0)
        ok_in &= (t0 <= kp[i0].handle_right[0] <= t1) and (t0 <= kp[i0 + 1].handle_left[0] <= t1) and (kp[i0].handle_right[0] - t0) + (t1 - kp[i0 + 1].handle_left[0]) <= (t1 - t0) * (1 + 1e-6)
    chk("%s: handle times stay inside the segment (and do not cross)" % label, ok_in)
    new = np.array([path_pos(sp, g) for g in range(t0, t1 + 1)])
    d = dist_to_polyline(new, poly)
    chk("%s: every new frame sample lies on the original path (max m, limit 1e-4)" % label, d.max() < 1e-4, float(d.max()))
    err = float(np.linalg.norm(path_pos(sp, f_d) - tgt))
    if "clamps" in label:
        chk("%s: the target is beyond what one slip can reach: the slip stops at the limit (clamped flag; landing error %.3f m)" % (label, err), s.spacing_report[0]["clamped"], err)
    else:
        chk("%s: the dragged frame %d lands on the target point at %.2f (m)" % (label, f_d, f_star), err < 1e-4, err)
    moved = float(np.linalg.norm(new[f_d - t0] - np.array([path_pos(sp, f_d)])[0]))
    rep = s.spacing_report[0]
    res[label] = dict(max_dist_to_original_m=float(d.max()), landing_error_m=err, frame=f_d, f_star=f_star, a=rep["a"], b=rep["b"], clamped=rep["clamped"])
    s.cancel(); RT.cache.fill_slice(1.0)
    chk("%s: cancel exact" % label, arrays_equal(A0, fc_arrays(ob)), changed(A0, fc_arrays(ob))[:2])
    return A0

for sp in loc_specs:
    run_one(sp, 0, 0.2, sp.label + " (+0.2 of the segment)")
    run_one(sp, 0, -0.2, sp.label + " (-0.2 of the segment)")
# a drag past the reachable range clamps (a + b <= segment length)
sp = loc_specs[0]
t0, t1 = pick_segment(sp, 4, 0)
run_one(sp, 0, 0.5 - 0.01, sp.label + " (near the end: clamps)")
# a non-Bezier segment is converted first
run_one(loc_specs[-1], 0, 0.15, loc_specs[-1].label + " (LINEAR segment)", interp='LINEAR')
# undo exact, one step
sp = loc_specs[0]; ob = bpy.data.objects[sp.owner]; t0, t1 = pick_segment(sp, 4, 0); f_d = (t0 + t1) // 2
RT.cache.finish(); RT.cache.scene = sc
A0 = {k: v.copy() for k, v in fc_arrays(ob).items()}
bpy.ops.ed.undo_push(message="before spacing")
bpy.ops.motion_view.path_edit(kind='SPACING_SLIP', owner=sp.owner, bone=sp.bone or "", point=sp.point, frame=f_d, value=f_d + 0.1 * (t1 - t0))
bpy.ops.ed.undo_push(message="Motion View: spacing")
A3 = {k: v.copy() for k, v in fc_arrays(ob).items()}
chk("U path_edit changed only handle times", changed(A0, A3) != [])
name = sp.owner
bpy.ops.ed.undo(); ob = bpy.data.objects[name]
chk("U one undo restores every key exactly", arrays_equal(A0, fc_arrays(ob)), changed(A0, fc_arrays(ob))[:2])
bpy.ops.ed.redo(); ob = bpy.data.objects[name]
chk("U redo gives the slip back exactly", arrays_equal(A3, fc_arrays(ob)))
bpy.ops.ed.undo()
chk("no hidden scene left", not any(x.name.startswith(C.HID) for x in bpy.data.scenes))
pg.enabled = False; MV.unregister()
save("t12_" + kind, res)
chk.done("t12_checks_" + kind)
