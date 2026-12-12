"""T19: time per mouse move for every gesture (write + refill of the span within the 12 ms budget). -- <biped|rigify>"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
kind = args()[0]
chk = Check("T19 cost per mouse move: " + kind)
B = BONES[kind]
if kind == "rigify":
    _arm = bpy.data.objects[ARM[kind]]; bpy.context.view_layer.objects.active = _arm
    add_rotation_keys(_arm, B["fk"], [1, 8, 15, 22, 29, 36, 43])
loc_bone = B["free"]
sc, arm, pg, RT, a = boot(kind, [(ARM[kind], loc_bone, 'HEAD'), (ARM[kind], B["fk"], 'TIP')])
RT.cache.want_mesh = set(range(sc.frame_start, sc.frame_end + 1)); fill_all(RT.cache)
spL = next(s for s in RT.specs if s.point == 'HEAD'); spT = next(s for s in RT.specs if s.point == 'TIP')
res = {}
def run(label, sp, kind_, arg_fn, n=30, side='R'):
    ks = spec_keys(sp); j = 2; f = ks[j]
    guard = E.EditSession(RT.cache, sp, f if kind_ != E.SPACING_SLIP else (ks[j] + ks[j + 1]) // 2, E.KEY_SLIP_TIME, RT.cfg)
    fr = f if kind_ != E.SPACING_SLIP else (ks[j] + ks[j + 1]) // 2
    s = E.EditSession(RT.cache, sp, fr, kind_, RT.cfg, side=side)
    assert s.refusal() is None, s.refusal()
    ms = []
    for i in range(n):
        arg = arg_fn(s, i)
        t0 = time.perf_counter(); s.update(arg, budget=0.012); ms.append((time.perf_counter() - t0) * 1e3)
    pend = len(RT.cache.pending())
    s.cancel(); guard.touched = {sp.bone} if sp.kind == 'BONE' else {None}; guard.cancel(); RT.cache.fill_slice(1.0)
    res[label] = dict(mean_ms=float(np.mean(ms)), max_ms=float(np.max(ms)), span_frames=len(s._span_frames()))
    chk("%s: %.2f ms per move (max %.2f, span %d frames)" % (label, np.mean(ms), np.max(ms), len(s._span_frames())), np.mean(ms) < 60, float(np.mean(ms)))
wob = lambda i: np.array([0.06 * math.sin(i / 4.0), 0.05 * math.cos(i / 5.0), 0.04 * math.sin(i / 3.0)], np.float32)
run("key move (location)", spL, E.KEY_MOVE, lambda s, i: s.p0 + wob(i))
run("key move (tip aim)", spT, E.KEY_MOVE, lambda s, i: s.p0 + wob(i))
run("handle move (location)", spL, E.HANDLE_MOVE, lambda s, i: s.p_handle0 + wob(i))
run("handle move (tip aim)", spT, E.HANDLE_MOVE, lambda s, i: s.p_handle0 + wob(i) * 0.5)
run("slip key in time", spL, E.KEY_SLIP_TIME, lambda s, i: s.frame + (1 if i % 2 else 2))
run("slide along the path", spL, E.KEY_SLIDE_PATH, lambda s, i: s.frame + 0.5 * math.sin(i / 3.0) * 2)
run("slip spacing", spL, E.SPACING_SLIP, lambda s, i: s.frame + 0.8 * math.sin(i / 3.0))
# the hit test and the handle model per mouse move (hover)
import gfx
W, H = 1280, 720
build_items()
region = types.SimpleNamespace(width=W, height=H)
view = gfx.look_at((3, -3.4, 2.7), (0, -0.7, 0.95)); proj = gfx.persp(0.7, W / H)
rv3d = types.SimpleNamespace(perspective_matrix=proj @ view)
E.set_selection(RT, {spL.key: set(spec_keys(spL)[1:6])})
t0 = time.perf_counter()
for i in range(200): E.pick(RT, region, rv3d, (300 + i * 3 % 400, 300 + i % 200))
dt = (time.perf_counter() - t0) / 200 * 1e3
res["pick_ms"] = dt
chk("pick() with 5 selected keys: %.3f ms per mouse move" % dt, dt < 5.0, dt)
RT.hmemo.clear()
t0 = time.perf_counter()
for f in spec_keys(spL)[1:6]: E.handle_model_for(RT, spL, f)
res["handle_model_ms_each"] = (time.perf_counter() - t0) / 5 * 1e3
chk("handle model (uncached): %.2f ms per key" % res["handle_model_ms_each"], res["handle_model_ms_each"] < 20, res["handle_model_ms_each"])
save("t19_" + kind, res)
RT.cache.finish(); pg.enabled = False; MV.unregister()
chk.done("t19_checks_" + kind)
