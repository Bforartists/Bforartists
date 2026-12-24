# SPDX-License-Identifier: GPL-2.0-or-later
"""Add-on off: the interface as shipped, with the changed interface script, and after the add-on was on and off again; compared pixel by pixel."""
import sys, os
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.environ["BFA_RIG_BASE"])
import live_lib as L, live_e as E, intree_swap
import bpy, numpy as np
def shots(tag, out):
    for m in ("OBJECT", "EDIT", "POSE"):
        with L.override(): bpy.ops.object.mode_set(mode=m)
        L.send('MOUSEMOVE', 'NOTHING', 500, 500); yield L.sleep(1.0); out[m] = L.screenshot(tag + "_" + m)
def px(p):
    im = bpy.data.images.load(p); a = np.array(im.pixels[:]).reshape(im.size[1], im.size[0], 4)[..., :3]; bpy.data.images.remove(im); return a
def main():
    yield L.sleep(1.0); yield from E.escape_splash()
    with L.override(): bpy.ops.object.select_all(action='DESELECT'); bpy.ops.object.armature_add()
    a, b, c, z = {}, {}, {}, {}
    yield L.sleep(.5); intree_swap.swap_back(); yield L.sleep(.8);          # the base script, swapped in the same way: re-registering alone drops what other add-ons appended
    yield from shots("0_warm", z); yield from shots("1_shipped", a); yield from shots("1b_shipped_again", z); intree_swap.SWAPPED[0] = False; intree_swap.swap(); yield L.sleep(.8); yield from shots("2_changed", b)
    import bfa_rigging; bfa_rigging.register(); yield L.sleep(.8); L.screenshot("3_on"); bfa_rigging.unregister(); yield L.sleep(.8); yield from shots("4_off_again", c)
    for m in a:
        A_ = px(a[m])
        for n, o in (("noise", z), ("changed script", b), ("on and off", c)):
            d = np.abs(A_ - px(o[m])).max(axis=2) > .02; ys, xs = np.nonzero(d); L.check("%s, %s: same pixels" % (m, n), not d.any(), different=int(d.sum()), box=[int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max())] if d.any() else None)
L.run(main)
