# Part C headless test of the spike add-on. Run: bforartists.exe --factory-startup -b --python test_addon.py
import os, sys, time, zipfile, struct
import xml.etree.ElementTree as ET
import numpy as np
import bpy

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import load_addon
addon = load_addon.load()
from bfa_paint_layers_spike import stack, ora, ops, blend_np

TMP = r"D:\bfa_wt\paint-spike\tmp\py_layers"
os.makedirs(TMP, exist_ok=True)
ora.TMP_ROOT = TMP
R = []


def check(name, cond, detail=""):
    R.append(bool(cond))
    print(("PASS  " if cond else "FAIL  ") + name + ("   " + str(detail) if detail != "" else ""), flush=True)


def px(img, x, y):
    w, h = img.size
    return tuple(round(float(v), 4) for v in stack.get_pixels(img)[y, x])


def near(a, b, tol=4e-3):   # byte images quantise to 1/255
    return np.allclose(np.asarray(a, np.float32), np.asarray(b, np.float32), atol=tol)


def new_flat(name="F", w=32, h=32, color=(0.2, 0.4, 0.6, 1.0), is_float=False):
    f = bpy.data.images.new(name, w, h, alpha=True, float_buffer=is_float)
    a = np.empty((h, w, 4), np.float32); a[:] = color
    stack.set_pixels(f, a)
    return f


def paint(img, rect, rgba):
    a = stack.get_pixels(img)
    x0, y0, x1, y1 = rect
    a[y0:y1, x0:x1] = rgba
    stack.set_pixels(img, a)


def set_current(flat):
    ops._state["flat"] = flat.name
    ops._state["sig"] = None
    ops.sync(force=True)


def n_images():
    return len(bpy.data.images)


# ----------------------------------------------------------------- stack module
flat = new_flat("A", color=(0.2, 0.4, 0.6, 1.0))
stack.make_layered(flat)
check("make_layered: 1 layer, fake user, pixels copied", stack.count(flat) == 1 and flat.use_fake_user and near(px(stack.layer(flat, 0).image, 5, 5), (0.2, 0.4, 0.6, 1)))
check("layer image name convention", stack.layer(flat, 0).image.name == "A.Background", stack.layer(flat, 0).image.name)
check("layer image has 1 user (the pointer)", stack.layer(flat, 0).image.users == 1, stack.layer(flat, 0).image.users)
set_current(flat)

L1 = stack.add_layer(flat, "Red")
check("add_layer: above active, becomes active, transparent", L1.index == 1 and stack.active_index(flat) == 1 and px(L1.image, 0, 0) == (0, 0, 0, 0), px(L1.image, 0, 0))
paint(L1.image, (8, 8, 16, 16), (1, 0, 0, 1))
stack.flatten(flat)
check("flatten: red square over background", near(px(flat, 10, 10), (1, 0, 0, 1)) and near(px(flat, 2, 2), (0.2, 0.4, 0.6, 1)), (px(flat, 10, 10), px(flat, 2, 2)))

L1.set(opacity=0.5)
stack.flatten(flat)
check("flatten: 50% opacity -> (0.6,0.2,0.3)", near(px(flat, 10, 10), (0.6, 0.2, 0.3, 1)), px(flat, 10, 10))
L1.set(opacity=1.0, visible=0)
stack.flatten(flat)
check("hidden layer left out", near(px(flat, 10, 10), (0.2, 0.4, 0.6, 1)))
L1.set(visible=1, reference=1)
stack.flatten(flat)
check("reference layer left out", near(px(flat, 10, 10), (0.2, 0.4, 0.6, 1)))
L1.set(reference=0, blend=stack.ADD, opacity=0.5)
stack.flatten(flat)
check("add 50%: (0.2+0.5, 0.4, 0.6) clipped", near(px(flat, 10, 10), (0.7, 0.4, 0.6, 1)), px(flat, 10, 10))
L1.set(blend=stack.MUL, opacity=1.0)
stack.flatten(flat)
check("multiply red x bg = (0.2,0,0)", near(px(flat, 10, 10), (0.2, 0.0, 0.0, 1)), px(flat, 10, 10))
L1.set(blend=stack.MIX)

# flatten of a rectangle only
paint(flat, (0, 0, 32, 32), (0, 0, 0, 1))
stack.flatten(flat, rect=(8, 8, 12, 12))
check("flatten(rect): only the rect is written", near(px(flat, 10, 10), (1, 0, 0, 1)) and near(px(flat, 14, 14), (0, 0, 0, 1)) and near(px(flat, 2, 2), (0, 0, 0, 1)))
stack.flatten(flat)

# move
L2 = stack.add_layer(flat, "Blue")
paint(L2.image, (12, 12, 24, 24), (0, 0, 1, 1))
stack.flatten(flat)
check("blue above red: overlap blue", near(px(flat, 14, 14), (0, 0, 1, 1)))
stack.move_layer(flat, 2, -1)
stack.flatten(flat)
names = [L.name for L in stack.layers(flat)]
check("move down: order Background, Blue, Red; overlap now red; active follows", names == ["Background", "Blue", "Red"] and near(px(flat, 14, 14), (1, 0, 0, 1)) and stack.active_index(flat) == 1, (names, stack.active_index(flat)))
stack.move_layer(flat, 1, 1)
check("move up restores", [L.name for L in stack.layers(flat)] == ["Background", "Red", "Blue"] and stack.active_index(flat) == 2)
check("move out of range is a no-op", stack.move_layer(flat, 2, 1) is False)

# duplicate
n0 = n_images()
D = stack.duplicate_layer(flat, 2)
check("duplicate: new image, equal pixels, above, +1 image", D.image != stack.layer(flat, 2).image and near(px(D.image, 14, 14), (0, 0, 1, 1)) and D.index == 3 and n_images() == n0 + 1, D.name)

# merge down: flat result must not change
before = stack.get_pixels(flat).copy()
stack.flatten(flat)
before = stack.get_pixels(flat).copy()
n0 = n_images()
stack.layer(flat, 3).set(opacity=0.5)
stack.flatten(flat); before = stack.get_pixels(flat).copy()
stack.merge_down(flat, 3)
stack.flatten(flat)
after = stack.get_pixels(flat)
check("merge_down: flat result unchanged, one layer and one image less", near(before, after, 2e-3) and stack.count(flat) == 3 and n_images() == n0 - 1, np.abs(before - after).max())

# delete, locked rules
stack.layer(flat, 1).set(locked=1)
try:
    stack.remove_layer(flat, 1); check("delete refuses locked layer", False)
except stack.StackError as e:
    check("delete refuses locked layer", True, str(e))
try:
    stack.merge_down(flat, 2); check("merge_down refuses locked layer below", False)
except stack.StackError as e:
    check("merge_down refuses locked layer below", True, str(e))
stack.layer(flat, 1).set(locked=0)
red_name = stack.layer(flat, 1).image.name
stack.remove_layer(flat, 1)
check("delete: layer and its image gone, active valid", stack.count(flat) == 2 and bpy.data.images.get(red_name) is None and 0 <= stack.active_index(flat) < 2, (red_name, stack.active_index(flat)))
check("no leaked layer images (images = flat + 2 layers + cache none)", n_images() == 3, sorted(i.name for i in bpy.data.images))
try:
    stack.remove_layer(flat, 1); stack.remove_layer(flat, 0); check("cannot delete the last layer", False)
except stack.StackError as e:
    check("cannot delete the last layer", stack.count(flat) == 1, str(e))

# rebuilds keep users at 1
check("users stay 1 after many rebuilds", all(L.image.users == 1 for L in stack.layers(flat)), [L.image.users for L in stack.layers(flat)])

# make_plain
stack.add_layer(flat, "Top"); paint(stack.layer(flat, 1).image, (0, 0, 32, 32), (1, 1, 0, 1))
stack.make_plain(flat)
check("make_plain: flat keeps composite, property and layer images gone", near(px(flat, 3, 3), (1, 1, 0, 1)) and not stack.is_layered(flat) and n_images() == 1, [i.name for i in bpy.data.images])
bpy.data.images.remove(flat)

# duplicate_flat
f1 = new_flat("DF"); stack.make_layered(f1); stack.add_layer(f1, "x"); paint(stack.layer(f1, 1).image, (0, 0, 4, 4), (1, 0, 0, 1))
f2 = stack.duplicate_flat(f1)
paint(stack.layer(f2, 1).image, (0, 0, 4, 4), (0, 1, 0, 1))
check("duplicate_flat: layer images cloned, independent pixels", stack.layer(f1, 1).image != stack.layer(f2, 1).image and near(px(stack.layer(f1, 1).image, 1, 1), (1, 0, 0, 1)) and near(px(stack.layer(f2, 1).image, 1, 1), (0, 1, 0, 1)))
for f in (f1, f2):
    stack.make_plain(f, flatten_first=False); bpy.data.images.remove(f)

# float flat
ff = new_flat("FL", color=(2.0, 0.5, 0.25, 1.0), is_float=True); stack.make_layered(ff)
check("float flat: layers are float, HDR value kept", stack.layer(ff, 0).image.is_float and near(px(stack.layer(ff, 0).image, 1, 1), (2.0, 0.5, 0.25, 1)), px(stack.layer(ff, 0).image, 1, 1))
stack.make_plain(ff); bpy.data.images.remove(ff)

# size mismatch refusal
f3 = new_flat("SZ"); stack.make_layered(f3)
try:
    bad = bpy.data.images.new("bad", 16, 16); stack.add_layer(f3, image=bad); check("add_layer with wrong size image refused", False)
except stack.StackError as e:
    check("add_layer with wrong size image refused", True, str(e))
stack.make_plain(f3); bpy.data.images.remove(f3); bpy.data.images.remove(bad)

# ----------------------------------------------------------------- bring images in
f = new_flat("IN", w=32, h=32, color=(0, 0, 0, 1)); stack.make_layered(f)
src = new_flat("src64x32", w=64, h=32, color=(1, 0, 1, 1))
lay = stack.layer_from_image(f, src, "wide")
chk = stack.get_pixels(lay.image)
check("layer_from_image FIT: 64x32 -> 32x32 centred, bars transparent", near(chk[16, 16], (1, 0, 1, 1), 2e-2) and chk[2, 16, 3] == 0 and chk[30, 16, 3] == 0 and chk[8, 16, 3] > 0.99 and chk[23, 16, 3] > 0.99, (chk[16, 16], chk[2, 16], chk[8, 16]))
lay2 = stack.layer_from_image(f, src, "stretch", mode="FILL")
check("layer_from_image FILL: whole canvas opaque", stack.get_pixels(lay2.image)[..., 3].min() > 0.99)
# file
png = os.path.join(TMP, "in_file.png")
t = new_flat("tmpf", w=16, h=16, color=(0, 1, 0, 1)); t.filepath_raw = png; t.file_format = 'PNG'; t.save(); bpy.data.images.remove(t)
lay3 = stack.add_image_file(f, png)
check("add_image_file: PNG 16x16 upscaled to 32x32 green", near(px(lay3.image, 16, 16), (0, 1, 0, 1), 2e-2) and lay3.name == "in_file", (px(lay3.image, 16, 16), lay3.name))
check("add_image_file left no temp image behind", bpy.data.images.get("in_file.png") is None)
os.remove(png)
bpy.data.images.remove(src)
stack.make_plain(f); bpy.data.images.remove(f)

# ----------------------------------------------------------------- operators + mirror (headless)
f = new_flat("OP", color=(0.1, 0.1, 0.1, 1)); stack.make_layered(f); set_current(f)
wm = bpy.context.window_manager
check("mirror: 1 item after make_layered", len(wm.bfa_pl_items) == 1 and wm.bfa_pl_items[0].name == "Background")
r = bpy.ops.bfa_pl.new()
check("op new", r == {'FINISHED'} and stack.count(f) == 2 and len(wm.bfa_pl_items) == 2, r)
check("mirror is top-first; index points at active", wm.bfa_pl_items[0].name == "Layer" and wm.bfa_pl_index == 0 and wm.bfa_pl_items[0].stack_index == 1)
paint(stack.layer(f, 1).image, (0, 0, 32, 32), (1, 0, 0, 1))
wm.bfa_pl_items[0].opacity = 0.5                       # same as dragging the slider
check("mirror edit writes the property", abs(stack.layer(f, 1).opacity - 0.5) < 1e-6)
check("pending flatten scheduled by the edit", ops._state["pending_flatten"] > 0)
time.sleep(0.2); ops._tick()
check("timer tick flattened the flat image after the edit (0.55,0.05,0.05)", near(px(f, 5, 5), (0.55, 0.05, 0.05, 1)), px(f, 5, 5))
wm.bfa_pl_items[0].blend = str(stack.ADD)
check("mirror blend edit", stack.layer(f, 1).blend == stack.ADD)
wm.bfa_pl_items[0].visible = False
check("mirror visible edit", stack.layer(f, 1).visible == 0)
wm.bfa_pl_items[0].locked = True; wm.bfa_pl_items[0].reference = True
check("mirror lock/reference edit", stack.layer(f, 1).locked == 1 and stack.layer(f, 1).reference == 1)
wm.bfa_pl_items[0].locked = False; wm.bfa_pl_items[0].reference = False; wm.bfa_pl_items[0].visible = True
wm.bfa_pl_items[0].blend = str(stack.MIX)
wm.bfa_pl_index = 1                                   # click the Background row
check("mirror: clicking a row sets the active layer", stack.active_index(f) == 0)
wm.bfa_pl_index = 0
# change through the Python API from outside; the timer notices
stack.layer(f, 1).set(name="Renamed")
ops._tick()
check("external change picked up by timer sync", wm.bfa_pl_items[0].name == "Renamed")
r = bpy.ops.bfa_pl.duplicate(); check("op duplicate", r == {'FINISHED'} and stack.count(f) == 3)
r = bpy.ops.bfa_pl.move(direction='DOWN'); check("op move down", r == {'FINISHED'})
r = bpy.ops.bfa_pl.merge_down(); check("op merge_down", r == {'FINISHED'} and stack.count(f) == 2, stack.count(f))
r = bpy.ops.bfa_pl.flatten(); check("op flatten", r == {'FINISHED'})
r = bpy.ops.bfa_pl.delete(); check("op delete", r == {'FINISHED'} and stack.count(f) == 1)
try:
    r = bpy.ops.bfa_pl.delete(); check("op delete last layer reports error, cancelled", r == {'CANCELLED'}, r)
except RuntimeError as e:
    check("op delete last layer reports error (RuntimeError from operator report)", True, str(e).strip().splitlines()[-1])
# undo of a stack operation
bpy.ops.ed.undo_push(message="before new")
bpy.ops.bfa_pl.new()
bpy.ops.ed.undo_push(message="after new")
n_with = stack.count(bpy.data.images["OP"])
bpy.ops.ed.undo()
f = bpy.data.images["OP"]
ops._tick()
check("ed.undo reverts New Layer (stack count and mirror)", stack.count(f) == n_with - 1 and len(wm.bfa_pl_items) == stack.count(f), (n_with, stack.count(f), len(wm.bfa_pl_items)))

# ----------------------------------------------------------------- painting workaround (logic only)
f = bpy.data.images["OP"]
set_current(f)
stack.add_layer(f, "Paint")
ops.sync(force=True)
wm.bfa_pl_paint = f.name
Lp = stack.active_layer(f)
paint_before = px(f, 3, 3)
far_before = px(f, 20, 20)
ops.paint_tick(f)              # first tick establishes the checksum and flattens
paint(Lp.image, (0, 0, 8, 8), (0, 1, 0, 1))      # stands in for a brush stroke
changed = ops.paint_tick(f)
check("paint tick: change in active layer re-flattens the flat image", changed and near(px(f, 3, 3), (0, 1, 0, 1)) and not near(paint_before, (0, 1, 0, 1)) and near(px(f, 20, 20), far_before), (paint_before, px(f, 3, 3)))
check("paint tick: no change -> no work", ops.paint_tick(f) is False)
wm.bfa_pl_paint = ""

# ----------------------------------------------------------------- save / reload with painted generated layers
f = bpy.data.images["OP"]
Lp = stack.active_layer(f); paint(Lp.image, (0, 0, 4, 4), (1, 1, 0, 1)); stack.flatten(f)
check("before save: layer is generated and dirty", Lp.image.source == 'GENERATED' and Lp.image.is_dirty, (Lp.image.source, Lp.image.is_dirty))
p = os.path.join(TMP, "addon_save.blend")
bpy.ops.wm.save_as_mainfile(filepath=p)
bpy.ops.wm.open_mainfile(filepath=p)
addon.register() if not hasattr(bpy.types.WindowManager, "bfa_pl_items") else None
f = bpy.data.images["OP"]
Lp = stack.active_layer(f)
check("reload: painted generated layer kept its pixels (save_pre packed it)", near(px(Lp.image, 1, 1), (1, 1, 0, 1)) and near(px(f, 1, 1), (1, 1, 0, 1)), (px(Lp.image, 1, 1), px(f, 1, 1)))
check("reload: stack intact", stack.count(f) == 2 or stack.count(f) == 3, stack.count(f))

# ----------------------------------------------------------------- OpenRaster
ora_flat = new_flat("OR", w=24, h=16, color=(0.1, 0.2, 0.3, 1)); stack.make_layered(ora_flat)
Lg = stack.add_layer(ora_flat, "Green half"); paint(Lg.image, (4, 2, 14, 10), (0, 1, 0, 0.5)); Lg.set(opacity=0.8)
Lb = stack.add_layer(ora_flat, "Mul"); paint(Lb.image, (0, 0, 24, 8), (0.5, 0.5, 1.0, 1)); Lb.set(blend=stack.MUL)
Lr = stack.add_layer(ora_flat, "Ref"); paint(Lr.image, (20, 12, 24, 16), (1, 0, 0, 1)); Lr.set(reference=1, locked=1)
Lh = stack.add_layer(ora_flat, "Hidden"); paint(Lh.image, (0, 0, 3, 3), (1, 1, 1, 1)); Lh.set(visible=0)
stack.flatten(ora_flat)
pa = os.path.join(TMP, "test_export.ora")
ora.export_ora(ora_flat, pa)
with zipfile.ZipFile(pa) as z:
    infos = z.infolist(); names = [i.filename for i in infos]
    check("ora: first entry is mimetype, stored uncompressed, exact text", names[0] == "mimetype" and infos[0].compress_type == zipfile.ZIP_STORED and z.read("mimetype") == b"image/openraster", names)
    check("ora: contains stack.xml, mergedimage.png, thumbnail, data/layer0..4.png",
          {"stack.xml", "mergedimage.png", "Thumbnails/thumbnail.png"} <= set(names) and all("data/layer%d.png" % i in names for i in range(5)), names)
    root = ET.fromstring(z.read("stack.xml"))
    lay = [dict(e.attrib) for e in root.iter("layer")]
    check("ora: stack.xml canvas size and layer count", root.get("w") == "24" and root.get("h") == "16" and len(lay) == 5, root.attrib)
    check("ora: stack.xml is top first with names", [l["name"] for l in lay] == ["Hidden", "Ref", "Mul", "Green half", "Background"], [l["name"] for l in lay])
    check("ora: opacity, visibility, composite-op written", lay[3]["opacity"] == "0.8" and lay[0]["visibility"] == "hidden" and lay[2]["composite-op"] == "svg:multiply" and lay[3]["composite-op"] == "svg:src-over", lay[2:4])
    check("ora: reference written hidden with bfa-reference, locked marked", lay[1].get("bfa-reference") == "1" and lay[1]["visibility"] == "hidden" and lay[1].get("edit-locked") == "true", lay[1])
    sig = b"\x89PNG\r\n\x1a\n"
    check("ora: PNG signatures on layers, merged, thumbnail", all(z.read(n)[:8] == sig for n in names if n.endswith(".png")))
    wh = struct.unpack(">II", z.read("mergedimage.png")[16:24])
    check("ora: mergedimage.png has canvas size", wh == (24, 16), wh)
    merged_stored = [i for i in infos if i.filename.endswith(".png")]
    print("   ora zip entries:", [(i.filename, i.compress_type, i.file_size) for i in infos])
imp = ora.import_ora(pa, name="OR_back")
check("ora import: 5 layers, same names bottom first", [L.name for L in stack.layers(imp)] == [L.name for L in stack.layers(ora_flat)], [L.name for L in stack.layers(imp)])
ok_px = all(np.abs(stack.get_pixels(a.image) * np.array([1, 1, 1, 1]) - stack.get_pixels(b.image)).max() < 2.5 / 255 for a, b in zip(stack.layers(ora_flat), stack.layers(imp)))
# (alpha 0 pixels may carry different colour: compare premultiplied)
def pm(a):
    q = a.copy(); q[..., :3] *= q[..., 3:4]; return q
ok_px = all(np.abs(pm(stack.get_pixels(a.image)) - pm(stack.get_pixels(b.image))).max() < 2.5 / 255 for a, b in zip(stack.layers(ora_flat), stack.layers(imp)))
check("ora import: layer pixels equal within 1/255 (premultiplied compare)", ok_px)
sa = [(L.visible, L.locked, L.reference, round(L.opacity, 4), L.blend) for L in stack.layers(ora_flat)]
sb = [(L.visible, L.locked, L.reference, round(L.opacity, 4), L.blend) for L in stack.layers(imp)]
check("ora import: visible/locked/reference/opacity/blend restored", sa == sb, (sa, sb))
check("ora import: flat image equals original flat", np.abs(stack.get_pixels(imp) - stack.get_pixels(ora_flat)).max() < 4 / 255, np.abs(stack.get_pixels(imp) - stack.get_pixels(ora_flat)).max())
# foreign ORA: layer smaller than canvas with an offset, y from the top
tmpd = ora._tmpdir()
small = np.zeros((4, 6, 4), np.float32); small[...] = (1, 0, 0, 1)
data = ora._png_bytes(small, tmpd, "s")
pf = os.path.join(TMP, "foreign.ora")
with zipfile.ZipFile(pf, "w") as z:
    z.writestr(zipfile.ZipInfo("mimetype"), "image/openraster", compress_type=zipfile.ZIP_STORED)
    z.writestr("stack.xml", '<image w="20" h="10" version="0.0.1"><stack><layer name="r" src="data/l0.png" x="2" y="1" opacity="1.0" composite-op="svg:src-over"/></stack></image>')
    z.writestr("data/l0.png", data)
fi = ora.import_ora(pf)
a = stack.get_pixels(stack.layer(fi, 0).image)
# ORA y=1 from top, height 4 -> rows (bottom-up) 10-1-4=5 .. 8 ; x 2..7
check("ora import: foreign layer with offset is placed (x=2,y=1 from top)", a[8, 2, 3] > 0.99 and a[5, 7, 3] > 0.99 and a[9, 2, 3] == 0 and a[4, 4, 3] == 0 and a[8, 8, 3] == 0, (a[8, 2], a[9, 2]))
import shutil; shutil.rmtree(tmpd, ignore_errors=True)
for fn in (pa, pf):
    pass
leftover = [d for d in os.listdir(TMP) if d.startswith("bfa_ora_")]
check("ora: temp dirs cleaned up", not leftover, leftover)
check("ora: no temp images left in bpy.data", not [i.name for i in bpy.data.images if i.name.startswith("_ora_tmp")])

# ----------------------------------------------------------------- the nothing-else-breaks checks
check("no operator class left unregistered / registered twice", hasattr(bpy.ops.bfa_pl, "new"))
print("\n%d checks, %d passed, %d failed" % (len(R), sum(R), len(R) - sum(R)))
for p_ in ("addon_save.blend", "addon_save.blend1"):
    try: os.remove(os.path.join(TMP, p_))
    except OSError: pass
sys.exit(0 if all(R) else 1)
