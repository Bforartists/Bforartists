"""Review 2: list bones whose name matches a regex, with parent, head, locks and constraints.
Run: bforartists.exe -b --factory-startup --python rv_list.py -- <key> <blend path or ''> <regex>"""
import bpy, sys, os, re
HERE = os.path.dirname(os.path.abspath(__file__)); SP = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(SP, "p2")); sys.path.insert(0, SP)
from rigio import open_rig, find_armature
a = sys.argv[sys.argv.index("--") + 1:]
open_rig(a[0], a[1] or None); rig = find_armature(); pb = rig.pose.bones
pat = re.compile(a[2])
for b in rig.data.bones:
    if pat.search(b.name):
        p = pb[b.name]
        print("L %-26s par %-24s head (%.3f %.3f %.3f) deform %d shape %d lockloc %s cons %s" % (b.name, b.parent.name if b.parent else None, *b.head_local, b.use_deform, p.custom_shape is not None,
              "".join("x" if v else "." for v in p.lock_location), [(c.type, getattr(c, "subtarget", ""), round(c.influence, 2)) for c in p.constraints][:4]))
