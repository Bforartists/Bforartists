import bpy, sys, json
for o in bpy.data.objects:
    if o.type == 'ARMATURE':
        pb = o.pose.bones
        print("ARM", o.name, len(pb), "cons", sum(len(p.constraints) for p in pb), "drv", len(o.animation_data.drivers) if o.animation_data else 0, [c for c in ("ik_foot.L","foot_roll.L","ik_hand.L","ik_leg_pole.L","DEF-thigh.L") if c in pb])
    elif o.type=='MESH': print("MESH", o.name, len(o.data.vertices), [m.type for m in o.modifiers])
