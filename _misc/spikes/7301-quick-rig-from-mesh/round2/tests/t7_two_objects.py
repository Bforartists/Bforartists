"""t7_two_objects.py - weak point 2: unrelated objects. A duck and a tentacle in one scene, apart by D metres (centre to centre along X), one call. Args: --gap 0.3
Prints the number of pieces, joins, armature root bones."""
import sys, os
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as K
import bpy
a = K.parse_args()
gap = float(a['gap'])
bpy.ops.wm.read_factory_settings(use_empty=True)
objs = []
for n, dx in (('duck_rubber', 0.0), ('tentacle', gap)):
    with bpy.data.libraries.load(os.path.join(K.SETS['orig'], n + '.blend'), link=False) as (f, t):
        t.objects = [o for o in f.objects if o in K.manifest('orig')[n]['objects']]
    for o in t.objects:
        bpy.context.scene.collection.objects.link(o)
        o.location.x += dx
        objs.append(o)
K.register(); K.select(objs)
from bfa_quick_rig import pipeline as PL
R = PL.analyse(objs, PL.Options())
print('RESULT gap %.2f m: pieces %d, joins %d, bones %d, root bones %s' % (gap, len(R.pieces), R.info['joins'], len(R.bones), [b['name'] for b in R.bones if b['parent'] < 0]))
bpy.ops.ed.undo_push(message='s')
bpy.ops.object.bfa_quick_rig_from_mesh('EXEC_DEFAULT', True)
arm = [o for o in bpy.data.objects if o.type == 'ARMATURE']
print('RESULT operator: armatures', len(arm), 'bones', len(arm[0].data.bones), 'roots', [b.name for b in arm[0].data.bones if b.parent is None])
