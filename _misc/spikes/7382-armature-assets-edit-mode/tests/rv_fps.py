"""Review live 6 (J): real frame rate of the wizard's Try it drag. A = whole window drawn and swapped with a new drag position each time; B = simulated mouse moves, frames counted."""
import sys, os, json, math, statistics
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
try: import live_boot
except BaseException:
    import traceback; traceback.print_exc(); os._exit(1)
import live_lib as L, live_e as E, bpy
from mathutils import Vector
from bfa_rigging import wizard as Z
draws = []
def _c(): draws.append(L.perf())
def pct(v):
    v = sorted(v); return dict(n=len(v), median_ms=round(statistics.median(v), 2), p95_ms=round(v[int(.95 * (len(v) - 1))], 2), max_ms=round(v[-1], 2), fps=round(1000 / statistics.median(v), 1))
def swap(n, fn):
    out = []
    for i in range(n):
        fn(i); L.area3d()[1].tag_redraw(); t = L.perf()
        with L.override(): bpy.ops.wm.redraw_timer(type='DRAW_WIN_SWAP', iterations=1)
        out.append((L.perf() - t) * 1000)
    return pct(out[5:])
def test():
    yield L.sleep(3); yield from E.escape_splash(); yield from E.escape_splash(); yield L.sleep(.5)
    rig = next(o for o in bpy.data.objects if o.type == 'ARMATURE'); L.set_selected([rig]); yield from L.frame_on([rig], 'FRONT', height_px=300); yield L.sleep(1)
    L.OUT["bones"] = len(rig.data.bones); L.OUT["A_no_wizard"] = swap(65, lambda i: None); L.log("A no wizard", L.OUT["A_no_wizard"])
    with L.override(): bpy.ops.bfa_rig.asset_edit_mode()
    Z.set_template(json.load(open(L.ARGS[2] if len(L.ARGS) > 2 else os.path.join(L.W, "blend", "wz_leg.json")))["template"])
    while Z.step() != "try": Z.go(1)
    yield L.sleep(.6); p = Z.place_pos(Z.WZ["joints"][1]); L.screenshot("try")
    def mv(i): Z.WZ["drag"] = (1, p + Vector((.12 * math.sin(i / 5), .05, .08 * math.cos(i / 5))))
    L.OUT["A_try_drag"] = swap(65, mv); Z.WZ["drag"] = None; L.log("A drag", L.OUT["A_try_drag"])
    tt = []; keep = Z._draw
    # B: by mouse
    q = L.view_to_window(rig.matrix_world @ p); h = bpy.types.SpaceView3D.draw_handler_add(_c, (), 'WINDOW', 'POST_PIXEL')
    L.send('MOUSEMOVE', 'NOTHING', *q); yield L.sleep(.3); L.send('LEFTMOUSE', 'PRESS', *q); yield L.sleep(.3)
    L.check("the drag is on", Z.WZ.get("drag") is not None); draws.clear(); t = L.perf(); i = 0
    while L.perf() - t < 4:
        i += 1; L.send('MOUSEMOVE', 'NOTHING', q[0] + 70 * math.sin(i / 9), q[1] + 40 * math.cos(i / 9)); yield None
    d = [(b - a) * 1000 for a, b in zip(draws, draws[1:])]; L.OUT["B_mouse_drag"] = dict(pct(d), events=i, drawn=len(draws), seconds=round(L.perf() - t, 2)); L.log("B mouse", L.OUT["B_mouse_drag"]); L.screenshot("drag")
    L.send('LEFTMOUSE', 'RELEASE', *q); yield L.sleep(.3); L.check("released: the joint is back", Z.WZ.get("drag") is None)
    L.check("20 fps or more", L.OUT["B_mouse_drag"]["fps"] >= 20 and L.OUT["A_try_drag"]["fps"] >= 20)
L.run(test, limit=120)
