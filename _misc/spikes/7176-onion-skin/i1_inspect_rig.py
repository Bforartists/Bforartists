import bpy
for o in bpy.data.objects:
    print(o.name,o.type,o.parent.name if o.parent else None,[ (m.type,m.name) for m in o.modifiers], len(o.data.vertices) if o.type=='MESH' else '')
rig=[o for o in bpy.data.objects if o.type=='ARMATURE'][0]
print(len(rig.data.bones), rig.animation_data, bpy.context.scene.frame_start,bpy.context.scene.frame_end, bpy.context.scene.render.fps)
print([ (b.name) for b in rig.data.bones if not b.name.startswith(('MCH','ORG','DEF'))][:80])
print(len(rig.animation_data.drivers) if rig.animation_data else 0)
print(bpy.app.version_string)
