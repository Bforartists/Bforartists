"""Probe (#7382): screenshot of the mode dropdown in Armature Edit Mode, to read its positions. -- <backend> <tag>"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
try:
    import live_boot
except BaseException:
    import traceback; traceback.print_exc(); os._exit(1)
import live_lib as L
import live_e as E
import bpy

def test():
    yield L.sleep(1.0)
    yield from E.escape_splash()
    yield from E.add_armature_assets()
    yield L.sleep(0.8)
    yield from E.click((63, 733), settle=1.0)
    L.screenshot("mode_menu")

L.run(test)
