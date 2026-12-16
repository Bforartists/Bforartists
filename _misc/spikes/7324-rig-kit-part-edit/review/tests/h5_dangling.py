# SPDX-License-Identifier: GPL-2.0-or-later
"""Review H5: a source part armature that is linked into the scene (as it is in Part Edit, Test and a local drop) and refit.build_armature_part: does the build read freed
bone data? Variants: linked or not, selected or not, after a depsgraph update or not. Headless; prints one line per variant."""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rc import *
import traceback
from bfa_rigging import contract as C, refit


def load(link, select):
    with bpy.data.libraries.load(wblend("test_part_arm.blend"), link=False) as (src, dst):
        dst.objects = ["Arm FKIK"]
    o = dst.objects[0]
    if link:
        bpy.context.scene.collection.objects.link(o)
        if select:
            o.select_set(True)
            bpy.context.view_layer.objects.active = o
    return o


out = {}
for variant in ("unlinked", "linked", "linked_selected", "linked_updated", "linked_twice"):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    src = load(variant != "unlinked", variant == "linked_selected")
    if variant == "linked_updated":
        bpy.context.view_layer.update()
    c = C.read(src)
    rj = refit.joint_rest_positions(src, c["variants"][0])
    lm = {k: src.matrix_world @ p for k, p in rj.items()}
    try:
        for i in range(2 if variant == "linked_twice" else 1):
            rep = refit.build_armature_part(c, c["variants"][0]["id"], src, lm, side="L", name="Built", frame=Matrix.Identity(4))
        out[variant] = "ok: %d bones" % len(rep["bones"])
    except Exception as ex:
        out[variant] = "FAIL %s: %s" % (type(ex).__name__, str(ex)[:120])
        traceback.print_exc()
    print("VARIANT", variant, out[variant])
write_json("h5_dangling.json", out)
