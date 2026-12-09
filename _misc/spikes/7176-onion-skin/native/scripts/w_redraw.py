"""Windowed check: does a fill redraw the window / fire handlers? Native kept graph vs hidden scene vs playhead.
Run (windowed, quits by itself): bforartists.exe --factory-startup --window-geometry 50 50 1000 700 --python w_redraw.py -- <char> <outjson>"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from n_common import *
key = args()[0]; outp = args()[1]
info, rig, targets, keyed = load_real(key)
sc = bpy.context.scene; R = rig.name
frames = [CUR + o for o in GHOST_OFFSETS]
cnt = dict(draw=0, dg_post=0, frame_post=0)
def draw_cb(): cnt["draw"] += 1
bpy.types.SpaceView3D.draw_handler_add(draw_cb, (), 'WINDOW', 'POST_PIXEL')
def h_dg(s, d=None): cnt["dg_post"] += 1
def h_fr(s, d=None): cnt["frame_post"] += 1
bpy.app.handlers.depsgraph_update_post.append(h_dg); bpy.app.handlers.frame_change_post.append(h_fr)
res = dict(key=key, windows=len(bpy.context.window_manager.windows))
def native():
    op("BUILD", object=R); op("FILL", object=R, mode="MESH")
def hidden():
    s2 = bpy.data.scenes.new("_ghost_tmp")
    for o in [rig] + targets: s2.collection.objects.link(o)
    for f in frames: s2.frame_set(f)
    bpy.data.scenes.remove(s2)
def playhead():
    for f in frames: sc.frame_set(f)
    sc.frame_set(CUR)
steps = [("idle", lambda: None), ("native_fill", native), ("native_fill_again", lambda: op("FILL", object=R, mode="MESH")), ("hidden_scene_fill", hidden), ("playhead_fill", playhead)]
state = dict(i=-1, phase="start", t0=0.0)
def tick():
    import time
    if state["phase"] == "start":
        state["i"] += 1
        if state["i"] >= len(steps):
            res["note"] = "redraw counts are POST_PIXEL draws of 3D View regions during the 1.5 s after the step"
            with open(outp, "w") as f: json.dump(res, f, indent=1)
            bpy.ops.wm.quit_blender(); return None
        for k in cnt: cnt[k] = 0
        steps[state["i"]][1]()
        state["phase"] = "watch"; state["t0"] = time.time()
        res.setdefault("steps", {})[steps[state["i"]][0]] = dict(immediately=dict(cnt))
        return 0.1
    if time.time() - state["t0"] > 1.5:
        res["steps"][steps[state["i"]][0]]["after_1_5s"] = dict(cnt)
        state["phase"] = "start"; return 0.5
    return 0.1
bpy.app.timers.register(tick, first_interval=3.0)
def watchdog():
    with open(outp + ".watchdog", "w") as f: f.write("timeout")
    bpy.ops.wm.quit_blender()
bpy.app.timers.register(watchdog, first_interval=100.0)
