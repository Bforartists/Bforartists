# SPDX-License-Identifier: GPL-2.0-or-later
"""Review live test R6 (torso stand): unregister while the kit is on, register again (with and without a module reload), then:
is the tile there, does a drag start, does the pose library / object shelf come back. -- <backend> <tag>"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rlive as L
import bpy


def try_drag(p0, T, label):
    drop = L.drop_mod()
    n0 = L.n_invokes()
    yield from L.press_drag(p0, L.small_then(p0, T, 10))
    ok = L.n_invokes() > n0
    if ok:
        L.send('ESC', 'PRESS', *T); yield L.sleep(0.05); L.send('ESC', 'RELEASE', *T); yield L.sleep(0.2)
    L.send('LEFTMOUSE', 'RELEASE', *T); yield L.sleep(0.5)
    click = L.n_invokes() - n0 - (1 if ok else 0)
    if drop._session_handles:
        L.send('ESC', 'PRESS', *T); yield L.sleep(0.05); L.send('ESC', 'RELEASE', *T); yield L.sleep(0.3)
    L.send('MOUSEMOVE', 'NOTHING', 600, 450); yield L.sleep(0.3)
    L.log("TRY", label, ok, "click-invokes", click)
    return ok


def test():
    B = L.boot()
    wm = bpy.context.window_manager
    yield L.sleep(1.0)
    body = bpy.data.objects["BIPED Light"]
    for o in bpy.context.view_layer.objects:
        o.select_set(False)
    bpy.context.view_layer.objects.active = body
    L.send('MOUSEMOVE', 'NOTHING', 250, 500); yield L.sleep(0.2)
    L.send('LEFTMOUSE', 'PRESS', 250, 500); yield L.sleep(0.1); L.send('LEFTMOUSE', 'RELEASE', 250, 500); yield L.sleep(0.4)
    wm.bfa_rig_kit = True
    yield L.sleep(1.5)
    L.view('FRONT', [body], dist_scale=1.1); yield L.sleep(0.6)
    drop = L.drop_mod()
    sock = [s for s in drop.find_sockets(bpy.context.scene, "limb_root,digit_root") if s["bone"] == "spine_3"][0]
    T = L.to_px(sock["pos"]); p0 = L.tile()
    r = {}
    r["before"] = yield from try_drag(p0, T, "before")
    # 1: plain unregister / register
    B.unregister(); yield L.sleep(1.0)
    r["shelf_after_unregister"] = L.active_shelf()
    B.register(); yield L.sleep(0.5)
    r["kit_value_after_register"] = wm.bfa_rig_kit
    wm.bfa_rig_kit = False; yield L.sleep(0.3); wm.bfa_rig_kit = True; yield L.sleep(1.5)
    r["shelf_after_register"] = L.active_shelf()
    r["libraries"] = [l.name for l in bpy.context.preferences.filepaths.asset_libraries]
    L.note("rereg_shot", L.shot("01_after_reregister"))
    r["drag_after_register_1"] = yield from try_drag(p0, T, "rereg1")
    yield L.sleep(3.0)
    L.note("rereg_shot2", L.shot("02_after_reregister_3s"))
    r["drag_after_register_2"] = yield from try_drag(p0, T, "rereg2")
    r["drag_after_register_3"] = yield from try_drag(p0, T, "rereg3")
    # 2: unregister, reload the modules, register (a developer's reload)
    B.unregister(); yield L.sleep(0.5)
    import importlib
    B.reload_all(); importlib.reload(B)
    B.register(); yield L.sleep(0.5)
    wm.bfa_rig_kit = True; yield L.sleep(1.5)
    drop = L.drop_mod()
    r["shelf_after_reload"] = L.active_shelf()
    r["drag_after_reload"] = yield from try_drag(p0, T, "reload")
    L.note("reload_shot", L.shot("03_after_reload"))
    # 3: reload without unregister (the module state of the wrap is lost), then unregister: are the built-in polls back?
    from bfa_rigging import shelf as S0
    B.reload_all(); importlib.reload(B)
    from bfa_rigging import shelf as S1
    r["saved_after_reload_without_unregister"] = list(S1._saved.keys())
    try:
        B.unregister()
        r["unregister_after_reload"] = "ok"
    except Exception as ex:
        r["unregister_after_reload"] = repr(ex)
    yield L.sleep(0.8)
    cls = bpy.types.VIEW3D_AST_object
    r["object_poll_after"] = cls.__dict__["poll"].__func__.__qualname__
    r["object_asset_poll_after"] = cls.__dict__["asset_poll"].__func__.__qualname__
    r["shelf_end"] = L.active_shelf()
    L.note("end_shot", L.shot("04_end"))
    L.note("results", r)


L.run(test)
