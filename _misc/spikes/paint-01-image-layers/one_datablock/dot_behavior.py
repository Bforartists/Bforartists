"""Run on a demo .blend: python args after '--': <demo.blend> <tmpdir>. Prints behaviour of dot-named layer images."""
import sys, os, bpy
src, tmp = sys.argv[sys.argv.index("--")+1:][:2]
print("VERSION", bpy.app.version_string)
print("pref show_hidden_ids default:", bpy.context.preferences.show_hidden_ids if hasattr(bpy.context.preferences, "show_hidden_ids") else "n/a")
bpy.ops.wm.open_mainfile(filepath=src)
print("images:", [(i.name, i.users, i.packed_file is not None, i.use_fake_user) for i in bpy.data.images])
flat = bpy.data.images["Matte_01"]
# collision
dup = bpy.data.images.new(".Matte_01.Sky", 8, 8)
print("collision name:", dup.name); bpy.data.images.remove(dup)
# copy of flat shares or not
c = flat.copy(); print("flat.copy name", c.name, "layer pointer same:", c["bfa_paint"]["layers"]["L000"]["image"].name)
bpy.data.images.remove(c)
# orphan purge: layers are referenced only by custom prop pointers
bpy.ops.outliner.orphans_purge(do_recursive=True)
print("after purge (flat has fake user):", [i.name for i in bpy.data.images])
# purge after dropping fake user of flat
# save/reload round trip
p = os.path.join(tmp, "rt.blend"); bpy.ops.wm.save_as_mainfile(filepath=p)
bpy.ops.wm.open_mainfile(filepath=p)
print("after save+reload:", [(i.name, i.packed_file is not None) for i in bpy.data.images])
# append only the flat from the original
with bpy.data.libraries.load(src, link=False) as (df, dt):
    print("library lists images:", list(df.images))
    dt.images = ["Matte_01"]
print("append flat only -> images now:", [i.name for i in bpy.data.images])
fl = [i for i in bpy.data.images if i.name.startswith("Matte_01") and "bfa_paint" in i]
for f in fl:
    L = f["bfa_paint"]["layers"]["L000"]["image"]
    print(" appended", f.name, "layer0 pointer ->", L.name if L else None, "library", L.library if L else None)
# link
bpy.ops.wm.open_mainfile(filepath=src)
with bpy.data.libraries.load(src, link=True) as (df, dt):
    dt.images = ["Matte_01"]
print("link flat only -> images:", [(i.name, i.library is not None) for i in bpy.data.images])
