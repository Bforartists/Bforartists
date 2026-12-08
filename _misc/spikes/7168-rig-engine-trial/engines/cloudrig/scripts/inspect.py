import bpy, sys, json
A=[o for o in bpy.data.objects if o.type=='ARMATURE' and o.name.startswith('CLOUD RIG')][0]
print("ARM",A.name, len(A.data.bones))
print("TEXTS",[t.name for t in bpy.data.texts])
pb=A.pose.bones
print("PROPS",{k:pb['Properties'][k] for k in pb['Properties'].keys() if not k.startswith('_')} if 'Properties' in pb else None)
for b in pb:
    cols=[c.name for c in b.bone.collections]
    if any(x in cols for x in ('Legs IK','Legs FK','Arms IK','Arms FK','Spine','Hair','Fingers')):
        print(b.name, cols, tuple(b.lock_location), tuple(b.lock_rotation), b.rotation_mode, 'shape' if b.custom_shape else '')
print("COLLS",[(c.name,c.is_visible,len(c.bones)) for c in A.data.collections_all])
print("ANIM",A.animation_data, [a.name for a in bpy.data.actions])
for o in bpy.data.objects:
    if o.type=='MESH': print("MESH",o.name,len(o.data.vertices),[(m.type,m.name,m.show_viewport) for m in o.modifiers],o.parent)
