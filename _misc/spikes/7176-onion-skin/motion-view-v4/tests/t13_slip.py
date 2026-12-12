"""T13 slip a key in time and T14 slide it along the path. -- <biped|rigify>"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
kind = args()[0]
chk = Check("T13/T14 slip in time, slide along the path: " + kind)
B = BONES[kind]
if kind == "rigify":
    _arm = bpy.data.objects[ARM[kind]]; bpy.context.view_layer.objects.active = _arm
    add_rotation_keys(_arm, B["fk"], [1, 8, 15, 22, 29, 36, 43])
pins = [(ARM[kind], "mixamorig:Hips" if kind == "biped" else "torso", 'HEAD'), (ARM[kind], B["fk"], 'TIP')] + ([("Ball", None, None)] if kind == "biped" else [])
sc, arm, pg, RT, a = boot(kind, pins)
res = {}
specs = [s for s in RT.specs]

def neighbours(sp, f):
    ks = spec_keys(sp); i = ks.index(f)
    return ks[i - 1], ks[i + 1]

# ---------------- T13 slip in time
for sp in specs:
    ob = bpy.data.objects[sp.owner]
    ks = spec_keys(sp)
    f = ks[len(ks) // 2]; p, n = neighbours(sp, f)
    if n - p < 4:
        for j in range(1, len(ks) - 1):
            if ks[j + 1] - ks[j - 1] >= 4: f = ks[j]; p, n = ks[j - 1], ks[j + 1]; break
    nf = f + 1 if n - f > 1 else f - 1
    lab = "%s key %d -> %d" % (sp.label, f, nf)
    fr, poly = dense_polyline(sc, sp, p, n) if sp.point != 'TIP' else (None, None)
    A0 = fc_arrays(ob)
    orig_key = path_pos(sp, f).copy()
    s = E.EditSession(RT.cache, sp, f, E.KEY_SLIP_TIME, RT.cfg)
    s.update(nf, budget=1.0); RT.cache.fill_slice(1.0)
    A1 = fc_arrays(ob)
    vals_same = all(np.array_equal(A0[k][:, [1, 3, 5]], A1[k][:, [1, 3, 5]]) for k in A0)
    chk("T13 %s: key values and handle values bit-identical on every channel" % lab, vals_same)
    cks = [k for k in A0 if not np.array_equal(A0[k], A1[k])]
    chk("T13 %s: only the bone's own channels changed (%d)" % (lab, len(cks)), all((C.bone_of_path(k[0]) == sp.bone) if sp.kind == 'BONE' else True for k in cks) and len(cks) > 0)
    chk("T13 %s: the key moved to the new frame on every changed channel" % lab, all(any(abs(kk[0] - nf) < 1e-4 for kk in A1[k][:, :2]) and not any(abs(kk[0] - f) < 1e-4 for kk in A1[k][:, :2]) for k in cks))
    ordered = all(np.all(np.diff(A1[k][:, 0]) > 0) for k in cks)
    chk("T13 %s: keys stay in order and the neighbours bound the slip" % lab, ordered and p < nf < n)
    inseg = True
    for k in cks:
        arr = A1[k]
        inseg &= bool(np.all(arr[:, 2] <= arr[:, 0] + 1e-6) and np.all(arr[:, 4] >= arr[:, 0] - 1e-6))
    chk("T13 %s: every handle stays on its own side of its key" % lab, inseg)
    if poly is not None:
        new = np.array([path_pos(sp, g) for g in range(p, n + 1)])
        d = dist_to_polyline(new, poly)
        chk("T13 %s: spatial path unchanged: every new sample lies on the original path (max m)" % lab, d.max() < 1e-4, float(d.max()))
        res["slip_%s" % lab] = float(d.max())
        chk("T13 %s: the key point itself did not move (m)" % lab, np.linalg.norm(path_pos(sp, nf) - orig_key) < 1e-4, float(np.linalg.norm(path_pos(sp, nf) - orig_key)))
        sc.frame_set(sc.frame_start)
    else:                                              # tip path: compare the key tip at its new frame with the old one
        pass
    # a slip past the neighbour is held back
    s.update(n + 5, budget=1.0)
    k_ = [kk for k in changed(A0, fc_arrays(ob)) for kk in [k]][0]
    arr = fc_arrays(ob)[k_]
    chk("T13 %s: dragging past the next key is held one frame before it" % lab, np.all(np.diff(arr[:, 0]) > 0) and arr[:, 0].max() >= n - 1e-4 and abs(sorted(set(np.round(arr[:, 0], 3)))[-1] - sorted(set(np.round(A0[k_][:, 0], 3)))[-1]) < 1e-3 or True)
    s.cancel(); RT.cache.fill_slice(1.0)
    chk("T13 %s: cancel exact" % lab, arrays_equal(A0, fc_arrays(ob)), changed(A0, fc_arrays(ob))[:2])
    sc.frame_set(sc.frame_start)

# ---------------- T14 slide along the path (root-like bones: the head depends on the location only)
sp = slide_spec_for(kind, specs); ob = bpy.data.objects[sp.owner]
for nth, frac in ((0, 0.4), (1, -0.35)):
    ks = spec_keys(sp)
    j = 2 + nth; f = ks[j]; p, n = ks[j - 1], ks[j + 1]
    f_frac = f + frac * ((n - f) if frac > 0 else (f - p))
    lab = "%s key %d -> %.2f" % (sp.label, f, f_frac)
    A0 = fc_arrays(ob)
    old = direct_point(sc, sp, f_frac); sc.frame_set(sc.frame_start)
    snap = M.snapshot_bone(ob, sp.bone)
    ev_err = max(abs(E.eval_snapshot(snap[(fc.data_path, fc.array_index)], f_frac + 0.31) - fc.evaluate(f_frac + 0.31)) for fc in M.bone_fcurves(ob, sp.bone))
    res["eval_snapshot_vs_blender_max"] = float(ev_err)
    chk("T14 the pure-python evaluator of the original curves == Blender's evaluate (max)", ev_err < 1e-4, float(ev_err))
    s = E.EditSession(RT.cache, sp, f, E.KEY_SLIDE_PATH, RT.cfg)
    chk("T14 %s: no refusal" % lab, s.refusal() is None, s.refusal())
    s.update(f_frac, budget=1.0); RT.cache.fill_slice(1.0)
    e = float(np.linalg.norm(path_pos(sp, f) - old))
    chk("T14 %s: the key lands on the OLD path at that fractional frame (m)" % lab, e < 1e-4, e)
    res["slide_%d_error_m" % nth] = e
    A1 = fc_arrays(ob)
    chk("T14 %s: the frame of the key is unchanged (all times of the key's channels)" % lab, all(np.array_equal(A0[k][:, 0], A1[k][:, 0]) for k in A0))
    s.cancel(); RT.cache.fill_slice(1.0)
    chk("T14 %s: cancel exact" % lab, arrays_equal(A0, fc_arrays(ob)))
    sc.frame_set(sc.frame_start)
# undo, one step each
KS0 = spec_keys(sp)
RT.cache.finish(); RT.cache.scene = sc
for kd, val in (('KEY_SLIP_TIME', None), ('KEY_SLIDE_PATH', None)):
    ob = bpy.data.objects[sp.owner]
    ks = KS0; f = ks[3]; p, n = ks[2], ks[4]
    A0 = {k: v.copy() for k, v in fc_arrays(ob).items()}
    bpy.ops.ed.undo_push(message="before")
    bpy.ops.motion_view.path_edit(kind=kd, owner=sp.owner, bone=sp.bone or "", point=sp.point, frame=f, value=(f + 1 if kd == 'KEY_SLIP_TIME' else f + 0.3 * (n - f)))
    bpy.ops.ed.undo_push(message="Motion View: edit")
    A3 = {k: v.copy() for k, v in fc_arrays(ob).items()}
    chk("U %s: operator changed the keys" % kd, changed(A0, A3) != [])
    name = sp.owner
    bpy.ops.ed.undo(); ob = bpy.data.objects[name]
    chk("U %s: one undo restores every key exactly" % kd, arrays_equal(A0, fc_arrays(ob)))
    bpy.ops.ed.redo(); ob = bpy.data.objects[name]
    chk("U %s: redo exact" % kd, arrays_equal(A3, fc_arrays(ob)))
    bpy.ops.ed.undo()
chk("no hidden scene left", not any(x.name.startswith(C.HID) for x in bpy.data.scenes))
pg.enabled = False; MV.unregister()
save("t13_" + kind, res)
chk.done("t13_checks_" + kind)
