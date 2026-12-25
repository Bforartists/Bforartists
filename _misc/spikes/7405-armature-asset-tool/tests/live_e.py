# SPDX-License-Identifier: GPL-2.0-or-later
"""Shared gestures of the #7382 live tests: the Add menu by clicks (positions of the menu opened at window (600, 400) of a 1300x800 window), Ctrl+Z, key taps."""
import bpy
import live_lib as L

MENU_ARMATURE = (511, 247)
MENU_ASSETS = (710, 218)
MENU_SINGLE = (700, 238)


def key(k, x=600, y=400, **kw):
    L.send(k, 'PRESS', x, y, **kw)
    yield L.sleep(0.08)
    L.send(k, 'RELEASE', x, y, **kw)
    yield L.sleep(0.5)


def click(p, settle=0.6, **kw):
    L.send('MOUSEMOVE', 'NOTHING', p[0], p[1])
    yield L.sleep(0.2)
    L.send('LEFTMOUSE', 'PRESS', p[0], p[1], **kw)
    yield L.sleep(0.1)
    L.send('LEFTMOUSE', 'RELEASE', p[0], p[1], **kw)
    yield L.sleep(settle)


def escape_splash():
    """Esc twice. A file that holds a script opens a "scripts disabled" warning ON TOP of the start splash: one Esc closed the warning only, and the test's first click then
    went into closing the splash (read for a while as a lost first click on Vulkan). With nothing left open the second Esc does nothing."""
    L.send('MOUSEMOVE', 'NOTHING', 600, 400)
    yield L.sleep(0.2)
    yield from key('ESC')
    yield from key('ESC')


def add_armature_assets():
    """Shift+A, Armature, Armature Assets, by mouse clicks"""
    L.send('MOUSEMOVE', 'NOTHING', 600, 400)
    yield L.sleep(0.3)
    yield from key('A', shift=True)
    yield L.sleep(0.4)
    yield from click(MENU_ARMATURE, settle=0.8)
    L.screenshot("add_menu_armature")
    yield from click(MENU_ASSETS, settle=1.2)
