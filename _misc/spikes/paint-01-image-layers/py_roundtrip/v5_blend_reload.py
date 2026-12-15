# SPDX-FileCopyrightText: 2026 Bforartists Contributors
#
# SPDX-License-Identifier: GPL-2.0-or-later
# Round 8 point 4 (headless): what survives "save the .blend, reopen" for a layered image that was never packed or saved
# as files. Prints a table; the verdict line starts with VERDICT.
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *

reset()
s = make_scene()
bpy.ops.bfa_paint.paint_over_render()
flat = [i for i in bpy.data.images if stack_min.is_stack(i)][0]
name = flat.name
# paint a block into the Paint layer (index 1)
w, h = flat.size
a = np.zeros((h, w, 4), np.float32)
a[20:80, 30:150] = (1, 0, 0, 1)
tl.set_pixels(stack_min.layer(flat, 1)["image"], a)
stack_min.refresh()
before = {i: stack_min.get_pixels(stack_min.layer(flat, i)["image"]).copy() for i in range(stack_min.layer_count(flat))}
fb = stack_min.get_pixels(flat).copy()
d = os.path.join(TMP, "v5")
os.makedirs(d, exist_ok=True)
p = os.path.join(d, "reload.blend")
bpy.ops.wm.save_as_mainfile(filepath=p)
for i in range(stack_min.layer_count(flat)):
    im = stack_min.layer(flat, i)["image"]
    print("BEFORE layer %d image %s source=%s packed=%s dirty=%s filepath=%r" % (i, im.name, im.source, bool(im.packed_file), im.is_dirty, im.filepath))
print("BEFORE flat source=%s packed=%s dirty=%s" % (flat.source, bool(flat.packed_file), flat.is_dirty))
bpy.ops.wm.open_mainfile(filepath=p)
if not spike.registered:
    spike.register()
flat = bpy.data.images.get(name)
print("AFTER flat found:", flat is not None, "layered:", stack_min.is_stack(flat) if flat else None)
ok_all = True
for i in range(stack_min.layer_count(flat)):
    im = stack_min.layer(flat, i)["image"]
    px = stack_min.get_pixels(im) if im.size[0] else None
    same = px is not None and np.abs(px - before[i]).max() < 1e-4
    ok_all &= bool(same)
    print("AFTER layer %d image %s size=%s source=%s packed=%s has_data=%s pixels_equal=%s" % (i, im.name, tuple(im.size), im.source, bool(im.packed_file), im.has_data, same))
flat_ok = bool(flat.size[0] and np.abs(stack_min.get_pixels(flat) - fb).max() < 1e-4)
print("AFTER flat pixels equal:", flat_ok)
print("VERDICT layer pixels survive save and reopen without packing:", ok_all)
# Round 14: PASS / FAIL lines for the test tiers (lib_run.sh counts them). HEADLESS ONLY (-b): a windowed run never ends, the script does not
# quit Blender after open_mainfile (that, not a hang of the reload, was the 1200 s timeout of the old full run).
print("PASS save + reopen: every layer image and the flat have the pixels they had (%d layers)" % stack_min.layer_count(flat) if (ok_all and flat_ok) else "FAIL save + reopen: layer pixels or flat differ (layers %s, flat %s)" % (ok_all, flat_ok))
