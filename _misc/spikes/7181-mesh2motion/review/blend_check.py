# Review: open source animation .blend files (autoexec disabled), report library paths, whether they resolve,
# the actions held and their curve count. Never saves.
# Run: bforartists.exe -b --factory-startup --disable-autoexec --python blend_check.py -- <blend> <blend> ...
import bpy, sys, os
for p in sys.argv[sys.argv.index('--') + 1:]:
    try:
        bpy.ops.wm.open_mainfile(filepath=p, load_ui=False, use_scripts=False)
    except Exception as e:
        print('REVIEW OPENFAIL', p, e); continue
    libs = [(l.filepath, bpy.path.abspath(l.filepath, library=None), os.path.exists(bpy.path.abspath(l.filepath))) for l in bpy.data.libraries]
    acts = []
    for a in bpy.data.actions:
        n = 0
        for lay in a.layers:
            for s in lay.strips:
                for cb in s.channelbags:
                    n += len(cb.fcurves)
        acts.append((a.name, n, a.library is not None, a.use_fake_user, tuple(round(x) for x in a.frame_range)))
    arms = [(o.name, o.library is not None, o.override_library is not None,
             (o.animation_data.action.name if o.animation_data and o.animation_data.action else None),
             len(o.data.bones) if o.data else None) for o in bpy.data.objects if o.type == 'ARMATURE']
    print('REVIEW', os.path.basename(p), '| libs', libs, '| actions', acts, '| armatures', arms)
