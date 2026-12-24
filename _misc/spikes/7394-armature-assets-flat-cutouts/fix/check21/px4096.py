import bpy, shutil, os
H=os.path.dirname(os.path.abspath(__file__)); W=os.path.dirname(os.path.dirname(H))
bpy.ops.wm.open_mainfile(filepath=W+"/blend/perf/px_2048.blend")
for i in bpy.data.images:
    if i.size[0]: i.scale(i.size[0]*2,i.size[1]*2); i.pack()
bpy.ops.wm.save_as_mainfile(filepath=H+"/blend/px_4096.blend"); shutil.copy(W+"/blend/perf/px_2048.json",H+"/blend/px_4096.json")
