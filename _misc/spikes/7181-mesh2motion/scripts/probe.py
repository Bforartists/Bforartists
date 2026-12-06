import bpy, sys
a = sys.argv[sys.argv.index('--')+1:]
for p in a:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=p)
    print("FILE", p)
    for o in bpy.data.objects:
        print(" obj", o.name, o.type, tuple(round(x,3) for x in o.dimensions), o.parent.name if o.parent else None)
        if o.type=='ARMATURE':
            print(" bones", len(o.data.bones), [b.name for b in o.data.bones][:80])
    for ac in bpy.data.actions:
        print(" action", ac.name, tuple(ac.frame_range), len(ac.fcurves) if hasattr(ac,'fcurves') else '?')
    print(" fps", bpy.context.scene.render.fps)
