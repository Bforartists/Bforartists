import bpy, sys, os
dg = bpy.context.evaluated_depsgraph_get()
print("HAS_GV", hasattr(dg, "debug_relations_graphviz"), [a for a in dir(dg) if a.startswith("debug")])
out = sys.argv[sys.argv.index("--") + 1]
dg.debug_relations_graphviz(filepath=out)
print("SIZE", os.path.getsize(out))
# fake user of an action created by keyframe_insert
rig = [o for o in bpy.data.objects if o.type == 'ARMATURE' and o.name.startswith(('RIG', 'own'))][0]
pb = rig.pose.bones[0]
if rig.animation_data:
    rig.animation_data.action = None
pb.keyframe_insert("location", frame=1)
act = rig.animation_data.action
print("ACTION_FROM_KEYFRAME_INSERT", act.name, "fake_user", act.use_fake_user, "users", act.users)
