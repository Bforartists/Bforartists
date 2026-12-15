"""rv.py - shared helpers of the review scripts (run inside Bforartists). Paths are relative to this file.
Pick the add-on copy with --code orig|patched (orig = unchanged copy of the builder's add-on in review/code_orig)."""
import os, sys, json
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
REV = os.path.normpath(os.path.join(HERE, '..'))
QR = '" + os.environ.get("RIG_WORK", ".") + "/wp_l_quickrig'   # review rerun harness: absolute, this copy lives in 7301_round2/review/rr
SETS = {'orig': os.path.join(QR, 'meshes', 'out'), 'heldout': os.path.join(QR, 'methods', 'review', 'heldout', 'out'),
        'new': os.path.join(QR, '7301_quick_rig', 'review', 'newshapes', 'out'), 'new2': os.path.join(QR, '7301_round2', 'newshapes2', 'out'), 'mine': os.path.join(QR, '7301_round2', 'review', 'heldout3', 'out')}


def args():
    """--key value pairs after '--' (flags are written as --flag 1)."""
    a = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
    return {a[i][2:]: a[i + 1] for i in range(0, len(a) - 1, 2) if a[i].startswith('--')}


def use_code(which):
    d = os.path.join(REV, 'handover') if which == 'r2' else (os.path.join(QR, '7301_round2', 'review', 'code_patched') if which == 'patched' else os.path.join(REV, 'code_' + which))
    sys.path.insert(0, d)
    import bfa_quick_rig
    assert os.path.normpath(os.path.dirname(bfa_quick_rig.__file__)).startswith(os.path.normpath(d)), bfa_quick_rig.__file__
    return bfa_quick_rig


def manifest(s):
    p = os.path.join(SETS[s], 'manifest.json')
    return json.load(open(p)) if os.path.exists(p) else {}


def all_names(sets=('orig', 'heldout', 'new')):
    return [(s, n) for s in sets for n in manifest(s)]


def find_set(name):
    for s in SETS:
        if name in manifest(s):
            return s
    raise KeyError(name)


def open_mesh(name):
    import bpy
    s = find_set(name)
    bpy.ops.wm.open_mainfile(filepath=os.path.join(SETS[s], name + '.blend'))
    man = manifest(s)[name]
    return s, [bpy.data.objects[n] for n in man['objects']]


def truth(name):
    p = os.path.join(SETS[find_set(name)], name + '.skel.json')
    return json.load(open(p)) if os.path.exists(p) else None


def select(objs):
    import bpy
    for o in bpy.context.view_layer.objects:
        o.select_set(False)
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]


def jdefault(o):
    if isinstance(o, np.ndarray):
        return o.tolist()
    if isinstance(o, (np.floating, np.integer)):
        return o.item()
    raise TypeError(type(o))
