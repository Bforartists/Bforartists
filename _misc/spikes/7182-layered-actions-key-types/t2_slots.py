import bpy
def attempt(label, fn):
    try:
        r = fn(); print("PASS", label, "->", r); return r
    except Exception as e:
        print("FAIL", label, "|", repr(str(e)).strip())
bpy.ops.wm.read_factory_settings(use_empty=True)
objs = []
for n in ("Char1","Char2"):
    o = bpy.data.objects.new(n, bpy.data.meshes.new(n+"Me")); bpy.context.scene.collection.objects.link(o); objs.append(o)
o1,o2 = objs
act = bpy.data.actions.new("Shared")
s1 = attempt("slots.new OBJECT 'Char1'", lambda: act.slots.new(id_type='OBJECT', name="Char1"))
s2 = attempt("slots.new OBJECT 'Char2'", lambda: act.slots.new(id_type='OBJECT', name="Char2"))
print("slot identifiers:", [s.identifier for s in act.slots], "handles", [s.handle for s in act.slots])
# assign
o1.animation_data_create()
o1.animation_data.action = act
print("o1 after action assign: slot=", o1.animation_data.action_slot and o1.animation_data.action_slot.identifier, "handle", o1.animation_data.action_slot_handle, "last_slot_identifier", repr(o1.animation_data.last_slot_identifier))
print("o1 suitable slots:", [s.identifier for s in o1.animation_data.action_suitable_slots])
o1.animation_data.action_slot = s1
print("o1 slot set explicitly:", o1.animation_data.action_slot.identifier, o1.animation_data.last_slot_identifier)
# second object, same action
o2.animation_data_create()
o2.animation_data.action = act
print("o2 auto-pick: slot=", o2.animation_data.action_slot and o2.animation_data.action_slot.identifier, "handle", o2.animation_data.action_slot_handle, "last", repr(o2.animation_data.last_slot_identifier))
o2.animation_data.action = None
print("o2 after unassign: slot", o2.animation_data.action_slot, "last", repr(o2.animation_data.last_slot_identifier))
o2.animation_data.last_slot_identifier = "OBChar1"
o2.animation_data.action = act
print("o2 reassign with last_slot_identifier=OBChar1 -> slot", o2.animation_data.action_slot and o2.animation_data.action_slot.identifier)
attempt("o2 set slot to s1 (shared slot)", lambda: setattr(o2.animation_data, "action_slot", s1))
print("s1.users:", s1.users() if callable(getattr(s1,'users',None)) else 'n/a', "| action.users", act.users)
# keyframe each object with own slot
o2.animation_data.action_slot = s2
o1.location = (1,2,3); o2.location=(4,5,6)
o1.keyframe_insert("location", frame=1); o2.keyframe_insert("location", frame=1)
print("slots after keying:", [s.identifier for s in act.slots])
for s in act.slots:
    cb = None
    try:
        from bpy_extras import anim_utils
        cb = anim_utils.action_get_channelbag_for_slot(act, s)
    except Exception as e:
        print("FAIL anim_utils", e)
    print("  slot", s.identifier, "channelbag fcurves:", [(f.data_path,f.array_index) for f in cb.fcurves] if cb else None)
# armature object + data blocks
arm = bpy.data.armatures.new("Arm"); ao = bpy.data.objects.new("Rig", arm); bpy.context.scene.collection.objects.link(ao)
bpy.context.view_layer.objects.active = ao
bpy.ops.object.mode_set(mode='EDIT'); b = arm.edit_bones.new("b1"); b.head=(0,0,0); b.tail=(0,0,1); bpy.ops.object.mode_set(mode='OBJECT')
sa = act.slots.new(id_type='OBJECT', name="Rig")
ao.animation_data_create(); ao.animation_data.action = act; ao.animation_data.action_slot = sa
ao.pose.bones["b1"].location = (0,1,0)
attempt("pose bone keyframe_insert", lambda: ao.pose.bones["b1"].keyframe_insert("location", frame=1, group="b1"))
print("rig channelbag paths:", [f.data_path for f in anim_utils.action_get_channelbag_for_slot(act, sa).fcurves])
# shape keys: object + its shape keys in same action
me = o1.data
o1.shape_key_add(name="Basis"); sk = o1.shape_key_add(name="Smile")
key = me.shape_keys
print("Key id_type:", key.id_type, "animation_data:", key.animation_data)
key.animation_data_create()
attempt("assign same action to Key", lambda: setattr(key.animation_data, "action", act))
print("Key auto slot:", key.animation_data.action_slot and key.animation_data.action_slot.identifier, "suitable:", [(s.identifier, s.target_id_type) for s in key.animation_data.action_suitable_slots])
sk_slot = act.slots.new(id_type='KEY', name="Smile_key")
attempt("assign KEY slot to Key", lambda: setattr(key.animation_data, "action_slot", sk_slot))
attempt("assign OBJECT slot to Key (type mismatch)", lambda: setattr(key.animation_data, "action_slot", s1))
sk.value = 0.5
attempt("key_blocks keyframe_insert", lambda: sk.keyframe_insert("value", frame=1))
print("slots now:", [(s.identifier, s.target_id_type) for s in act.slots])
# material
mat = bpy.data.materials.new("M"); mat.use_nodes=False
mat.animation_data_create()
attempt("assign same action to Material", lambda: setattr(mat.animation_data, "action", act))
print("mat auto slot:", mat.animation_data.action_slot and mat.animation_data.action_slot.identifier)
msl = act.slots.new(id_type='MATERIAL', name="Mat")
attempt("assign MATERIAL slot", lambda: setattr(mat.animation_data, "action_slot", msl))
mat.diffuse_color = (1,0,0,1)
attempt("mat keyframe_insert", lambda: mat.keyframe_insert("diffuse_color", frame=1))
# legacy API
print("hasattr(action,'fcurves'):", hasattr(act, "fcurves"), "hasattr groups:", hasattr(act,"groups"))
try:
    print("len(act.fcurves) =", len(act.fcurves), [ (f.data_path, f.array_index) for f in act.fcurves])
except Exception as e: print("FAIL act.fcurves", e)
attempt("act.fcurves.new legacy", lambda: act.fcurves.new("scale", index=0))
print("is_action_legacy", act.is_action_legacy, "has id_root:", hasattr(act,"id_root"))
print("api_fcurves_attrs:", [p.identifier for p in bpy.types.Action.bl_rna.properties])
print("slot_handle int on slots:", [(s.identifier, s.handle) for s in act.slots])
