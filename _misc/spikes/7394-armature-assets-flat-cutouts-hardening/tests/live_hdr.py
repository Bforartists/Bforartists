# SPDX-License-Identifier: GPL-2.0-or-later
"""The 3D View header after the first hands-on: unchanged script, changed script with the add-on off, add-on on; then the button beside the mode dropdown.
-- <backend> <tag> <ui scale> [narrow]"""
import sys, os
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import live_lib as L
import live_e as E
import intree_swap
import bpy
import numpy as np
import bfa_rigging

SCALE = float(L.ARGS[2])


def grab(name):
    w, a = L.area3d()
    L.send('MOUSEMOVE', 'NOTHING', 700, 300)          # no hover in the header
    yield L.sleep(0.3)
    for r in a.regions:
        r.tag_redraw()
    yield L.sleep(0.8)
    p = L.screenshot(name)
    img = bpy.data.images.load(p)
    W, H = img.size
    px = np.empty(W * H * 4, np.float32)
    img.pixels.foreach_get(px)
    bpy.data.images.remove(img)
    r = L.region(a, 'HEADER')
    return px.reshape(H, W, 4)[r.y:r.y + r.height, r.x:r.x + r.width].copy(), (r.x, r.y, r.width, r.height)


def mode(m):
    w, a = L.area3d()
    with bpy.context.temp_override(window=w, area=a, region=L.region(a, 'WINDOW')):
        bpy.ops.object.mode_set(mode=m)


def shots(tag):
    out = {}
    for m in ('OBJECT', 'EDIT', 'POSE'):
        mode(m)
        yield L.sleep(0.5)
        out[m] = yield from grab(tag + "_" + m)
    mode('OBJECT')
    yield L.sleep(0.3)
    return out


def diff(a, b):
    if a.shape != b.shape:
        return -1, None
    d = np.abs(a - b).max(axis=2) > 0.001
    if not d.any():
        return 0, None
    ys, xs = np.nonzero(d)
    return int(d.sum()), (int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max()))


def test():
    yield L.sleep(1.0)
    yield from E.escape_splash()
    bpy.context.preferences.view.ui_scale = SCALE
    yield L.sleep(0.8)
    w, a = L.area3d()
    with bpy.context.temp_override(window=w, area=a, region=L.region(a, 'WINDOW')):
        for o in list(bpy.data.objects):
            bpy.data.objects.remove(o)
        bpy.ops.object.armature_add()
    L.send('MOUSEMOVE', 'NOTHING', 5, 5)
    yield L.sleep(0.5)
    L.check("unchanged script swapped in", intree_swap.swap_back())          # loaded the same way, so that both sides register the same things
    yield L.sleep(0.8)
    stock = yield from shots("stock")
    intree_swap.SWAPPED[0] = False
    L.check("intree swap", intree_swap.swap(quiet=True))
    yield L.sleep(0.8)
    off = yield from shots("off")
    bfa_rigging.register()
    yield L.sleep(1.0)
    on = yield from shots("on")
    for m in ('OBJECT', 'EDIT', 'POSE'):
        n, box = diff(stock[m][0], off[m][0])
        L.check("header %s: changed script, add-on off = unchanged script" % m, n == 0, different=n, box=box)
    for m in ('OBJECT', 'POSE'):
        n, box = diff(stock[m][0], on[m][0])
        L.check("header %s: add-on on = unchanged" % m, n == 0, different=n, box=box)
    n, box = diff(stock['EDIT'][0], on['EDIT'][0])
    L.check("header EDIT: add-on on differs (the button)", n > 0, different=n, box=box, header=list(on['EDIT'][1]))
    # what is left of the change is one button plus what it pushes to the right: left of the change the header is the same
    mode('EDIT')
    yield L.sleep(0.5)
    hx, hy, hw, hh = on['EDIT'][1]
    bx = hx + box[0] + int(12 * SCALE)
    by = hy + hh // 2
    yield from E.click((bx, by), settle=1.2)
    from bfa_rigging import entry, partedit as P, wizard as W
    L.check("click beside the dropdown enters Asset Edit Mode", entry.in_asset_mode(), x=bx, mode=bpy.context.mode)
    lit = yield from grab("lit")
    if entry.in_asset_mode():
        n2, box2 = diff(lit[0], on['OBJECT'][0])          # Object Mode is a wider word: the button sits further right
        bx2 = hx + int(144 * SCALE)          # "Object Mode" is a longer word than "Edit Mode": the button sits further right
        L.log("lit button", box2, "click at", bx2)
        yield from E.click((bx2, by), settle=1.2)
        L.check("click again leaves it, back in Edit Mode", not entry.in_asset_mode() and bpy.context.mode == 'EDIT_ARMATURE', mode=bpy.context.mode, x=bx)
    # a mode chosen elsewhere ends the session
    bpy.context.view_layer.objects.active = next(o for o in bpy.data.objects if o.type == 'ARMATURE')
    w, a = L.area3d()
    with bpy.context.temp_override(window=w, area=a, region=L.region(a, 'WINDOW')):
        bpy.ops.bfa_rig.asset_edit_toggle()
    yield L.sleep(0.5)
    if W.active():          # the wizard hides the armature (no mode can be chosen there): go on into Asset Edit Mode itself
        w, a = L.area3d()
        with bpy.context.temp_override(window=w, area=a, region=L.region(a, 'WINDOW')):
            W.leave(bpy.context)
        yield L.sleep(0.5)
    L.screenshot("asset_mode")
    mode('POSE')
    yield L.sleep(0.8)
    L.check("another mode ends Asset Edit Mode", not entry.in_asset_mode() and bpy.context.mode == 'POSE', mode=bpy.context.mode)
    mode('EDIT')
    yield L.sleep(0.5)
    # the mode pie
    L.send('MOUSEMOVE', 'NOTHING', 600, 400)
    yield L.sleep(0.3)
    w, a = L.area3d()
    with bpy.context.temp_override(window=w, area=a, region=L.region(a, 'WINDOW')):
        bpy.ops.wm.call_menu_pie('INVOKE_DEFAULT', name="VIEW3D_MT_object_mode_pie")
    yield L.sleep(0.8)
    L.screenshot("pie")
    yield from E.key('ESC')
    # the dropdown, open
    yield from E.click((hx + box[0] - int(40 * SCALE), by), settle=0.8)
    L.screenshot("dropdown")
    yield from E.key('ESC')
    bfa_rigging.unregister()
    yield L.sleep(0.8)
    gone = yield from shots("gone")
    for m in ('OBJECT', 'EDIT', 'POSE'):
        n, bx_ = diff(stock[m][0], gone[m][0])
        L.check("header %s: add-on switched off again = unchanged script" % m, n == 0, different=n, box=bx_)


L.run(test)
