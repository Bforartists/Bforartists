"""Review 2: try File > Open on a list of files. Prints OK/FAIL per file and per load_ui setting. Nothing saved."""
import bpy, sys
files = sys.argv[sys.argv.index("--") + 1:]
for p in files:
    for kw in (dict(load_ui=False, use_scripts=False), dict(load_ui=True, use_scripts=False)):
        try:
            bpy.ops.wm.open_mainfile(filepath=p, **kw)
            arms = [o for o in bpy.data.objects if o.type == 'ARMATURE']
            print("OPEN OK  ", p, kw["load_ui"], "file version", bpy.data.version, "objects", len(bpy.data.objects), "screens", len(bpy.data.screens),
                  "armatures", [(o.name, len(o.data.bones)) for o in arms][:3], flush=True)
        except Exception as e:
            print("OPEN FAIL", p, kw["load_ui"], str(e).replace("\n", " ")[:220], flush=True)
