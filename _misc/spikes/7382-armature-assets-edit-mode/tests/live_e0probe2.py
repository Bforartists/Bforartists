# SPDX-License-Identifier: GPL-2.0-or-later
"""Probe (live): Add menu > Armature submenu positions with the biped file open. -- <backend> <tag>"""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
try:
    import live_boot
except BaseException:
    import traceback; traceback.print_exc(); os._exit(1)
import live_lib as L
import bpy

def test():
    yield L.sleep(1.0)
    L.screenshot("00_start")
    L.log("regions", L.regions_info(), "mode", bpy.context.mode)
    L.send('MOUSEMOVE', 'NOTHING', 600, 400); yield L.sleep(0.2)
    L.send('ESC', 'PRESS', 600, 400); yield L.sleep(0.1); L.send('ESC', 'RELEASE', 600, 400); yield L.sleep(0.5)
    L.send('A', 'PRESS', 600, 400, shift=True); yield L.sleep(0.1); L.send('A', 'RELEASE', 600, 400, shift=True); yield L.sleep(0.8)
    L.screenshot("01_shift_a")
    for y in (560, 556, 553):
        L.send('MOUSEMOVE', 'NOTHING', 511, 800 - y); yield L.sleep(0.25)
    L.screenshot("02a_hover")
    L.send('LEFTMOUSE', 'PRESS', 511, 800 - 553); yield L.sleep(0.1); L.send('LEFTMOUSE', 'RELEASE', 511, 800 - 553); yield L.sleep(1.0)
    L.screenshot("02_armature")

L.run(test)
