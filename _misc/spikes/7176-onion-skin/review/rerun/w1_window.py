"""Windowed check of the real draw-handler path (POST_VIEW in a 3D View). One short run per backend.
Run: bforartists.exe --factory-startup --gpu-backend <b> --window-geometry 50 50 1280 800 char_M.blend --python w1_window.py -- <backend>
Quits by itself."""
import sys, os, time, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy, gpu
from common import *
from gcommon import *
backend = args()[0]
IMG = os.path.join(HERE, "img")
pc = time.perf_counter
out = dict(backend=backend, reported_backend=gpu.platform.backend_type_get(), renderer=gpu.platform.renderer_get())
state = dict(on=False, step=0, handle=None, calls=0, draw_ms=[])
G = {}

def fill():
    rig = bpy.data.objects["rig"]; ch = bpy.data.objects["character"]; sc = bpy.context.scene
    sc.frame_set(CUR_FRAME)
    G["fp0"] = fingerprint()
    t0 = pc()
    s2 = bpy.data.scenes.new("_ghost_tmp"); s2.collection.objects.link(rig); s2.collection.objects.link(ch)
    pos = {}
    for o in GHOST_OFFSETS:
        s2.frame_set(CUR_FRAME + o); pos[o], _ = read_world_mesh(ch.evaluated_get(s2.view_layers[0].depsgraph))
    bpy.data.scenes.remove(s2)
    out["fill_5_ghosts_ms"] = (pc() - t0) * 1e3
    _, tris = read_world_mesh(ch.evaluated_get(bpy.context.evaluated_depsgraph_get()), True)
    tris = tris.astype(np.int32)
    t0 = pc()
    G["ghosts"] = {o: tri_batch(make_vbo(pos[o]), tris) for o in GHOST_OFFSETS}
    out["build_batches_ms"] = (pc() - t0) * 1e3
    out["verts"] = len(pos[5]); G["sh"] = gpu.shader.from_builtin('UNIFORM_COLOR')

def gcol(off):
    base = (0.15, 0.45, 1.0) if off < 0 else (1.0, 0.55, 0.1)
    return base + (0.60 * (1.0 - 0.7 * abs(off) / 15.0),)

def draw_cb():
    if not state["on"]: return
    a = pc()
    sh = G["sh"]
    gpu.state.blend_set('ALPHA'); gpu.state.depth_test_set('LESS_EQUAL')
    for o in sorted(GHOST_OFFSETS, key=lambda o: -abs(o)):
        sh.bind(); sh.uniform_float("color", gcol(o))
        gpu.state.color_mask_set(False, False, False, False); gpu.state.depth_mask_set(True); G["ghosts"][o].draw(sh)
        gpu.state.color_mask_set(True, True, True, True); gpu.state.depth_mask_set(False); G["ghosts"][o].draw(sh)
    gpu.state.depth_mask_set(True); gpu.state.blend_set('NONE'); gpu.state.depth_test_set('NONE')
    state["calls"] += 1; state["draw_ms"].append((pc() - a) * 1e3)

def view3d():
    win = bpy.context.window_manager.windows[0]
    for a in win.screen.areas:
        if a.type == 'VIEW_3D':
            return win, a, [r for r in a.regions if r.type == 'WINDOW'][0]
    return win, None, None

def step():
    try:
        win, area, region = view3d()
        s = state["step"]
        if s == 0:
            out["window_size"] = (win.width, win.height); out["region_size"] = (region.width, region.height)
            fill()
            from mathutils import Euler
            r3d = area.spaces.active.region_3d
            r3d.view_perspective = 'PERSP'; r3d.view_location = (0, 0, 0.95); r3d.view_distance = 4.2
            r3d.view_rotation = Euler((1.35, 0, 0.7), 'XYZ').to_quaternion()
            area.spaces.active.overlay.show_floor = True
            state["handle"] = bpy.types.SpaceView3D.draw_handler_add(draw_cb, (), 'WINDOW', 'POST_VIEW')
            state["step"] = 1; return 1.0
        if s == 1:
            # warm up, then 100-redraw timings alternating off/on
            res = {"off": [], "on": []}
            with bpy.context.temp_override(window=win, area=area, region=region):
                for rep in range(4):
                    for on in (False, True):
                        state["on"] = on
                        bpy.ops.wm.redraw_timer(type='DRAW', iterations=5)
                        a = pc(); bpy.ops.wm.redraw_timer(type='DRAW', iterations=100); res["on" if on else "off"].append((pc() - a) * 1e3 / 100)
            out["redraw_ms_per_redraw_100x"] = res
            out["redraw_median_off"] = med(res["off"][1:]); out["redraw_median_on"] = med(res["on"][1:]); out["redraw_added_ms"] = out["redraw_median_on"] - out["redraw_median_off"]
            out["handler_calls"] = state["calls"]; out["handler_cpu_ms_median"] = med(state["draw_ms"][-200:]) if state["draw_ms"] else None
            state["on"] = True; area.tag_redraw(); state["step"] = 2; return 1.0
        if s == 2:
            with bpy.context.temp_override(window=win, area=area, region=region):
                bpy.ops.screen.screenshot_area(filepath=os.path.join(IMG, "win_%s_ghosts.png" % backend))
            state["on"] = False; area.tag_redraw(); state["step"] = 3; return 1.0
        if s == 3:
            with bpy.context.temp_override(window=win, area=area, region=region):
                bpy.ops.screen.screenshot_area(filepath=os.path.join(IMG, "win_%s_noghosts.png" % backend))
            fp1 = fingerprint()
            out["fingerprint_diff"] = [(k, str(a)[:100], str(b)[:100]) for k, a, b in fp_diff(G["fp0"], fp1)]
            bpy.types.SpaceView3D.draw_handler_remove(state["handle"], 'WINDOW')
            state["handle"] = None
            calls_before = state["calls"]; state["on"] = True
            with bpy.context.temp_override(window=win, area=area, region=region):
                bpy.ops.wm.redraw_timer(type='DRAW', iterations=3)
            out["handler_calls_after_removal"] = state["calls"] - calls_before
            save_result("w1_" + backend, out)
            bpy.ops.wm.quit_blender(); return None
    except Exception as e:
        import traceback; traceback.print_exc()
        out["error"] = repr(e); save_result("w1_" + backend, out)
        bpy.ops.wm.quit_blender(); return None
bpy.app.timers.register(step, first_interval=3.0)
def failsafe():
    out["failsafe"] = True; save_result("w1_" + backend, out); bpy.ops.wm.quit_blender()
bpy.app.timers.register(failsafe, first_interval=50.0)
