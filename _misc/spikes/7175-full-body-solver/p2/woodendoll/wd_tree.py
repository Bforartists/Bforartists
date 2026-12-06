import bpy, sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))) + "/p2")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import rigio
rigio.RIGS["woodendoll"] = dict(path=os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "work", "woodendoll.blend"), kind="blend")
from rigio import open_rig, find_armature
open_rig("woodendoll"); rig = find_armature()
bones = rig.data.bones; pb = rig.pose.bones
def walk(b, d):
    p = pb[b.name]
    cons = ",".join("%s>%s%s" % (c.type[:7], getattr(c, 'subtarget', '') or '', ("/pole:" + c.pole_subtarget) if getattr(c, 'pole_subtarget', '') else '') + ("(ch%d)" % c.chain_count if c.type == 'IK' else '') for c in p.constraints)
    lk = "".join(["L" if p.lock_location[i] else "-" for i in range(3)]) + "/" + "".join(["R" if p.lock_rotation[i] else "-" for i in range(3)])
    print("T%s%s def=%d shape=%d lock=%s rot=%s head=(%.2f,%.2f,%.2f) %s" % ("  " * d, b.name, b.use_deform, p.custom_shape is not None, lk, p.rotation_mode, *b.head_local, cons))
    for c in b.children: walk(c, d + 1)
for b in bones:
    if b.parent is None: walk(b, 0)
for o in rig.animation_data.drivers if rig.animation_data else []: print("DRV", o.data_path, [(v.name, [(t.id.name if t.id else None, t.data_path, t.bone_target) for t in v.targets]) for v in o.driver.variables], o.driver.expression)
