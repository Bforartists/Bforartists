"""Probe a multilayer EXR in bpy. args: exr tmpdir"""
import sys, os, time
import numpy as np, bpy
exr, tmp = sys.argv[sys.argv.index("--")+1:][:2]
print("VERSION", bpy.app.version_string)
im = bpy.data.images.load(exr)
print("type", im.type, "source", im.source, "is_multiview", im.is_multiview, "size", tuple(im.size), "is_float", im.is_float, "channels", im.channels, "depth", im.depth)
n = len(im.pixels)
print("len(pixels)", n, "(expected for one RGBA:", im.size[0]*im.size[1]*4, ")")
px = np.empty(n, np.float32); im.pixels.foreach_get(px)
print("pixels sample (non-zero count)", int((px > 0).sum()), "max", px.max())
print("render_slots/has rr?", hasattr(im, "render_slots"))
# layers listing via python? try rna props
print("props with layer/pass:", [p for p in dir(im) if "layer" in p.lower() or "pass" in p.lower()])
# pack
try:
    t = time.time(); im.pack(); print("pack ok", round(time.time() - t, 2), "s", "packed_file size", im.packed_file.size if im.packed_file else None)
except Exception as e: print("pack failed:", e)
# foreach_set
try:
    px2 = np.full(n, 0.5, np.float32); im.pixels.foreach_set(px2); im.update()
    chk = np.empty(n, np.float32); im.pixels.foreach_get(chk)
    print("foreach_set -> readback mean", float(chk.mean()), "is_dirty", im.is_dirty)
except Exception as e: print("foreach_set failed:", e)
# save as blend and reload
p = os.path.join(tmp, "ml_probe.blend")
bpy.ops.wm.save_as_mainfile(filepath=p)
bpy.ops.wm.open_mainfile(filepath=p)
im = bpy.data.images[0]
print("reload: type", im.type, "packed", im.packed_file is not None, "size", tuple(im.size), "is_dirty", im.is_dirty)
chk = np.empty(len(im.pixels), np.float32); im.pixels.foreach_get(chk)
print("after reload mean", float(chk.mean()), "(0.5 would mean edit kept)")
# save_render / save to EXR
for opt in (lambda: im.save(), ):
    try: opt(); print("im.save() ok")
    except Exception as e: print("im.save() failed:", str(e).strip()[:200])
