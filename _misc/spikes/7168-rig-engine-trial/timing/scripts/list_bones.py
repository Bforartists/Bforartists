import bpy, sys
a = sys.argv[sys.argv.index("--") + 1:]
o = bpy.data.objects[a[0]]
print("NAMES", [b.name for b in o.pose.bones if not b.name.startswith(("DEF-","MCH","ORG"))][:400])
