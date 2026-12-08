import bpy, re
rig = bpy.data.objects["RC RIG BIPED Light"]
def v3d():
    for w in bpy.context.window_manager.windows:
        for a in w.screen.areas:
            if a.type == 'VIEW_3D': return dict(window=w, area=a, region=next(r for r in a.regions if r.type == 'WINDOW'), space_data=a.spaces.active)
    return {}
def state():
    n = bad = 0
    for fc in rig.animation_data.drivers:
        n += 1
        try: rig.path_resolve(fc.data_path)
        except Exception: bad += 1
    return n, bad
print("before", state())
vl = bpy.context.view_layer
for o in vl.objects: o.select_set(False)
rig.select_set(True); vl.objects.active = rig
try:
    with bpy.context.temp_override(**v3d()): r = bpy.ops.rgc.properties(type="SET")
    print("SET", r)
except Exception as e: print("SET error", str(e)[:300])
print("after", state())
ac = [(pb.name, [(c.type, len(c.targets)) for c in pb.constraints if c.type == 'ARMATURE']) for pb in rig.pose.bones if pb.name in ("ik_arm_L.003", "ik_arm_L.003.001", "ik_leg_L", "ik_leg_L.005", "subeyes")]
print(ac)
