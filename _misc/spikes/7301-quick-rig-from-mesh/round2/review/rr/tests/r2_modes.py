"""r2_modes.py: the operator with unusual options must not fail: Shape Separate Pieces on single objects, on 28 open shells, Smooth weights on a pieces rig, None weights, In Front off."""
import sys, os
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rv
import bpy
mod = rv.use_code('r2'); mod.register()
cases = [('lamp_desk', dict(weights='SMOOTH')), ('lamp_desk', dict(shape='PIECES', weights='NONE')), ('chair', dict(shape='LIMBS')), ('glove_hand', dict(shape='PIECES')),
         ('tree_bare_shells', dict(shape='PIECES')), ('duck_rubber', dict(in_front=False)), ('teddy_biped', dict(symmetry=False)), ('robot_arm_blocks', dict())]
for n, kw in cases:
    s, objs = rv.open_mesh(n); rv.select(objs)
    try:
        r = bpy.ops.object.bfa_quick_rig_from_mesh('EXEC_DEFAULT', True, **kw)
        arm = [o for o in bpy.data.objects if o.type == 'ARMATURE']
        print('MODE', n, kw, list(r), 'bones', len(arm[0].data.bones) if arm else None, 'in_front', arm[0].show_in_front if arm else None, 'groups', sum(len(o.vertex_groups) for o in objs))
    except Exception as e:
        print('MODE', n, kw, 'EXC', str(e)[:120])
