import bpy,sys
a=sys.argv[sys.argv.index("--")+1]
import addon_utils; addon_utils.enable("rigify"); m=bpy.data.objects[a]
print("META",a,[(b.name,m.pose.bones[b.name].rigify_type) for b in m.data.bones])
