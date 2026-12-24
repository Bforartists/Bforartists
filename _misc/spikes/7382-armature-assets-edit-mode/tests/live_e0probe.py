# SPDX-License-Identifier: GPL-2.0-or-later
"""Probe (live): open the Add menu in the 3D View and screenshot it, to find the menu positions for E1. -- <backend> <tag>"""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
try:
    import live_boot
except BaseException:
    import traceback; traceback.print_exc(); os._exit(1)
import live_lib as L
import bpy

def test():
    yield from L.dismiss_splash()
    L.send('MOUSEMOVE', 'NOTHING', 600, 400); yield L.sleep(0.2)
    L.send('ESC', 'PRESS', 600, 400); yield L.sleep(0.1); L.send('ESC', 'RELEASE', 600, 400); yield L.sleep(0.6)
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    yield L.sleep(0.5)
    L.screenshot("00_start")
    L.OUT["regions"] = L.regions_info()
    L.log("regions", L.OUT["regions"])
    L.send('MOUSEMOVE', 'NOTHING', 600, 400); yield L.sleep(0.3)
    L.send('A', 'PRESS', 600, 400, shift=True); yield L.sleep(0.1); L.send('A', 'RELEASE', 600, 400, shift=True); yield L.sleep(1.0)
    L.screenshot("01_shift_a")

L.run(test)
