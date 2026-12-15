"""Build the layered demo with plain bpy (FORMAT.md v1). Args after '--': dot|plain outpath"""
import sys, bpy, numpy as np
mode, out = sys.argv[sys.argv.index("--")+1:][:2]
W, H = 512, 288
prefix = "." if mode == "dot" else ""
flat = bpy.data.images.new("Matte_01", W, H, alpha=True, float_buffer=True)
flat.alpha_mode = 'PREMUL'
flat.use_fake_user = True
names = ["Sky", "Trees", "Hills", "Render", "Notes"]
grp = {}
flat_px = np.zeros((H, W, 4), np.float32)
yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
for i, n in enumerate(names):
    img = bpy.data.images.new("%sMatte_01.%s" % (prefix, n), W, H, alpha=True, float_buffer=True)
    img.alpha_mode = 'PREMUL'
    a = np.zeros((H, W, 4), np.float32)
    m = ((xx // 40 + yy // 40) % 5 == i)
    a[m] = (0.2 + 0.15 * i, 0.5, 1.0 - 0.15 * i, 1.0)
    img.pixels.foreach_set(a.ravel())
    flat_px = a + flat_px * (1 - a[..., 3:4])  # premultiplied over
    img.pack()
    img.use_fake_user = False
    grp["L%03d" % i] = {"image": img, "name": n, "visible": 1, "locked": 0, "opacity": 1.0,
                        "blend": 0, "reference": 0, "offset_x": 0, "offset_y": 0}
flat.pixels.foreach_set(flat_px.ravel())
flat["bfa_paint"] = {"version": 1, "active": 0, "count": len(names), "layers": grp}
flat.pack()
bpy.ops.wm.save_as_mainfile(filepath=out)
print("saved", out, [i.name for i in bpy.data.images])
