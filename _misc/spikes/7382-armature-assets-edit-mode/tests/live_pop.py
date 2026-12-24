# SPDX-License-Identifier: GPL-2.0-or-later
"""#7382 (live): the display popover next to Overlays opens by a click in Armature Edit Mode. -- <backend> <tag>"""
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
    L.check("Armature Edit Mode", bpy.context.mode == 'EDIT_ARMATURE')
    yield from E.click((920, 733), settle=1.0)
    L.screenshot("1_popover")


L.run(test, limit=60.0)
