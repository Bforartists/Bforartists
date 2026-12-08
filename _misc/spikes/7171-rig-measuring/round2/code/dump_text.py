import bpy, sys
a = sys.argv[sys.argv.index("--")+1:]
open(a[1],"w").write(bpy.data.texts[a[0]].as_string())
