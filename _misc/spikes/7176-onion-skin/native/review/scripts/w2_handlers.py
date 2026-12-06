"""Windowed: fills from a frame_change_post handler during playback, from depsgraph_update_post, from a 3D View draw
callback. Quits by itself. bforartists --factory-startup --window-geometry ... --python w2_handlers.py -- <char>"""
import sys, os, traceback
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rv_common import *

key = args()[0]
rig, targets, keyed = load_real(key)
R = rig.name
TN = [t.name for t in targets]
out = dict(key=key, steps=[])
state = dict(phase=0, t=0.0, fills=0, errors=[], fill_ms=[], in_handler=False, draws=0)


def S(name, **kw):
    kw["step"] = name; out["steps"].append(kw); print("STEP", json.dumps(kw, default=str)); sys.stdout.flush()


def fill_from(where):
    if state["in_handler"]:
        return
    state["in_handler"] = True
    try:
        a = pc()
        r = op("FILL", object=R, mode="MESH", frame=bpy.context.scene.frame_current)
        state["fill_ms"].append((pc() - a) * 1e3)
        state["fills"] += 1
        if r.get("_error"):
            state["errors"].append((where, r["_error"]))
    except Exception:
        state["errors"].append((where, traceback.format_exc()[-300:]))
    state["in_handler"] = False


def h_frame(scene, dg=None):
    if state["phase"] == 1:
        fill_from("frame_change_post")


def h_dg(scene, dg=None):
    if state["phase"] == 2:
        fill_from("depsgraph_update_post")


def draw_cb():
    state["draws"] += 1
    if state["phase"] == 3:
        fill_from("draw_callback")


bpy.app.handlers.frame_change_post.append(h_frame)
bpy.app.handlers.depsgraph_update_post.append(h_dg)
hnd = bpy.types.SpaceView3D.draw_handler_add(draw_cb, (), 'WINDOW', 'POST_VIEW')


def win_ctx():
    wm = bpy.context.window_manager
    win = wm.windows[0]
    area = next((a for a in win.screen.areas if a.type == 'VIEW_3D'), None)
    region = next((r for r in area.regions if r.type == 'WINDOW'), None) if area else None
    return bpy.context.temp_override(window=win, area=area, region=region), area


def reset(name):
    S(name, fills=state["fills"], errors=state["errors"][:3], n_errors=len(state["errors"]),
      fill_ms_median=med(state["fill_ms"]) if state["fill_ms"] else None, draws=state["draws"])
    state.update(fills=0, errors=[], fill_ms=[], draws=0)


def tick():
    p = state["phase"]
    c, area = win_ctx()
    if p == 0:
        with c:
            op("BUILD", object=R); op("FILL", object=R, mode="MESH")
            bpy.context.scene.frame_set(1)
            state["phase"] = 1; state["t"] = pc()
            bpy.ops.screen.animation_play()
        return 0.5
    if p == 1:
        if pc() - state["t"] < 4.0:
            return 0.5
        with c:
            bpy.ops.screen.animation_cancel(restore_frame=False)
        S("playback_frames_reached", frame=bpy.context.scene.frame_current)
        reset("playback_with_fill_in_frame_change_post")
        state["phase"] = 2; state["n"] = 0
        return 0.3
    if p == 2:
        if state["n"] < 12:
            r2 = bpy.data.objects[R]
            r2.pose.bones[keyed[0]].rotation_euler[0] += 0.02
            r2.update_tag(); state["n"] += 1
            return 0.15
        reset("pose_edits_with_fill_in_depsgraph_update_post")
        state["phase"] = 3; state["n"] = 0
        return 0.3
    if p == 3:
        if state["n"] < 12:
            if area:
                area.tag_redraw()
            state["n"] += 1
            return 0.15
        reset("redraws_with_fill_in_draw_callback")
        state["phase"] = 4
        return 0.3
    if p == 4:
        with c:
            sc = bpy.context.scene; sc.frame_set(CUR)
            op("FILL", object=R, mode="MESH")
            ts = [bpy.data.objects[n] for n in TN]
            d = compare(dump(R, tag="w2"), truth(ts))
            S("final_exactness", exact=maxdiff(d))
        save("w2_handlers_%s.json" % key, out)
        with c:
            bpy.ops.wm.quit_blender()
        return None


bpy.app.timers.register(tick, first_interval=2.0)


def watchdog():
    S("watchdog_timeout", phase=state["phase"])
    save("w2_handlers_%s.json" % key, out)
    bpy.ops.wm.quit_blender()


bpy.app.timers.register(watchdog, first_interval=120.0)
