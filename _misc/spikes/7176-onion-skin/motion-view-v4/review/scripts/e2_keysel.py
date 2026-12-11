"""E2: a path key SELECTION (writes select_control_point: the depsgraph reports the Action) must not hide the onion skins; keys_sig cost. -- walk|rigify <tag>"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from h import *
kind, tag = args()[0], args()[1]
rows = Rows("e2_keysel %s [%s]" % (kind, tag))
sc, arm, pg, sp = launch_like(kind)
win = make_win((0, 0, 1)); fill_all(); settle(win, 0.6)
ks = sorted(int(round(k)) for k in C.key_frames_of_bone(RT.cache.arms[sp.owner], sp.bone))
seen = []
for k in ks[:4]:
    RT.moving.clear()
    E.set_selection(RT, {sp.key: {k}})
    bpy.context.view_layer.update()
    seen.append((k, sorted(RT.moving), arm.name in names(win)))
rows("path key clicks (selection only): marked moving / drawn %s" % seen, all(not m and d for k, m, d in seen))
if hasattr(R, "keys_sig"):
    t0 = time.perf_counter()
    for _ in range(20):
        R.keys_sig(arm)
    rows("keys_sig(%s): %.2f ms per call (%d f-curves)" % (arm.name, (time.perf_counter() - t0) / 20 * 1e3, sum(1 for _ in C.iter_fcurves(arm))), True)
rows.done("e2_keysel_%s_%s" % (kind, tag))
pg.enabled = False
MV.unregister()
