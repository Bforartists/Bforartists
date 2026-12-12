# SPDX-License-Identifier: GPL-2.0-or-later
"""Probe: reference landmarks (spine, neck, hips, legs, feet) from the Rigify rig of each test subject. Headless, read only."""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tcommon import *
subj = args()[0]
f = "" + os.environ.get("RIG_TESTFILES", ".") + "/rigs/rigify__%s.blend" % subj
bpy.ops.wm.open_mainfile(filepath=f)
rig = [o for o in bpy.data.objects if o.type == 'ARMATURE' and o.name.startswith("RIG")][0]
M = rig.matrix_world
names = [b.name for b in rig.data.bones if b.name.startswith("DEF-")]
print("DEFNAMES", names)
out = {}
for b in rig.data.bones:
    if b.name.startswith("DEF-"):
        out[b.name] = dict(head=list(M @ b.head_local), tail=list(M @ b.tail_local))
write_json("ref_rigify_%s.json" % subj, out)
