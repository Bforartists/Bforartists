import bpy, sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rigio import open_rig, find_armature, args
open_rig(args()[0]); rig = find_armature(); pat = args()[1]
for fc in rig.animation_data.drivers:
    if pat in fc.data_path:
        d = fc.driver
        print("DRV", fc.data_path, d.type, repr(d.expression), "valid", d.is_valid, [(v.name, v.type, [(t.id.name if t.id else None, t.data_path, t.bone_target, t.transform_type) for t in v.targets]) for v in d.variables], "value", fc.evaluate(0))
b = rig.pose.bones[args()[2]]
print("PROPS", {k: b[k] for k in b.keys() if not k.startswith('_')})
print("CONS", [(c.name, c.influence) for c in rig.pose.bones[args()[3]].constraints])
