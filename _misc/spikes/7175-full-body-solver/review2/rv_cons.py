"""Review 2: dump the constraints (all settings that matter for coupling) of named bones, and whether those bones are visible to the animator.
Run: bforartists.exe -b --factory-startup --python rv_cons.py -- <key> <blend path or ''> bone1 bone2 ..."""
import bpy, sys, os
HERE = os.path.dirname(os.path.abspath(__file__)); SP = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(SP, "p2")); sys.path.insert(0, SP)
from rigio import open_rig, find_armature
a = sys.argv[sys.argv.index("--") + 1:]
open_rig(a[0], a[1] or None); rig = find_armature(); pb = rig.pose.bones
for n in a[2:]:
    if n not in pb: print("MISSING", n); continue
    p = pb[n]; b = p.bone
    vis = (not b.hide) and any(c.is_visible for c in b.collections) if hasattr(b, "collections") and len(b.collections) else (not b.hide)
    print("BONE", n, "visible", vis, "collections", [c.name for c in b.collections], "shape", p.custom_shape is not None, "lockloc", tuple(p.lock_location), "lockrot", tuple(p.lock_rotation))
    for c in p.constraints:
        d = dict(type=c.type, name=c.name, infl=round(c.influence, 3), mute=c.mute, owner_space=getattr(c, "owner_space", None), target_space=getattr(c, "target_space", None),
                 sub=getattr(c, "subtarget", None))
        for k in ("mix_mode", "use_offset", "use_x", "use_y", "use_z", "invert_x", "use_limit_x", "min_x", "max_x", "min_y", "max_y", "min_z", "max_z", "use_limit_y", "use_limit_z", "euler_order"):
            if hasattr(c, k): d[k] = getattr(c, k)
        print("    ", d)
