import bpy, sys
for p in sys.argv[sys.argv.index('--')+1:]:
    print("FILE", p)
    try:
        bpy.ops.wm.open_mainfile(filepath=p, load_ui=False)
        print(" opened OK; actions", [(a.name, tuple(a.frame_range)) for a in bpy.data.actions][:5], "objs", [(o.name,o.type) for o in bpy.data.objects][:10], "libs", [l.filepath for l in bpy.data.libraries])
    except Exception as e:
        print(" open FAIL", e)
        with bpy.data.libraries.load(p) as (df, dt):
            print(" lib actions", df.actions[:10], "objs", df.objects[:10], "armatures", df.armatures)
