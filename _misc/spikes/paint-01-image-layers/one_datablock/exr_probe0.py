import sys, bpy
exr = sys.argv[sys.argv.index("--")+1]
im = bpy.data.images.load(exr)
for name, fn in (("none", lambda: None), ("reload", im.reload), ("update", im.update)):
    fn(); print(name, im.type, tuple(im.size), im.has_data)
try: print("frame_duration", im.frame_duration, "pixels", len(im.pixels))
except Exception as e: print(e)
# viewing in an Image editor space area gives an ImageUser
print("rna:", [p.identifier for p in im.bl_rna.properties])
