import sys, os, bpy, numpy as np
tmp = sys.argv[sys.argv.index("--")+1]
print("VERSION", bpy.app.version_string)
im = bpy.data.images.new("Tiled", 256, 128, alpha=True, float_buffer=True, tiled=True)
print("source", im.source, "tiles", [t.number for t in im.tiles])
t = im.tiles[0]
print("ImageTile props:", [p.identifier for p in t.bl_rna.properties])
for n in range(1002, 1006):
    nt = im.tiles.new(tile_number=n, label="Layer %d" % (n-1001))
print("tiles", [(t.number, t.label, tuple(t.size)) for t in im.tiles])
px = np.zeros((128, 256, 4), np.float32); px[..., 0] = 1; px[..., 3] = 1
im.pixels.foreach_set(px.ravel())
print("pixels reachable through Image.pixels: len", len(im.pixels), "(one tile = %d)" % (256*128*4))
# does Image.pixels hit tile 1001 only? read back
chk = np.empty(len(im.pixels), np.float32); im.pixels.foreach_get(chk); print("tile0 readback mean R", chk.reshape(-1,4)[:,0].mean())
im.use_fake_user = True
try: im.pack(); print("pack ok, packed files:", len(im.packed_files))
except Exception as e: print("pack failed", e)
p = os.path.join(tmp, "udim.blend"); bpy.ops.wm.save_as_mainfile(filepath=p); bpy.ops.wm.open_mainfile(filepath=p)
im = bpy.data.images["Tiled"]
print("reload: source", im.source, "tiles", [t.number for t in im.tiles], "packed_files", [ (pf.filepath, pf.packed_file.size) for pf in im.packed_files])
chk = np.empty(len(im.pixels), np.float32); im.pixels.foreach_get(chk); print("tile0 after reload mean R", chk.reshape(-1,4)[:,0].mean())
