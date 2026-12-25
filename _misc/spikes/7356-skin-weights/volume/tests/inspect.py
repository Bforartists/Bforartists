# What it is: lists meshes and armatures of the split test files (issue #7356). Read-only; never saves.
import bpy, sys, importlib
for m in ("scipy","numpy"):
    try:
        x=importlib.import_module(m); print(m, x.__version__)
    except Exception as e: print(m, "MISSING", e)
print(bpy.app.version_string)
for f in sys.argv[sys.argv.index("--")+1:]:
    bpy.ops.wm.open_mainfile(filepath=f, load_ui=False, use_scripts=False)
    print("==", f.split("\\")[-1].split("/")[-1])
    for o in bpy.data.objects:
        if o.type=="MESH" and not o.name.startswith("WGT"):
            print(" mesh", o.name, len(o.data.vertices), "dims", [round(d,3) for d in o.dimensions], "loc", [round(d,2) for d in o.matrix_world.translation], "par", o.parent and o.parent.name, "vg", len(o.vertex_groups), [mm.type for mm in o.modifiers], "hidden", o.hide_get())
        if o.type=="ARMATURE":
            print(" arm", o.name, len(o.data.bones), sum(b.use_deform for b in o.data.bones), "loc", [round(d,2) for d in o.matrix_world.translation], "scale", [round(d,3) for d in o.scale])
