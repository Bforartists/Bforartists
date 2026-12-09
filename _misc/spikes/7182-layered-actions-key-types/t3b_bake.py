# Does a re-bake overwrite GENERATED keys? Test in bg: bake_action over an existing action with a GENERATED key.
import bpy
from bpy_extras import anim_utils
bpy.ops.wm.read_factory_settings(use_empty=True)
o = bpy.data.objects.new("O", None); bpy.context.scene.collection.objects.link(o)
bpy.context.view_layer.objects.active = o
o.location=(0,0,0); o.keyframe_insert("location", index=0, frame=1, keytype='GENERATED')
o.location=(5,0,0); o.keyframe_insert("location", index=0, frame=10, keytype='GENERATED')
def types():
    a=o.animation_data.action; fc=a.layers[0].strips[0].channelbag(o.animation_data.action_slot).fcurves.find("location",index=0)
    return [(k.co[0],round(k.co[1],3),k.type) for k in fc.keyframe_points]
print("before:", types())
# insert over a GENERATED key with a plain insert
o.location=(9,0,0); o.keyframe_insert("location", index=0, frame=10)
print("plain insert over GENERATED key at 10 (default keytype):", types())
# bake_action
o.location=(0,0,0)
try:
    anim_utils.bake_action(o, action=o.animation_data.action, frames=range(1,11), bake_options=anim_utils.BakeOptions(only_selected=False, do_pose=False, do_object=True, do_visual_keying=False, do_constraint_clear=False, do_parents_clear=False, do_clean=False, do_location=True, do_rotation=False, do_scale=False, do_bbone=False, do_custom_props=False))
    print("bake_action over existing:", types())
except Exception as e:
    print("FAIL bake_action", repr(str(e)))
