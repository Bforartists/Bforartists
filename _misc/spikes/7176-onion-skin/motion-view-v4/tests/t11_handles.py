"""T11: tangent handles of a path. -- <biped|rigify>"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
kind = args()[0]
chk = Check("T11 tangent handles: " + kind)
B = BONES[kind]
if kind == "rigify":
    _arm = bpy.data.objects[ARM[kind]]; bpy.context.view_layer.objects.active = _arm
    add_rotation_keys(_arm, B["fk"], [1, 8, 15, 22, 29, 36, 43])
pins = [(ARM[kind], B["free"], 'HEAD'), (ARM[kind], B["fk"], 'TIP')] + ([("Ball", None, None)] if kind == "biped" else [])
sc, arm, pg, RT, a = boot(kind, pins)
res = {}
specs = {s.label: s for s in RT.specs}
loc_specs = [s for s in RT.specs if s.kind == 'OBJ' or s.point == 'HEAD']
aim_spec = [s for s in RT.specs if s.kind == 'BONE' and s.point == 'TIP'][0]
chk("paths exist: %s" % [s.label for s in RT.specs], len(RT.specs) == len(pins), len(RT.specs))

def ang(u, v):
    u, v = np.asarray(u, float), np.asarray(v, float)
    return math.degrees(math.acos(float(np.clip(u @ v / (np.linalg.norm(u) * np.linalg.norm(v)), -1, 1))))

# ---- A. the handle dot of a LOC path is the Bezier control point: its direction is the path's tangent at the key
worst = 0.0
for sp in loc_specs:
    cnt = 0
    for f in key_frames_nonflat(sp, 'R')[:3]:
        hm = E.handle_model_for(RT, sp, f)
        eps = 0.002
        d = (direct_point(sc, sp, f + eps) - direct_point(sc, sp, f - eps))
        a_r = ang(hm["R"] - hm["key"], d)
        a_l = ang(hm["key"] - hm["L"], d) if np.linalg.norm(hm["L"] - hm["key"]) > 1e-3 else 0.0
        worst = max(worst, a_r, a_l); cnt += 1
        chk("A %s key %d: right handle direction == path tangent (deg)" % (sp.label, f), a_r < 1.0, a_r)
        chk("A %s key %d: left handle direction == path tangent (deg)" % (sp.label, f), a_l < 1.0, a_l)
    chk("A %s: tested %d keys" % (sp.label, cnt), cnt > 0, cnt)
res["A_worst_angle_deg"] = worst
sc.frame_set(sc.frame_start)
# the handle model at the key value lands on the key point
sp = loc_specs[0]; f = key_frames_nonflat(sp)[0]
hm = E.HandleModel(RT.cache, sp, f)
chk("A forward model at the key values == cached key point (mm)", np.linalg.norm(hm._point(hm.vals_key) - hm.fwd_key) < 1e-9 and np.linalg.norm(hm.key_cached - path_pos(sp, f)) < 1e-9, 0)
if sp.kind == 'BONE':
    fw = np.linalg.norm(hm.fwd_key - hm.key_cached) * 1000
    res["A_forward_vs_cache_mm"] = fw
    chk("A forward model (convert_local_to_pose) vs the cached pose (mm)", fw < 0.5, fw)

# ---- B. dragging a handle writes only handle VALUES of the driving channels
def handle_case(sp, f, side, delta, name):
    A0 = fc_arrays(bpy.data.objects[sp.owner]); P0 = {g: path_pos(sp, g) for g in range(sc.frame_start, sc.frame_end + 1)}
    s = E.EditSession(RT.cache, sp, f, E.HANDLE_MOVE, RT.cfg, side=side)
    why = s.refusal(); assert why is None, why
    h0 = E.handle_model_for(RT, sp, f)[side]
    T = h0 + np.asarray(delta, float)
    s.update(np.asarray(T, np.float32), budget=1.0)
    A1 = fc_arrays(bpy.data.objects[sp.owner])
    ch = changed(A0, A1)
    drv = {(c.fc.data_path, c.fc.array_index) for c in s.hm.chans}
    chk("B %s: only driving channels changed (%d)" % (name, len(ch)), set(ch) <= drv and len(ch) > 0, ch[:4])
    colsame = all(np.array_equal(A0[k][:, :2], A1[k][:, :2]) for k in A0)
    chk("B %s: key times and key values bit-identical" % name, colsame)
    hl_t = all(np.array_equal(A0[k][:, 2], A1[k][:, 2]) and np.array_equal(A0[k][:, 4], A1[k][:, 4]) for k in A0)
    chk("B %s: all handle TIMES bit-identical" % name, hl_t)
    other = all(np.array_equal(A0[k], A1[k]) for k in A0 if k not in drv)
    chk("B %s: every other channel (and bone) bit-identical" % name, other)
    return s, A0, A1, h0, T, P0

for sp in loc_specs[:2] + [aim_spec]:
    fs = key_frames_nonflat(sp, 'R')
    if not fs:
        chk("B %s has a key with a handle" % sp.label, False); continue
    f = fs[len(fs) // 2]
    kk = sp.kind == 'OBJ'
    ob0 = bpy.data.objects[sp.owner]
    delta = (0.06, -0.04, 0.05) if sp.point != 'TIP' else (0.05, 0.05, 0.03)
    s, A0, A1, h0, T, P0 = handle_case(sp, f, 'R', delta, sp.label)
    types0 = s.hkey0
    k0 = s.kc[0][0].fc.keyframe_points[s.kc[0][1]]
    chk("B %s: AUTO / AUTO_CLAMPED -> both handles ALIGNED (was %s)" % (sp.label, next(iter(types0.values()))[4:6]), (k0.handle_left_type, k0.handle_right_type) == ('ALIGNED', 'ALIGNED') or next(iter(types0.values()))[4] in ('FREE', 'ALIGNED', 'VECTOR'), (k0.handle_left_type, k0.handle_right_type))
    # the key passes through
    for g in (f - 1, f, f + 1):
        pass
    hm2 = E.HandleModel(RT.cache, sp, f)
    h1 = hm2.point('R')
    if sp.point != 'TIP':
        e = float(np.linalg.norm(h1 - T) * 1000)
        chk("B %s: the handle dot lands on the target (mm)" % sp.label, e < 0.5, e)
        res["B_%s_handle_error_mm" % sp.label] = e
    else:
        head = path_pos(P.PathSpec('BONE', sp.owner, sp.bone, 'HEAD'), f)
        e = ang(h1 - head, T - head)
        chk("B %s (AIM): the handle tip points at the mouse target (deg)" % sp.label, e < 0.1, e)
        res["B_%s_aim_error_deg" % sp.label] = e
        # tangent moved toward the target: the angle between the new tangent and the target is smaller than before
        e0 = ang(h0 - head, T - head)
        chk("B %s (AIM): the tip tangent moved toward the target (%.2f -> %.2f deg)" % (sp.label, e0, e), e < e0, (e0, e))
    chk("B %s: the path still passes through the key (m)" % sp.label, np.linalg.norm(path_pos(sp, f) - P0[f]) < 1e-5, float(np.linalg.norm(path_pos(sp, f) - P0[f])))
    mx = max(np.linalg.norm(path_pos(sp, g) - P0[g]) for g in range(sc.frame_start, sc.frame_end + 1))
    chk("B %s: the path moved near the key (arc edit works) (max m)" % sp.label, mx > 1e-3, float(mx))
    # aligned mirror: equal slopes per channel
    ok = True
    for ch, ki in s.kc:
        k = ch.fc.keyframe_points[ki]
        sl = (k.handle_left[1] - k.co[1]) / (k.handle_left[0] - k.co[0]); sr = (k.handle_right[1] - k.co[1]) / (k.handle_right[0] - k.co[0])
        ok &= abs(sl - sr) < 1e-4 * max(1.0, abs(sl))
    chk("B %s: ALIGNED mirror keeps the slopes equal (per channel)" % sp.label, ok)
    s.cancel()
    chk("B %s: cancel exact (all f-curves)" % sp.label, arrays_equal(A0, fc_arrays(ob0)), changed(A0, fc_arrays(ob0))[:3])
    fill = RT.cache.fill_slice(1.0)
    chk("B %s: cancel: cache back to the original path" % sp.label, max(np.linalg.norm(path_pos(sp, g) - P0[g]) for g in range(sc.frame_start, sc.frame_end + 1)) < 1e-5)

# ---- C. handle types: FREE moves one side only, VECTOR becomes FREE, ALIGNED mirror
sp = loc_specs[0]; fs = key_frames_nonflat(sp, 'R'); f = fs[len(fs) // 2]; ob = bpy.data.objects[sp.owner]
def types_of(sp, f):
    s = E.EditSession(RT.cache, sp, f, E.HANDLE_MOVE, RT.cfg, side='R'); k = s.kc[0][0].fc.keyframe_points[s.kc[0][1]]
    return k.handle_left_type, k.handle_right_type
RT.sel = {sp.key: {f}}
for want in ('FREE', 'VECTOR'):
    n = E.set_handle_type(RT, want); RT.cache.fill_slice(1.0)
    chk("C set_handle_type(%s) changed %d key(s) on the driving channels" % (want, n), n >= 1 and types_of(sp, f) == (want, want), types_of(sp, f))
    A0 = fc_arrays(ob)
    s = E.EditSession(RT.cache, sp, f, E.HANDLE_MOVE, RT.cfg, side='R')
    h0 = E.handle_model_for(RT, sp, f); hl0 = h0['L'].copy()
    s.update(np.asarray(h0['R'] + np.array([0.05, 0.02, -0.03]), np.float32), budget=1.0)
    hm2 = E.HandleModel(RT.cache, sp, f)
    chk("C %s: the left handle did not move (m)" % want, np.linalg.norm(hm2.point('L') - hl0) < 1e-5, float(np.linalg.norm(hm2.point('L') - hl0)))
    t = types_of(sp, f)
    chk("C %s: types after the drag %s" % (want, t), (t == ('FREE', 'FREE')) if want == 'FREE' else (t == ('VECTOR', 'FREE')), t)
    s.cancel()
    chk("C %s: cancel exact" % want, arrays_equal(A0, fc_arrays(ob)))
E.set_handle_type(RT, 'ALIGNED'); E.set_handle_type(RT, 'AUTO_CLAMPED'); RT.cache.fill_slice(1.0)
# ---- D. one undo step per call, undo exact
RT.cache.finish(); RT.cache.scene = sc
A0 = {k: v.copy() for k, v in fc_arrays(ob).items()}
h0 = E.handle_model_for(RT, sp, f)['R']; T = h0 + np.array([0.05, 0.03, 0.02])
bpy.ops.ed.undo_push(message="before handle")
bpy.ops.motion_view.path_edit(kind='HANDLE_MOVE', owner=sp.owner, bone=sp.bone or "", point=sp.point, frame=f, side='R', target=tuple(float(x) for x in T))
bpy.ops.ed.undo_push(message="Motion View: handle")
A3 = {k: v.copy() for k, v in fc_arrays(ob).items()}
chk("D path_edit operator changed only handle values", changed(A0, A3) != [] and all(np.array_equal(A0[k][:, :2], A3[k][:, :2]) for k in A0))
name = sp.owner
bpy.ops.ed.undo(); ob = bpy.data.objects[name]
chk("D one undo restores every key exactly", arrays_equal(A0, fc_arrays(ob)), changed(A0, fc_arrays(ob))[:3])
bpy.ops.ed.redo(); ob = bpy.data.objects[name]
chk("D redo gives the edit back exactly", arrays_equal(A3, fc_arrays(ob)))
bpy.ops.ed.undo()
# ---- E. a refused point has no handles
RT.cache.finish()
chk("no hidden scene left", not any(x.name.startswith(C.HID) for x in bpy.data.scenes))
pg.enabled = False; MV.unregister()
save("t11_" + kind, res)
chk.done("t11_checks_" + kind)
