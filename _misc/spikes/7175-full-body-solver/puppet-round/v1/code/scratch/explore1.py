import bpy, sys, numpy as np
rig = bpy.data.objects["RIG BIPED Light"]; mesh = bpy.data.objects["RGF BIPED Light"]
pb = rig.pose.bones; vl = bpy.context.view_layer
print("rig world", np.array(rig.matrix_world).round(3).tolist())
print("mesh mods", [(m.type, m.name, m.show_viewport, m.show_render, getattr(m, 'levels', None)) for m in mesh.modifiers])
print("mesh verts", len(mesh.data.vertices), "polys", len(mesh.data.polygons))
for c in bpy.data.collections:
    print("COLL", c.name, "hide_vp", c.hide_viewport, "objs", len(c.objects), "children", [x.name for x in c.children])
def walk(lc, d=0):
    print("  " * d, "LC", lc.name, "excl", lc.exclude, "hide", lc.hide_viewport)
    for c in lc.children: walk(c, d + 1)
walk(vl.layer_collection)
print("rig visible", rig.visible_get(), "mesh visible", mesh.visible_get(), "mesh parent", mesh.parent.name, mesh.parent_type)
print("rig data collections", [(c.name, c.is_visible) for c in rig.data.collections_all][:60])
# IK_FK semantics
def pos(n): return np.array(pb[n].head)
for v in (0.0, 1.0):
    for s in "LR":
        pb["thigh_parent." + s]["IK_FK"] = v
        pb["upper_arm_parent." + s]["IK_FK"] = v
    vl.update()
    print("IK_FK", v, "ORG-foot.L head", pos("ORG-foot.L"), "foot_fk", pos("foot_fk.L"), "foot_ik", pos("foot_ik.L"), "MCH-shin_ik", pos("MCH-shin_ik.L"))
# drive FK thigh rotate 30deg about X and see which gives movement
for v in (0.0, 1.0):
    for s in "LR":
        pb["thigh_parent." + s]["IK_FK"] = v
    pb["thigh_fk.L"].rotation_quaternion = (0.966, 0.259, 0, 0)
    vl.update()
    print("IK_FK", v, "after FK rot: ORG-shin.L head", pos("ORG-shin.L"), "DEF-shin.L", pos("DEF-shin.L"))
    pb["thigh_fk.L"].rotation_quaternion = (1, 0, 0, 0)
vl.update()
# drivers of influences
for d in rig.animation_data.drivers:
    if "Copy Transforms.001" in d.data_path and "ORG-thigh.L" in d.data_path or "IK_Stretch" in str(d.driver.variables[0].targets[0].data_path) and ".L" in d.data_path:
        print("DRV", d.data_path, d.driver.type, repr(d.driver.expression), "mods", [m.type for m in d.modifiers], [ (m.coefficients if m.type=='GENERATOR' else None) for m in d.modifiers], "keyframes", len(d.keyframe_points) if hasattr(d,'keyframe_points') else None)
# ik constraint details
for n in ("MCH-shin_ik.L", "MCH-thigh_ik_target.L"):
    for c in pb[n].constraints:
        print("CON", n, c.type, c.name, getattr(c, 'target', None) and c.target.name, getattr(c, 'subtarget', ''), getattr(c, 'pole_subtarget', None), getattr(c, 'pole_angle', None), getattr(c, 'chain_count', None), c.mute, c.influence)
for n in ("MCH-forearm_ik.L",):
    for c in pb[n].constraints:
        print("CON", n, c.type, c.name, getattr(c, 'target', None) and c.target.name, getattr(c, 'subtarget', ''), getattr(c, 'pole_subtarget', None), getattr(c, 'pole_angle', None), getattr(c, 'chain_count', None), c.mute, c.influence)
for n in ("thigh_parent.L", "torso", "foot_ik.L"):
    print("PROPS", n, {k: pb[n][k] for k in pb[n].keys() if not k.startswith('_')}, "rot lock", pb[n].lock_rotation[:], "loc lock", pb[n].lock_location[:])
for n in ("MCH-foot_ik.parent.L", "MCH-hand_ik.parent.L", "MCH-torso.parent", "MCH-upper_arm_ik_target.parent.L", "MCH-thigh_ik_target.parent.L", "MCH-thigh_ik_target.L", "MCH-toe_ik_parent.L", "MCH-ROT-neck", "MCH-ROT-head", "MCH-spine", "MCH-spine.001","MCH-spine.002","MCH-spine.003", "tweak_spine", "ORG-spine", "ORG-spine.001", "ORG-spine.002", "ORG-spine.003", "DEF-spine", "DEF-spine.001", "DEF-spine.002", "DEF-spine.003", "DEF-spine.004", "DEF-spine.005", "DEF-spine.006", "DEF-pelvis.L"):
    if n not in pb: print("NOBONE", n); continue
    print("BONE", n, "par", pb[n].parent.name if pb[n].parent else None)
    for c in pb[n].constraints:
        print("    ", c.type, c.name, getattr(c, 'target', None) and c.target.name, getattr(c, 'subtarget', ''), "infl", c.influence, "mute", c.mute, [(t.target.name if t.target else None, t.subtarget, t.weight) for t in getattr(c, 'targets', [])] if c.type == 'ARMATURE' or hasattr(c, 'targets') else '')
print("tweak/others:", [b.name for b in rig.data.bones if b.name.startswith(("tweak", "MCH-spine", "MCH-pivot"))])
print("deform bones with bbone segs", [(b.name, b.bbone_segments) for b in rig.data.bones if b.use_deform][:50])
print("ik limits", [(n, pb[n].lock_ik_x, pb[n].lock_ik_y, pb[n].lock_ik_z, pb[n].use_ik_limit_x) for n in ("MCH-shin_ik.L", "MCH-thigh_ik.L") if n in pb])
