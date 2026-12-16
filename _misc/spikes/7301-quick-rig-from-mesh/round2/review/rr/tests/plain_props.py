"""plain_props.py - runs in PLAIN Blender: the custom properties on the armature DATA of results/r4/plain_<name>.blend (t4_plain_check.py reads the object's)."""
import sys, os, bpy
a = sys.argv[sys.argv.index('--') + 1:]
bpy.ops.wm.open_mainfile(filepath=os.path.join(a[1], 'results', 'r4', 'plain_%s.blend' % a[0]))
for o in bpy.data.objects:
    if o.type == 'ARMATURE':
        print('PROPS', a[0], o.name, {k: o.data[k] for k in o.data.keys()})
