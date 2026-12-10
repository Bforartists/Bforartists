# Reviewer regression: flatten must never wipe the flat; null layer pointer keeps the stack layered.
import bpy, numpy as np
def px(i):
    p = np.empty(i.size[0]*i.size[1]*4, np.float32); i.pixels.foreach_get(p); return p.reshape(-1,4)
def run(name, **kw):
    try:
        bpy.ops.image.bfa_layers_flatten(image=name, **kw); return "FINISHED"
    except RuntimeError as e:
        return "ERROR " + str(e).strip().replace("\n", " ")[:80]
for desc, lsize, lfloat in (("layer float, flat byte", 64, True), ("layer other size", 32, False)):
    f = bpy.data.images.new("f", 64, 64, alpha=True)
    f.pixels.foreach_set(np.tile([0.3, 0.6, 0.9, 1.0], 64*64).astype(np.float32)); f.update()
    l = bpy.data.images.new("f.l", lsize, lsize, alpha=True, float_buffer=lfloat)
    f["bfa_paint"] = {"version": 1, "active": 0, "count": 1, "layers": {"L000": {"image": l}}}
    for kw in ({}, dict(x=10, y=10, width=20, height=20)):
        r = run("f", **kw); after = px(f)[0]
        ok = r.startswith("ERROR") and np.abs(after - [0.3, 0.6, 0.9, 1.0]).max() < 0.01 and np.abs(px(f)[10*64+10] - [0.3, 0.6, 0.9, 1.0]).max() < 0.01
        print("RESULT wipe:", desc, "rect" if kw else "whole", r, "-> flat untouched:", "PASS" if ok else "FAIL")
    bpy.data.images.remove(f); bpy.data.images.remove(l)
# one visible layer unreadable among readable ones
f = bpy.data.images.new("m", 16, 16, alpha=True); f.pixels.foreach_set(np.tile([0.3, 0.6, 0.9, 1.0], 256).astype(np.float32)); f.update()
a = bpy.data.images.new("m.a", 16, 16, alpha=True); b = bpy.data.images.new("m.b", 8, 8, alpha=True)
f["bfa_paint"] = {"version": 1, "active": 0, "count": 2, "layers": {"L000": {"image": a}, "L001": {"image": b}}}
r = run("m"); print("RESULT one bad visible layer:", r, "-> flat untouched:", "PASS" if r.startswith("ERROR") and abs(px(f)[0][0] - 0.3) < 0.01 else "FAIL")
# layer image removed (null pointer): stays layered, null slot skipped
f = bpy.data.images.new("g", 8, 8, alpha=True); a = bpy.data.images.new("g.a", 8, 8, alpha=True); b = bpy.data.images.new("g.b", 8, 8, alpha=True)
a.pixels.foreach_set(np.tile([1, 0, 0, 1], 64).astype(np.float32)); a.update()
f["bfa_paint"] = {"version": 1, "active": 1, "count": 2, "layers": {"L000": {"image": a}, "L001": {"image": b}}}
bpy.data.images.remove(b)
r = run("g")
print("RESULT removed layer image: slot", f["bfa_paint"]["layers"]["L001"].get("image"), r, "flat px", np.round(px(f)[0], 2).tolist(), "->", "PASS" if r == "FINISHED" and px(f)[0][0] > 0.9 else "FAIL")
# all layers null / flat only
h = bpy.data.images.new("h", 8, 8, alpha=True); h.pixels.foreach_set(np.tile([0.3, 0.6, 0.9, 1.0], 64).astype(np.float32)); h.update()
h["bfa_paint"] = {"version": 1, "active": 0, "count": 1, "layers": {"L000": {"image": h}}}
r = run("h"); print("RESULT flat listed as its only layer:", r, "-> flat untouched:", "PASS" if r.startswith("ERROR") and abs(px(h)[0][0] - 0.3) < 0.01 else "FAIL")
