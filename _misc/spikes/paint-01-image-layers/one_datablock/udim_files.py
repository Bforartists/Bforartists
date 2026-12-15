"""UDIM from files: 5 tiles on disk, load as one TILED image, pack, save, reload. Also reachability from Python."""
import sys, os, bpy, numpy as np
import OpenImageIO as oiio
tmp = sys.argv[sys.argv.index("--")+1]
print("VERSION", bpy.app.version_string)
d = os.path.join(tmp, "udim"); os.makedirs(d, exist_ok=True)
for i in range(5):
    a = np.zeros((128, 256, 4), np.float32); a[..., i % 3] = 0.2 + 0.2 * i; a[..., 3] = 1
    sp = oiio.ImageSpec(256, 128, 4, oiio.FLOAT); out = oiio.ImageOutput.create(os.path.join(d, "layers.%d.exr" % (1001 + i)))
    out.open(os.path.join(d, "layers.%d.exr" % (1001 + i)), sp); out.write_image(a); out.close()
im = bpy.data.images.load(os.path.join(d, "layers.1001.exr"))
im.source = 'TILED'
print("source", im.source, "filepath", im.filepath)
im.filepath = os.path.join(d, "layers.<UDIM>.exr")
im.source = 'TILED'
print("tiles", [(t.number, tuple(t.size)) for t in im.tiles])
im.use_fake_user = True
im.reload()
print("tiles after reload", [(t.number, tuple(t.size)) for t in im.tiles])
im.pack(); print("packed files", [(pf.filepath, pf.packed_file.size) for pf in im.packed_files])
p = os.path.join(tmp, "udim_files.blend"); bpy.ops.wm.save_as_mainfile(filepath=p); bpy.ops.wm.open_mainfile(filepath=p)
im = bpy.data.images[0]
print("reload: source", im.source, "tiles", [t.number for t in im.tiles], "packed", len(im.packed_files))
px = np.empty(len(im.pixels), np.float32); im.pixels.foreach_get(px)
print("Image.pixels (tile 1001 only) mean RGB", px.reshape(-1, 4)[:, :3].mean(axis=0))
print("tile sizes", [(t.number, tuple(t.size)) for t in im.tiles])
