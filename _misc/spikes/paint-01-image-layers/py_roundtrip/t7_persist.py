# SPDX-FileCopyrightText: 2026 Bforartists Contributors
#
# SPDX-License-Identifier: GPL-2.0-or-later
# Item 4: survive save and reload
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *

mode = os.environ.get("T7_MODE", "native")   # native (the native SAVE_PRE packs, no Python handler) | nofake
reset(); s = make_scene()
bpy.ops.render.render(); bpy.ops.bfa_paint.paint_over_render()
flat = [i for i in bpy.data.images if stack_min.is_stack(i)][0]
P = stack_min.layer(flat, 1)["image"]
art = np.zeros((270, 480, 4), np.float32); art[50:100, 50:150] = (1, 0, 0, 1); art[150:200, 250:350] = (0, 0.5, 0, 0.5)
tl.set_pixels(P, art)          # paint written after the operator packed (so packed copy is stale)
tl.add_layer(flat, "Extra", art[::-1].copy(), opacity=0.5)
tl.flatten(flat)
want = {i: stack_min.get_pixels(stack_min.layer(flat, i)["image"]).copy() for i in range(3)}
want_active = int(flat["bfa_paint"]["active"])
wflat = stack_min.get_pixels(flat).copy()
name = flat.name
if mode == "nofake":
    flat.use_fake_user = False
path = os.path.join(TMP, "persist_%s.blend" % mode)
bpy.ops.wm.save_as_mainfile(filepath=path)
bpy.ops.wm.open_mainfile(filepath=path)
f2 = bpy.data.images.get(name)
print("mode", mode, "| images after reload:", [(i.name, i.users, i.use_fake_user, i.packed_file is not None) for i in bpy.data.images])
if f2 is None or not stack_min.is_stack(f2):
    rep("stack survived", False)
else:
    st = f2["bfa_paint"]
    rep("stack description back (three layers, the same active layer)", st["count"] == 3 and int(st["active"]) == want_active,
        "count %d active %d, active before saving %d" % (st["count"], st["active"], want_active))
    names = [stack_min.layer(f2, i)["name"] for i in range(3)]
    flags = [(stack_min.layer(f2, i)["reference"], stack_min.layer(f2, i)["locked"], stack_min.layer(f2, i)["opacity"]) for i in range(3)]
    rep("layer names and flags back", names == ["Render", "Paint", "Extra"] and flags[0] == (1, 1, 1.0) and flags[2][2] == 0.5, "%s %s" % (names, flags))
    for i in range(3):
        L = stack_min.layer(f2, i)["image"]
        d = np.abs(stack_min.get_pixels(L) - want[i]).max() if tuple(L.size) == (480, 270) else 9
        rep("layer %d pixels back" % i, d < 1e-6, "max diff %.3g, size %s float %s" % (d, tuple(L.size), L.is_float))
    d = np.abs(stack_min.get_pixels(f2) - wflat).max()
    rep("flat pixels back", d < 1e-6, "max diff %.3g float %s" % (d, f2.is_float))
    print("scene props", f2.get("bfa_scene"), f2.get("bfa_camera"), f2.get("bfa_frame"), "alpha_mode", f2.alpha_mode)
