import bpy
ob = bpy.data.objects["RIG BIPED Light"] if "RIG BIPED Light" in bpy.data.objects else None
import json
m = json.load(open((__import__("os").environ.get("PUPPET_WORK", ".") + "/kit/v4/code/maps/rigify__biped_light.json")))
ob = bpy.data.objects[m["armature"]]
for n in ("DEF-spine.004","ORG-spine.004","DEF-spine.006","ORG-spine.006","DEF-forearm.L","ORG-forearm.L","DEF-upper_arm.L","ORG-upper_arm.L","DEF-toe.L","ORG-toe.L","DEF-hand.L","ORG-hand.L","DEF-spine.002","ORG-spine.002"):
    pb = ob.pose.bones[n]
    print("CONS", n, "parent", pb.parent.name if pb.parent else None, [(c.type, c.name, getattr(c,'subtarget',None), round(c.influence,2)) for c in pb.constraints])
for n in ("head","neck","forearm_fk.L","hand_fk.L","toe_fk.L"):
    pb=ob.pose.bones[n]; print("CTRL", n, pb.rotation_mode, tuple(pb.lock_rotation), pb.parent.name if pb.parent else None, [(c.type,c.name) for c in pb.constraints])
