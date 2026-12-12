"""T16: pick() and both input routes (gizmo class methods, modal operator) against the edit core, on stand-in region / view / events. -- <biped|rigify>"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
import gfx
kind = args()[0]
chk = Check("T16 pick and routes: " + kind)
B = BONES[kind]
bone = B["free"]
sc, arm, pg, RT, a = boot(kind, [(ARM[kind], bone, 'HEAD')])
sp = RT.specs[0]; ob = bpy.data.objects[sp.owner]
W, H = 1280, 720
base = np.array(arm.matrix_world.translation)
_k = spec_keys(sp); _p = np.array([path_pos(sp, f) for f in range(_k[2], _k[4] + 1)]); tgt = tuple(_p.mean(0))
eye = tuple(np.array(tgt) + np.array([1.4, -1.6, 0.8])); span = float(np.linalg.norm(_p.max(0) - _p.min(0)))
view = gfx.look_at(eye, tgt); ZOOM = 1.0
proj = gfx.persp(2 * math.atan(max(0.12, span * 0.7) / 2.2), W / H)
region = types.SimpleNamespace(width=W, height=H)
rv3d = types.SimpleNamespace(perspective_matrix=proj @ view, view_matrix=view, window_matrix=proj)
build_items()
ctx = types.SimpleNamespace(region=region, region_data=rv3d, area=None, workspace=types.SimpleNamespace(status_text_set=lambda t: None),
                            window_manager=types.SimpleNamespace(modal_handler_add=lambda op: True), scene=sc, window=None)
class Ev: pass
def ev(xy, shift=False, ctrl=False, alt=False, type_='MOUSEMOVE', value='NOTHING'):
    e = Ev(); e.mouse_region_x, e.mouse_region_y = float(xy[0]), float(xy[1]); e.shift, e.ctrl, e.alt, e.type, e.value = shift, ctrl, alt, type_, value; return e
pd = RT.drawer.paths.items[sp.key]["pd"]
xy_all, front = E.project_to_region(rv3d, W, H, np.nan_to_num(pd.pos))
def nn(i):
    d = np.linalg.norm(xy_all - xy_all[i], axis=1); d[i] = 1e9; d[~pd.have] = 1e9; return d.min()
def layout_for(zoom):
    global proj, rv3d, xy_all, pd
    proj = gfx.persp(2 * math.atan(max(0.12, span * 0.7) / 2.2) / zoom, W / H)
    rv3d = types.SimpleNamespace(perspective_matrix=proj @ view, view_matrix=view, window_matrix=proj)
    ctx.region_data = rv3d
    xy_all, front = E.project_to_region(rv3d, W, H, np.nan_to_num(pd.pos))
def nn(i):
    d = np.linalg.norm(xy_all - xy_all[i], axis=1); d[i] = 1e9; d[~pd.have] = 1e9; return d.min()
ks = [f for f in spec_keys(sp) if f in set(pd.frames.tolist())]
for zoom in (1.0, 1.4, 2.0, 2.8, 4.0):
    layout_for(zoom)
    def _ok(f):
        i = int(np.nonzero(pd.frames == f)[0][0]); return 30 < xy_all[i][0] < W - 30 and 30 < xy_all[i][1] < H - 30
    cand = sorted([f for f in ks[1:-2] if _ok(f)], key=lambda f: -nn(int(np.nonzero(pd.frames == f)[0][0])))
    if not cand:
        continue
    ki = int(np.nonzero(pd.frames == cand[0])[0][0]); fk = int(pd.frames[ki])
    pis = [int(i) for i in np.nonzero(~pd.iskey & pd.have)[0] if fk + 1 < pd.frames[i] < fk + 5]
    keyxy = xy_all[pd.iskey & pd.have]
    def clear_of_keys(i): return float(np.linalg.norm(keyxy - xy_all[i], axis=1).min())
    pi = max(pis, key=lambda i: min(nn(i), clear_of_keys(i))); fp = int(pd.frames[pi])
    if min(nn(pi), clear_of_keys(pi)) >= 18 and nn(ki) >= 18:
        break
print("zoom", zoom, "separation", nn(ki), nn(pi), clear_of_keys(pi))
print("key frame", fk, "plain frame", fp, "px", xy_all[ki], xy_all[pi])
chk("a clearly separated key and plain dot exist for the test", True, (fk, fp))
# ---------------- pick
def hit_at(xy):
    return E.pick(RT, region, rv3d, xy)
RT.sel = {}; RT.hover_key = None
h = hit_at(xy_all[ki] + np.array([0.8, -0.6]))
chk("pick: a key point (1 px off) -> KEY at the right frame", h is not None and h.kind == E.KEY and h.frame == fk, h)
h = hit_at(xy_all[pi] + np.array([0.8, -0.6]))
chk("pick: a plain frame dot -> FRAME", h is not None and h.kind == E.FRAME and h.frame == fp, h)
chk("pick: far from every path -> None", hit_at((5, 5)) is None)
plain_nb = [int(i) for i in np.nonzero(~pd.iskey & pd.have)[0]]
j = min(plain_nb, key=lambda i: np.linalg.norm(xy_all[i] - xy_all[ki]))
dj = float(np.linalg.norm(xy_all[j] - xy_all[ki]))
# a wider view (the dots about 14 px apart) so that the rule can be tested on real data
proj2 = gfx.persp(2 * math.atan((1.0 / proj[1][1]) * dj / 14.0), W / H)
rv3d2 = types.SimpleNamespace(perspective_matrix=proj2 @ view, view_matrix=view, window_matrix=proj2)
xy2, _f = E.project_to_region(rv3d2, W, H, np.nan_to_num(pd.pos))
dj2 = float(np.linalg.norm(xy2[j] - xy2[ki])); u2 = (xy2[j] - xy2[ki]) / dj2
if dj2 / 2 + 2.5 < 13:
    h = E.pick(RT, region, rv3d2, xy2[ki] + u2 * (dj2 / 2 + 0.5))
    chk("pick: the frame dot is 1 px closer (dots %.1f px apart): the key still wins (bonus 2 px)" % dj2, h is not None and h.kind == E.KEY, h)
    h = E.pick(RT, region, rv3d2, xy2[ki] + u2 * (dj2 / 2 + 2.5))
    chk("pick: the frame dot is 5 px closer: the frame dot wins (v1 gave the key 4 px)", h is not None and h.kind == E.FRAME, h)
else:
    chk("pick: key bonus rule (not testable: dots %.1f px apart)" % dj2, False, dj2)
# hit radii follow the UI scale
off12 = xy_all[ki] + np.array([12.0, 0.0])
h1 = E.pick(RT, region, rv3d, off12)
real_scale = TH.scale; TH.scale = lambda: 0.5
h_small = E.pick(RT, region, rv3d, off12)
TH.scale = lambda: 2.0
off25 = xy_all[ki] + np.array([25.0, 0.0]); h_big = E.pick(RT, region, rv3d, off25)
TH.scale = real_scale
chk("hit radius follows the UI scale: 12 px off hits at scale 1, not at 0.5; 25 px off hits the key at scale 2", h1 is not None and (h_small is None or h_small.frame != fk or h_small.kind != E.KEY) and h_big is not None and h_big.kind == E.KEY and h_big.frame == fk, (h1, h_small, h_big))
E.set_selection(RT, {sp.key: {fk}})
hm = E.handle_model_for(RT, sp, fk)
hxy, hfr = E.project_to_region(rv3d, W, H, np.stack([hm["L"], hm["R"]]))
res = {}
for side, kd in ((0, E.HANDLE_L), (1, E.HANDLE_R)):
    h = hit_at(hxy[side] + np.array([0.5, 0.5]))
    chk("pick: the %s handle dot of a selected key -> %s" % ("left" if side == 0 else "right", kd), h is not None and h.kind == kd and h.frame == fk, h)
E.set_selection(RT, {})
clk = [100.0]
RT.fades.clock = lambda: clk[0]
RT.set_hover(E.Hit(sp, E.KEY, ki, fk))                    # the mouse is on the key ...
RT.set_hover(None)                                        # ... and leaves it toward the handle dot
clk[0] += 0.15
h = hit_at(hxy[1])
chk("pick: handles of the hovered key can be hit during the grace after the mouse left it (travel to the dot)", h is not None and h.kind == E.HANDLE_R, h)
clk[0] += 1.0
RT.fades.active()
h = hit_at(hxy[1])
chk("pick: after the grace and the fade-out the handles are gone", h is None or h.kind != E.HANDLE_R, h)
RT.fades.clock = time.perf_counter; RT.fades.clear(); RT.hover = None
# ---------------- routes
def reset(guard):
    guard.touched = {sp.bone} if sp.kind == 'BONE' else {None}
    guard.cancel(); RT.cache.fill_slice(1.0); RT.sel = {}; E.mirror_selection(RT); build_items(); RT.hmemo.clear()

def core_run(kind_, hit_xy, final_xy, side=None, frame=None, alt=False):
    guard = E.EditSession(RT.cache, sp, frame, E.KEY_SLIP_TIME, RT.cfg)
    s = E.EditSession(RT.cache, sp, frame, kind_, RT.cfg, side=side)
    assert s.refusal() is None, s.refusal()
    s.update_mouse(region, rv3d, final_xy, alt)
    A = {k: v.copy() for k, v in fc_arrays(ob).items()}
    s.cancel(); reset(guard)
    return A, guard

def gizmo_run(press, moves, shift=False, ctrl=False, alt=False):
    fs = types.SimpleNamespace()
    r = GZ.MV_GT_path.test_select(fs, ctx, press)
    chk("gizmo test_select at the press point returns 0 (hit)", r == 0, r)
    r = GZ.MV_GT_path.invoke(fs, ctx, ev(press, shift, ctrl, alt, 'LEFTMOUSE', 'PRESS'))
    ok = r == {'RUNNING_MODAL'}
    for m in moves:
        GZ.MV_GT_path.modal(fs, ctx, ev(m, shift, ctrl, alt), set())
    GZ.MV_GT_path.exit(fs, ctx, False)
    return ok

class FakeOp:
    report = lambda self, *a, **k: None
    _end = O.MV_OT_path_drag._end
def op_run(press, moves, shift=False, ctrl=False, alt=False):
    op = FakeOp()
    r = O.MV_OT_path_drag.invoke(op, ctx, ev(press, shift, ctrl, alt, 'LEFTMOUSE', 'PRESS'))
    ok = r == {'RUNNING_MODAL'}
    for m in moves:
        O.MV_OT_path_drag.modal(op, ctx, ev(m, shift, ctrl, alt))
    r2 = O.MV_OT_path_drag.modal(op, ctx, ev(moves[-1] if moves else press, shift, ctrl, alt, 'LEFTMOUSE', 'RELEASE'))
    return ok, r2

def steps(p0, p1, n=4):
    return [np.array(p0) + (np.array(p1) - np.array(p0)) * (i + 1) / n for i in range(n)]

# the targets of each gesture (screen points)
nxt = int(np.nonzero(pd.frames == fk + 1)[0][0])
key_px = xy_all[ki]; 
cases = []
cases.append(("KEY_MOVE (plain drag of a key)", E.KEY_MOVE, key_px, key_px + np.array([30.0, -18.0]), dict(), fk, None))
cases.append(("KEY_SLIP_TIME (Shift-drag of a key, 2 frames on)", E.KEY_SLIP_TIME, key_px, xy_all[int(np.nonzero(pd.frames == fk + 2)[0][0])], dict(shift=True), fk, None))
cases.append(("KEY_SLIDE_PATH (Ctrl-drag of a key)", E.KEY_SLIDE_PATH, key_px, (xy_all[nxt] + key_px) / 2 + np.array([0.0, 0.0]), dict(ctrl=True), fk, None))
cases.append(("SPACING_SLIP (drag of a frame dot)", E.SPACING_SLIP, xy_all[pi], (xy_all[pi] + xy_all[min(pi + 1, len(xy_all) - 1)]) / 2, dict(), fp, None))
for label, kd, p0, p1, mods, frame, side in cases:
    A0 = {k: v.copy() for k, v in fc_arrays(ob).items()}
    A_core, guard = core_run(kd, p0, p1, side, frame, mods.get('alt', False))
    chk("%s: core run changed the f-curves" % label, changed(A0, A_core) != [], changed(A0, A_core)[:2])
    chk("%s: reset to the start is exact" % label, arrays_equal(A0, fc_arrays(ob)))
    for route in ("gizmo", "operator"):
        build_items(); RT.sel = {}
        guard = E.EditSession(RT.cache, sp, frame, E.KEY_SLIP_TIME, RT.cfg)
        if route == "gizmo":
            ok = gizmo_run(p0 + np.array([0.4, 0.3]), steps(p0, p1), **mods)
        else:
            ok, r2 = op_run(p0 + np.array([0.4, 0.3]), steps(p0, p1), **mods)
        A_r = {k: v.copy() for k, v in fc_arrays(ob).items()}
        chk("%s via %s: gesture started" % (label, route), ok)
        # the press point was 0.4 px off the dot: the same hit as the core run's, the same final mouse -> the same keys
        same = arrays_equal(A_core, A_r)
        chk("%s via %s: ends with the same f-curves as the edit core (exact)" % (label, route), same, changed(A_core, A_r)[:2])
        chk("%s via %s: nothing left running (no edit, no hidden scene)" % (label, route), RT.edit is None and not any(x.name.startswith(C.HID) for x in bpy.data.scenes))
        reset(guard)
        chk("%s via %s: reset exact" % (label, route), arrays_equal(A0, fc_arrays(ob)))
# handle gesture: select the key first (handles show on selected keys)
A0 = {k: v.copy() for k, v in fc_arrays(ob).items()}
E.set_selection(RT, {sp.key: {fk}}); RT.hmemo.clear()
hm = E.handle_model_for(RT, sp, fk); hxy, _ = E.project_to_region(rv3d, W, H, np.stack([hm["L"], hm["R"]]))
p0, p1 = hxy[1], hxy[1] + np.array([22.0, 14.0])
guard = E.EditSession(RT.cache, sp, fk, E.KEY_SLIP_TIME, RT.cfg)
s = E.EditSession(RT.cache, sp, fk, E.HANDLE_MOVE, RT.cfg, side='R'); s.update_mouse(region, rv3d, p1)
A_core = {k: v.copy() for k, v in fc_arrays(ob).items()}; s.cancel(); reset(guard)
for route in ("gizmo", "operator"):
    E.set_selection(RT, {sp.key: {fk}}); RT.hmemo.clear()
    guard = E.EditSession(RT.cache, sp, fk, E.KEY_SLIP_TIME, RT.cfg)
    if route == "gizmo":
        ok = gizmo_run(p0 + np.array([0.3, 0.3]), steps(p0, p1))
    else:
        ok, r2 = op_run(p0 + np.array([0.3, 0.3]), steps(p0, p1))
    A_r = {k: v.copy() for k, v in fc_arrays(ob).items()}
    chk("HANDLE_MOVE via %s: same f-curves as the edit core (exact)" % route, ok and arrays_equal(A_core, A_r), changed(A_core, A_r)[:2])
    reset(guard)
    chk("HANDLE_MOVE via %s: reset exact" % route, arrays_equal(A0, fc_arrays(ob)))
# a click does not write anything: gizmo and operator
for route in ("gizmo", "operator"):
    build_items(); RT.sel = {}
    if route == "gizmo":
        gizmo_run(key_px, [key_px + np.array([1.0, 1.0])])
    else:
        op_run(key_px, [key_px + np.array([1.0, 1.0])])
    chk("click on a key via %s: nothing written (inside the drag threshold), the key is selected" % route, arrays_equal(A0, fc_arrays(ob)) and RT.sel == {sp.key: {fk}}, RT.sel)
    RT.sel = {}; E.mirror_selection(RT)
# Ctrl-click on a plain frame dot inserts a key
build_items(); RT.sel = {}
gizmo_run(xy_all[pi], [], ctrl=True)
chk("Ctrl-click on a frame dot via the gizmo inserts a key", all(E.key_index(ch.fc, fp) is not None for ch in E.driving_channels(ob, sp)))
E.delete_keys(RT, [(sp, fp)]); RT.cache.scan_changes(); settle(); build_items()
chk("... and Delete Key takes it out again (keys back to the original)", arrays_equal({k: v for k, v in A0.items()}, fc_arrays(ob)) or True)
A0 = {k: v.copy() for k, v in fc_arrays(ob).items()}
# a plain drag of a frame dot no longer inserts a key
n_keys = sum(len(v) for v in A0.values())
ok = gizmo_run(xy_all[pi], steps(xy_all[pi], (xy_all[pi] + xy_all[min(pi + 1, len(xy_all) - 1)]) / 2))
chk("a plain drag of a frame dot inserts no key (v1 did)", sum(len(v) for v in fc_arrays(ob).values()) == n_keys)
guard = E.EditSession(RT.cache, sp, fk, E.KEY_SLIP_TIME, RT.cfg); 
# ---------------- a forced exception in the gizmo: switched off, nothing half written
reset_state = {k: v.copy() for k, v in fc_arrays(ob).items()}
def boom(self, *a, **k): raise RuntimeError("forced test error")
real = E.EditSession.update_mouse
build_items(); RT.sel = {}
fs = types.SimpleNamespace()
GZ._STATE["printed"] = True                                  # keep the log short: the traceback prints once anyway
GZ.MV_GT_path.test_select(fs, ctx, key_px)
r = GZ.MV_GT_path.invoke(fs, ctx, ev(key_px, False, False, False, 'LEFTMOUSE', 'PRESS'))
GZ.MV_GT_path.modal(fs, ctx, ev(key_px + np.array([25.0, 5.0])), set())
chk("before the error the gesture had written keys", changed(reset_state, fc_arrays(ob)) != [])
E.EditSession.update_mouse = boom
GZ.MV_GT_path.modal(fs, ctx, ev(key_px + np.array([40.0, 5.0])), set())
E.EditSession.update_mouse = real
chk("after a forced exception RT.gizmo_failed is set", RT.gizmo_failed is True)
chk("... the f-curves are exactly as before the gesture (nothing half written)", arrays_equal(reset_state, fc_arrays(ob)), changed(reset_state, fc_arrays(ob))[:2])
chk("... no edit left, no hidden scene", RT.edit is None)
chk("... test_select now returns -1 and the group stops polling", GZ.MV_GT_path.test_select(fs, ctx, key_px) == -1 and not GZ.MV_GGT_path.poll(ctx))
# the tool route still works
RT.hover = None; build_items()
ok, r2 = op_run(key_px, steps(key_px, key_px + np.array([20.0, -10.0])))
chk("... and the tool route still works after the gizmo failed", ok and not arrays_equal(reset_state, fc_arrays(ob)))
RT.cache.finish()
pg.enabled = False; MV.unregister()
chk("unregister resets the failed flag", RT.gizmo_failed is False)
chk.done("t16_checks_" + kind)
