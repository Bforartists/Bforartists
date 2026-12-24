"""Probe: the wizard's tool settings bar at its steps, for button positions. -- <backend> <tag>"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
try:
    import live_boot
except BaseException:
    import traceback; traceback.print_exc(); os._exit(1)
import live_lib as L
import live_e as E
import bpy
from bfa_rigging import wizard as Z

def test():
    yield L.sleep(1.0)
    yield from E.escape_splash()
    rig = bpy.data.objects["Arm FKIK"]
    L.set_selected([rig])
    yield from L.frame_on([rig], 'FRONT', height_px=250)
    yield from E.click((63, 733), settle=0.8)
    yield from E.click((100, 660), settle=1.5)
    L.screenshot("step1")
    with L.override():
        Z.set_template("arm")
    yield L.sleep(0.8)
    L.screenshot("step2")
    with L.override():
        Z.go(4)
    yield L.sleep(0.8)
    L.screenshot("step_try")
    with L.override():
        Z.go(1)
    yield L.sleep(0.8)
    L.screenshot("step_attach")
    with L.override():
        Z.go(1)
    yield L.sleep(0.8)
    L.screenshot("step_name")
    with L.override():
        Z.leave(bpy.context)

L.run(test)
