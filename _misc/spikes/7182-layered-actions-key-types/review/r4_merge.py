# Review: do merge / move-slot operators ever create a 2nd layer or strip? Run anim.merge_animation and separate_slots.
import bpy
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
objs = []
for n in ("A", "B", "C"):
    o = bpy.data.objects.new(n, None); sc.collection.objects.link(o); objs.append(o)
    o.location = (len(objs), 0, 0); o.keyframe_insert("location", frame=1)
    o.location = (len(objs) * 10, 0, 0); o.keyframe_insert("location", frame=10)
a, b, c = objs
def info(act):
    return (act.name, len(act.layers), [len(l.strips) for l in act.layers], [s.identifier for s in act.slots])
print("before:", [info(o.animation_data.action) for o in objs])
for o in objs: o.select_set(True)
bpy.context.view_layer.objects.active = a
with bpy.context.temp_override(active_object=a, selected_objects=objs):
    print("merge_animation ->", bpy.ops.anim.merge_animation())
act = a.animation_data.action
print("after merge:", info(act), "| B uses", b.animation_data.action.name, b.animation_data.action_slot.identifier)
sc.frame_set(10)
print("values at 10 after merge:", [round(o.matrix_world.translation.x, 2) for o in objs])
with bpy.context.temp_override(active_object=a, selected_objects=[a]):
    print("separate_slots ->", bpy.ops.anim.separate_slots())
print("after separate:", [info(o.animation_data.action) for o in objs])
print("all actions:", [info(x) for x in bpy.data.actions])
