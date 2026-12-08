import bpy, math
rig = bpy.data.objects["RC RIG BIPED Light"]; g = rig.RGC_Armature_GrupsProps[0]
def v3d():
    for w in bpy.context.window_manager.windows:
        for a in w.screen.areas:
            if a.type == 'VIEW_3D': return dict(window=w, area=a, region=next(r for r in a.regions if r.type == 'WINDOW'), space_data=a.spaces.active)
    return {}
names = [b.name for b in rig.data.bones if b.use_deform and ("leg_" in b.name or "feet" in b.name) and b.name.endswith("_L") or ("_L." in b.name and ("leg" in b.name or "feet" in b.name) and b.use_deform)]
def mats():
    bpy.context.view_layer.update(); ev = rig.evaluated_get(bpy.context.evaluated_depsgraph_get())
    return {n: (ev.matrix_world @ ev.pose.bones[n].matrix).copy() for n in names}
def diff(a, b):
    return round(max((a[k].translation - b[k].translation).length for k in a) * 1000, 2), round(max(math.degrees(a[k].to_quaternion().rotation_difference(b[k].to_quaternion()).angle) for k in a), 2)
vl = bpy.context.view_layer
for o in vl.objects: o.select_set(False)
rig.select_set(True); vl.objects.active = rig
g.leg_ik_fk_L = 1.0; rig.update_tag()
rig.pose.bones["ik_leg_L"].location = (0, 0, 0.15)
m_ik = mats(); print("deform bones tracked", len(names))
print("fk pose before snap (IK state, switch 1):", [round(x,3) for x in rig.pose.bones["fk_leg_L.002"].rotation_quaternion])
try:
    with bpy.context.temp_override(**v3d()): r = bpy.ops.rgc.properties(type="LEGS_IKAFK_L")
    print("op result", r)
except Exception as e: print("op error", str(e)[:300])
rig.update_tag(); m1 = mats()
print("switch now", g.leg_ik_fk_L, "fk_leg_L.002 q", [round(x,3) for x in rig.pose.bones["fk_leg_L.002"].rotation_quaternion], "invert", g.leg_invert_ik_fk_L)
print("deform change across the op (mm, deg):", diff(m_ik, m1))
# now switch to FK by hand without the op, from the same IK pose
g.leg_ik_fk_L = 0.0; rig.update_tag(); m2 = mats()
print("deform change when the switch is flipped by hand at the IK pose (mm, deg):", diff(m_ik, m2))
