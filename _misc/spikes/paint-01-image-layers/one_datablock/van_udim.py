import sys, bpy
bpy.ops.wm.open_mainfile(filepath=sys.argv[sys.argv.index("--")+1]); im = bpy.data.images[0]
print("VANILLA", bpy.app.version_string, im.source, [t.number for t in im.tiles], len(im.packed_files))
