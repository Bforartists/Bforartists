# SPDX-License-Identifier: GPL-2.0-or-later
"""B7 (headless): the test rigs of the wizard: bones, constraints, longest chain and first guess."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tcommon import *
import bfa_rigging
from bfa_rigging import contract as C
for f, obj in (("test_part_arm.blend", None), ("test_part_tail.blend", None), ("test_part_leg_rigify.blend", None), ("test_part_torso.blend", None),
               ("rv_live_dog.blend", None), ("rv_live_wing.blend", None), ("rv_live_neck.blend", None)):
    bpy.ops.wm.open_mainfile(filepath=os.path.join(W, "blend", f))
    for r in [o for o in bpy.data.objects if o.type == 'ARMATURE']:
        arm = r.data
        print("B7", f, r.name, "bones", len(arm.bones), "deform", sum(b.use_deform for b in arm.bones), "cons", sum(len(p.constraints) for p in r.pose.bones), "has_contract", C.read(r) is not None, "kit", bool(arm.get("bfa_rigging_kit")))
        chain = C.longest_chain(arm)
        print("B7   chain", [b.name for b in chain], "kind", C.guess_kind([b.name for b in arm.bones]))
        g = C.guess_from_armature(r)
        print("B7   guess", [(j["id"], j["bone"], j["end"]) for j in g["variants"][0]["joints"]])
