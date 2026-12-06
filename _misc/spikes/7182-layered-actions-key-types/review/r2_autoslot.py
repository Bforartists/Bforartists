# Review: what rule picks a slot when an action is assigned? (generic_slot_for_autoassign, animrig/intern/action.cc:1359)
import bpy
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
def mk(n):
    o = bpy.data.objects.new(n, bpy.data.meshes.new(n + "Me")); sc.collection.objects.link(o); return o
def slot_of(idb):
    s = idb.animation_data.action_slot
    return s.identifier if s else None
act = bpy.data.actions.new("Shared")
s1 = act.slots.new(id_type='OBJECT', name="Char1")
s2 = act.slots.new(id_type='OBJECT', name="Char2")

# A: object name does not match any slot, no last_slot_identifier
alice = mk("Alice"); alice.animation_data_create(); alice.animation_data.action = act
print("A name mismatch (Alice):", slot_of(alice), "| last", repr(alice.animation_data.last_slot_identifier))

# B: object named like slot 2, slot 1 still unused -> is it 'first free' or 'name match'?
c2 = mk("Char2"); c2.animation_data_create(); c2.animation_data.action = act
print("B name match (Char2) while OBChar1 is free:", slot_of(c2))

# C: slot already used by another object; new object with last_slot_identifier = that slot
bob = mk("Bob"); bob.animation_data_create(); bob.animation_data.last_slot_identifier = "OBChar2"
bob.animation_data.action = act
print("C last_slot_identifier=OBChar2 (already used by Char2):", slot_of(bob), "users of OBChar2:", [u.name for u in s2.users()])

# D: object named Char1 -> OBChar1
c1 = mk("Char1"); c1.animation_data_create(); c1.animation_data.action = act
print("D name match (Char1):", slot_of(c1))

# E: keyframe_insert on an object that has the action but no slot -> new slot?
alice.location = (1, 0, 0)
print("E keyframe_insert on Alice (no slot):", alice.keyframe_insert("location", frame=1), "slot", slot_of(alice), "slots", [s.identifier for s in act.slots])

# F: action with a single typed slot, object with other name (Cube -> Suzanne design note)
act2 = bpy.data.actions.new("CubeAction"); act2.slots.new(id_type='OBJECT', name="Cube")
suz = mk("Suzanne"); suz.animation_data_create(); suz.animation_data.action = act2
print("F single typed slot OBCube, object Suzanne:", slot_of(suz))

# G: shape keys: Key datablock name, slot named after it
c1.shape_key_add(name="Basis"); c1.shape_key_add(name="Smile")
key = c1.data.shape_keys
print("Key datablock name:", key.name)
key.animation_data_create(); key.animation_data.action = act
print("G1 Key, no KEY slot yet:", slot_of(key))
key.animation_data.action = None
act.slots.new(id_type='KEY', name="Smile_key")
key.animation_data.last_slot_identifier = ""
key.animation_data.action = act
print("G2 Key, KEY slot 'KESmile_key' (name differs):", slot_of(key))
key.animation_data.action = None
act.slots.new(id_type='KEY', name=key.name)
key.animation_data.last_slot_identifier = ""
key.animation_data.action = act
print("G3 Key, KEY slot named after the Key datablock:", slot_of(key))

# H: material
mat = bpy.data.materials.new("M"); mat.animation_data_create()
act.slots.new(id_type='MATERIAL', name="M")
mat.animation_data.action = act
print("H Material 'M', slot 'MAM':", slot_of(mat))

# I: keyframe_insert on a Key with action assigned but no slot: does keying make a slot?
mat2 = bpy.data.materials.new("Other"); mat2.animation_data_create(); mat2.animation_data.action = act
print("I before keying, Material 'Other':", slot_of(mat2))
mat2.diffuse_color = (1, 0, 0, 1)
mat2.keyframe_insert("diffuse_color", frame=1)
print("I after keyframe_insert:", slot_of(mat2))
print("final slots:", [(s.identifier, s.target_id_type) for s in act.slots])
