"""common.py - helpers for the headless tests of bfa_quick_rig (run inside Bforartists with bpy).
Paths, opening a test mesh, selecting its objects, registering the add-on from the work folder, dumping a rig to JSON."""
import os, sys, json
import numpy as np

WORK = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
STAGE1 = os.path.normpath(os.path.join(WORK, '..'))
SETS = {'orig': os.path.join(STAGE1, 'meshes', 'out'), 'heldout': os.path.join(STAGE1, 'methods', 'review', 'heldout', 'out')}
sys.path.insert(0, WORK)


def manifest(setname):
    return json.load(open(os.path.join(SETS[setname], 'manifest.json')))


def all_meshes():
    out = []
    for s in ('orig', 'heldout'):
        for n in manifest(s):
            out.append((s, n))
    return out


def find_set(name):
    for s in ('orig', 'heldout'):
        if name in manifest(s):
            return s
    raise KeyError(name)


def open_mesh(name):
    import bpy
    s = find_set(name)
    bpy.ops.wm.open_mainfile(filepath=os.path.join(SETS[s], name + '.blend'))
    man = manifest(s)[name]
    objs = [bpy.data.objects[n] for n in man['objects']]
    return s, objs


def select(objs):
    import bpy
    for o in bpy.context.view_layer.objects:
        o.select_set(False)
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]


def register():
    import bfa_quick_rig
    try:
        bfa_quick_rig.unregister()
    except Exception:
        pass
    bfa_quick_rig.register()
    return bfa_quick_rig


def truth(name):
    s = find_set(name)
    return json.load(open(os.path.join(SETS[s], name + '.skel.json')))


def dump_armature(arm):
    """bones of an armature object in world space."""
    M = np.array(arm.matrix_world)
    out = []
    for b in arm.data.bones:
        h = M @ np.array(list(b.head_local) + [1.0])
        t = M @ np.array(list(b.tail_local) + [1.0])
        out.append({'name': b.name, 'head': h[:3].tolist(), 'tail': t[:3].tolist(), 'parent': b.parent.name if b.parent else None,
                    'connect': b.use_connect, 'rh': b.head_radius, 'rt': b.tail_radius})
    return out


def parse_args():
    a = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
    o = {}
    i = 0
    while i < len(a):
        if a[i].startswith('--'):
            o[a[i][2:]] = a[i + 1]
            i += 2
        else:
            i += 1
    return o
