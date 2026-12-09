import bpy
b=bpy.data.objects['rig'].data.bones[0]
print([a for a in dir(b) if 'sel' in a or 'hide' in a])
print([a for a in dir(bpy.data.objects['rig'].pose.bones[0]) if 'sel' in a or 'hide' in a])
