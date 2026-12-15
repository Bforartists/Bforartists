"""Append / link the flat only into an EMPTY file. args: <demo.blend> <tmpdir>"""
import sys, os, bpy
src, tmp = sys.argv[sys.argv.index("--")+1:][:2]
print("VERSION", bpy.app.version_string)
print("--- append flat only into empty file")
with bpy.data.libraries.load(src, link=False) as (df, dt):
    dt.images = ["Matte_01"]
print([i.name for i in bpy.data.images])
print("--- save, reopen, link flat only from src into empty file")
bpy.ops.wm.read_factory_settings(use_empty=True)
with bpy.data.libraries.load(src, link=True) as (df, dt):
    dt.images = ["Matte_01"]
print([(i.name, i.library is not None, i.is_missing) for i in bpy.data.images])
f = bpy.data.images["Matte_01"]
print("linked flat layer0 ->", f["bfa_paint"]["layers"]["L000"]["image"])
print("--- orphan purge with flat unprotected")
bpy.ops.wm.open_mainfile(filepath=src)
bpy.data.images["Matte_01"].use_fake_user = False
bpy.data.images["Matte_01"].user_clear()
bpy.ops.outliner.orphans_purge(do_recursive=True)
print("after purge, flat without users:", [i.name for i in bpy.data.images])
print("--- purge, flat keeps fake user, layer pointers only via IDProperty")
bpy.ops.wm.open_mainfile(filepath=src)
print("layer users:", [(i.name, i.users) for i in bpy.data.images if i.name.startswith(".") or i.name[0] == "M" and "." in i.name[1:]])
