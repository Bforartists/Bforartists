import sys, os, bpy
exr, tmp = sys.argv[sys.argv.index("--")+1:][:2]
print("VERSION", bpy.app.version_string)
im = bpy.data.images.load(exr); im.use_fake_user = True
import os
print("file size", os.path.getsize(exr))
print("size before first access (loads):", tuple(im.size), "type", im.type)
print("type", im.type, "size", tuple(im.size))
try:
    im.pack(); print("pack(): returned; packed_file:", im.packed_file, "size", im.packed_file.size if im.packed_file else None)
except Exception as e: print("pack() raised:", str(e).strip()[:200])
try:
    bpy.ops.image.pack({"edit_image": im}) if False else None
except Exception as e: print(e)
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(tmp, "ml_pack.blend"))
bpy.ops.wm.open_mainfile(filepath=os.path.join(tmp, "ml_pack.blend"))
im = bpy.data.images[0]
print("after reload, size", tuple(im.size))
print("after reload: type", im.type, "packed", im.packed_file is not None, "source", im.source, "filepath", im.filepath)
