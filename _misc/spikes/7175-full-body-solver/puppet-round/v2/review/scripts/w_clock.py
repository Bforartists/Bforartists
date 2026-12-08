"""Window clock, my own harness (no operator, no simulated events): a timer does one move (solve, and for variant a: write + one
dependency update), tags the 3D views for redraw, and the first POST_PIXEL draw callback after the move ended closes the clock.
Second clock: the same move followed by a synchronous redraw with buffer swap (wm.redraw_timer DRAW_WIN_SWAP), timed around the call.
Phases: light mesh (a), (b), nothing-changed redraw; then the mesh baked at subdivision 4 and 5 (Armature modifier only), (a) and (b).
Quits itself; hard deadline 400 s."""
import sys, os, time, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy, gpu
from gpu_extras.batch import batch_for_shader
import numpy as np
RV = "<work>/v2/review"
for p in (RV + "/frozen", RV + "/frozen/solver"): sys.path.insert(0, p)
import puppet as pp

T_START = time.perf_counter(); DEADLINE = 400.0
st = dict(post=[], phase=None, log={}, k=0, pose=None, show=False)
R = None; slv = None; sess = None; targets = None; items = None


def post(): st["post"].append(time.perf_counter())


_sh = [None]
def draw_skel():
    if not (st["show"] and st["pose"] is not None): return
    if _sh[0] is None: _sh[0] = gpu.shader.from_builtin('POLYLINE_UNIFORM_COLOR')
    S = R.S; P = st["pose"].P; co = []
    for j in range(S.N):
        p = S.parent[j]
        if p >= 0: co += [tuple(P[p]), tuple(P[j])]
    b = batch_for_shader(_sh[0], 'LINES', {"pos": co}); _sh[0].bind()
    _sh[0].uniform_float("viewportSize", gpu.state.viewport_get()[2:]); _sh[0].uniform_float("lineWidth", 4.0); _sh[0].uniform_float("color", (1, .5, 0, 1))
    b.draw(_sh[0])


def v3d():
    for w in bpy.context.window_manager.windows:
        for a in w.screen.areas:
            if a.type == 'VIEW_3D':
                for r in a.regions:
                    if r.type == 'WINDOW': return w, a, r
    return None, None, None


def tag():
    for w in bpy.context.window_manager.windows:
        for a in w.screen.areas:
            if a.type == 'VIEW_3D': a.tag_redraw()


def new_drag():
    global sess, targets, items
    R.reset_pose(None); bpy.context.view_layer.update()
    j = R.S.idx["hand_R"]; pose = R.rest_pose()
    t = np.linspace(0, 1, 41)[1:]; targets = [pose.P[j] + (R.fwd * 0.15 + R.up * 0.1) * R.height * np.sin(np.pi * x) + R.lat * -0.05 * R.height * x for x in t]
    sess = pp.DragSession(R, slv, "keep").press(pose, j); items = sess.items


PHASES = []   # (name, kind) kind: a | b | idle | swap_a | swap_b
def move_once(kind):
    t_h = time.perf_counter(); p = sess.move(targets[st["k"] % 40]); w = u = 0.0
    if kind in ("a", "swap_a"):
        w, u = sess.write_step()
    st["pose"] = p; t_e = time.perf_counter()
    return t_h, t_e, u


def tick():
    try:
        if time.perf_counter() - T_START > DEADLINE: raise RuntimeError("deadline")
        if st["phase"] is None:
            if not PHASES:
                if "680k (b) sync swap" in st["log"]: finish()
                return None
            st["phase"] = PHASES.pop(0); st["k"] = 0; st["rows"] = []; new_drag(); st["show"] = st["phase"][1] in ("b", "swap_b")
            return 0.5
        name, kind = st["phase"]
        # close the previous move's clock: first POST_PIXEL stamp after its end
        if st["rows"] and st["rows"][-1].get("t_draw") is None and kind in ("a", "b", "idle"):
            after = [x for x in st["post"] if x > st["rows"][-1]["t_e"]]
            if not after: return 0.002
            st["rows"][-1]["t_draw"] = after[0]
        if st["k"] >= 40:
            rows = st["rows"]
            if kind in ("a", "b", "idle"):
                tot = [(r["t_draw"] - r["t_h"]) * 1e3 for r in rows[5:]]; hd = [(r["t_e"] - r["t_h"]) * 1e3 for r in rows[5:]]
            else:
                tot = [r["sync_ms"] for r in rows[5:]]; hd = [(r["t_e"] - r["t_h"]) * 1e3 for r in rows[5:]]
            upd = [r["u"] * 1e3 for r in rows[5:]]
            st["log"][name] = dict(n=len(tot), total_median=float(np.median(tot)), total_p95=float(np.percentile(tot, 95)), handler_median=float(np.median(hd)),
                                   update_median=float(np.median(upd)), verts=len(bpy.data.objects[R.map["meshes"][0]].evaluated_get(bpy.context.evaluated_depsgraph_get()).data.vertices))
            print("CLOCK %-26s median %.1f ms p95 %.1f ms (handler %.1f, update %.1f) verts %d" % (name, st["log"][name]["total_median"], st["log"][name]["total_p95"],
                  st["log"][name]["handler_median"], st["log"][name]["update_median"], st["log"][name]["verts"]), flush=True)
            st["phase"] = None; return 0.3
        if kind == "idle":
            t_h = time.perf_counter(); st["rows"].append(dict(t_h=t_h, t_e=t_h, u=0.0, t_draw=None)); tag()
        elif kind in ("a", "b"):
            t_h, t_e, u = move_once(kind); st["rows"].append(dict(t_h=t_h, t_e=t_e, u=u, t_draw=None)); tag()
        else:
            t_h, t_e, u = move_once(kind); w, a, r = v3d()
            with bpy.context.temp_override(window=w, area=a, region=r):
                t0 = time.perf_counter(); bpy.ops.wm.redraw_timer(type='DRAW_WIN_SWAP', iterations=1); t1 = time.perf_counter()
            st["rows"].append(dict(t_h=t_h, t_e=t_e, u=u, sync_ms=(t1 - t_h) * 1e3))
        st["k"] += 1
        return 0.001
    except Exception as e:
        import traceback; traceback.print_exc(); finish(); return None


def bake(level):
    ob = bpy.data.objects[R.map["meshes"][0]]
    def f():
        new, old, removed, n = pp.bake_dense_mesh(ob, level); print("BAKED level", level, n, flush=True)
    return f


def finish():
    json.dump(st["log"], open(RV + "/out/w_clock.json", "w"), indent=1)
    print("DONE", flush=True)
    bpy.ops.wm.quit_blender()


def start():
    global R, slv
    R = pp.Rig(RV + "/frozen/maps/rigify__biped_light.json", RV + "/tmp"); slv = R.make_solver()
    bpy.types.SpaceView3D.draw_handler_add(post, (), 'WINDOW', 'POST_PIXEL')
    bpy.types.SpaceView3D.draw_handler_add(draw_skel, (), 'WINDOW', 'POST_VIEW')
    w, a, r = v3d()
    if a is not None:
        with bpy.context.temp_override(window=w, area=a, region=r):
            try: bpy.ops.view3d.view_all()
            except Exception: pass
    print("GPU", gpu.platform.renderer_get(), gpu.platform.backend_type_get(), "threads", bpy.app.binary_path, flush=True)
    PHASES.extend([("light idle redraw", "idle"), ("light (a) FK", "a"), ("light (b) skeleton", "b"), ("light (a) sync swap", "swap_a"), ("light (b) sync swap", "swap_b")])
    bpy.app.timers.register(tick, first_interval=3.0)
    return None


def chain_heavy():
    # appended after the light phases by a second timer that waits for them
    if st["phase"] is not None or PHASES: return 0.5
    if "light (b) sync swap" not in st["log"]: return 0.5
    if "h4" not in st:
        st["h4"] = True; bake(4)(); PHASES.extend([("170k (a) FK", "a"), ("170k (b) skeleton", "b"), ("170k (a) sync swap", "swap_a"), ("170k (b) sync swap", "swap_b")]); bpy.app.timers.register(tick, first_interval=1.0); return 1.0
    if "h5" not in st and "170k (b) sync swap" in st["log"]:
        st["h5"] = True
        # re-bake from the original mesh is not needed: subdividing the baked mesh once more gives about 4x vertices
        bake(1)(); PHASES.extend([("680k (a) FK", "a"), ("680k (b) skeleton", "b"), ("680k (a) sync swap", "swap_a"), ("680k (b) sync swap", "swap_b")]); bpy.app.timers.register(tick, first_interval=1.0); return None
    return 0.5


bpy.app.timers.register(start, first_interval=2.0)
bpy.app.timers.register(lambda: (finish(), None)[1], first_interval=DEADLINE + 10)
bpy.app.timers.register(chain_heavy, first_interval=10.0)
