import bpy, sys, os, re
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rigio import open_rig, find_armature, args
key = args()[0]; pat = re.compile(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "pat.txt")).read().strip() if os.path.exists(os.path.join(os.path.dirname(os.path.abspath(__file__)), "pat.txt")) else r"spine|hip|neck|head|torso|chest|pelvis|foot|toe|ball|hand\.L|hand_l|shoulder\.L|forearm\.L|upperarm\.L|upper_arm\.L|arm\.L|thigh\.L|shin\.L|calf\.L|leg\.L|master|root|clav|collar|L_|_l$", re.I); only_def = len(args()) > 1 and args()[1] == "def"
open_rig(key); rig = find_armature()
print("ARM", rig.name)
for b in rig.data.bones:
    if only_def and not b.use_deform: continue
    if pat.search(b.name):
        p = rig.pose.bones[b.name]
        cons = ",".join("%s>%s" % (c.type[:8], getattr(c, 'subtarget', '') or getattr(c, 'pole_subtarget', '')) for c in p.constraints)
        print("BONE %-28s par=%-24s def=%d shape=%d  head=(%.2f,%.2f,%.2f) %s" % (b.name, b.parent.name if b.parent else None, b.use_deform, p.custom_shape is not None, *b.head_local, cons[:120]))
