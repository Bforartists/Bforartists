import bpy, sys
p = sys.argv[sys.argv.index("--") + 1]
for kw in (dict(load_ui=False, use_scripts=False), dict(load_ui=True, use_scripts=False), dict(load_ui=False, use_scripts=False, display_file_selector=False)):
    try:
        bpy.ops.wm.open_mainfile(filepath=p, **kw); print("OPEN OK", kw, len(bpy.data.objects), bpy.data.version); break
    except Exception as e:
        print("OPEN FAIL", kw, str(e)[:120])
