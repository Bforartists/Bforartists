"""Review live 5: why the first click of a new window sometimes does nothing. Extra: seconds waited before the Esc for the start splash."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
try: import live_boot
except BaseException:
    import traceback; traceback.print_exc(); os._exit(1)
import live_lib as L, live_e as E, bpy, json
from bfa_rigging import wizard as Z
WAIT = float(L.ARGS[2]) if len(L.ARGS) > 2 else 3.0
n = [0]; draws = []
def _c(): draws.append(L.perf())
h = bpy.types.SpaceView3D.draw_handler_add(_c, (), 'WINDOW', 'POST_PIXEL')
def test():
    t0 = L.perf(); yield L.sleep(WAIT)
    L.log("draws before Esc", len(draws)); L.screenshot("a_before_esc")
    yield from E.escape_splash(); L.log("draws after Esc", len(draws)); L.screenshot("b_after_esc")
    rig = next(o for o in bpy.data.objects if o.type == 'ARMATURE'); L.set_selected([rig]); yield L.sleep(.3)
    yield from E.click((63, 733), settle=.8); L.screenshot("c_first_click")
    yield from E.click((100, 660), settle=1.2)
    L.check("first click opened the list and the wizard", Z.active(), wait=WAIT, draws=len(draws)); L.screenshot("d_after_pick")
    if not Z.active():
        yield from E.click((63, 733), settle=.8); L.screenshot("e_second_click"); yield from E.click((100, 660), settle=1.2)
        L.check("second try opens it", Z.active())
L.run(test, limit=90)
