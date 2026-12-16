"""T7 part 1 (Bforartists): convert, put the controls in a bent pose with stretch and twist, save the file and the evaluated vertices.
Run: run_bfa.sh - tests/t7_save.py   then   run_plain.sh blend/t7_<name>.blend tests/t7_plain.py <name> (plain Blender, no add-on)"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
qb = load_addon(); qb.register()
info = {}
for fix, cfg in (("s12", dict(units='COUNT', unit_count=3)), ("arms", dict(units='PER_BONE')), ("branch", dict(units='ALL'))):
    bpy.ops.wm.open_mainfile(filepath=os.path.join(BLEND, fix + ".blend"))
    arm = bpy.data.objects["Rig"]
    meshes = sorted([o for o in bpy.data.objects if o.type == 'MESH'], key=lambda o: o.name)
    convert(arm, names={b.name for b in arm.data.bones if b.name != 'chest'}, **cfg)
    to_mode(arm, 'POSE')
    import random
    rnd = random.Random(5)
    for pb in arm.pose.bones:
        if not pb.bone.use_deform:
            pb.rotation_mode = 'XYZ'
            pb.rotation_euler = (rnd.uniform(-.5, .5), rnd.uniform(-.4, .4), rnd.uniform(-.5, .5))
            pb.location = (rnd.uniform(-.05, .05), rnd.uniform(0, .1), rnd.uniform(-.05, .05))
    bpy.context.view_layer.update()
    # also a bendy bone's own pose-level B-Bone ease and a segment count change after conversion
    to_mode(arm, 'OBJECT')
    V = np.concatenate([eval_verts(m) for m in meshes])
    np.save(os.path.join(RESULTS, "t7_%s_bfa.npy" % fix), V)
    path = os.path.join(BLEND, "t7_%s.blend" % fix)
    bpy.ops.wm.save_as_mainfile(filepath=path, compress=True)
    info[fix] = dict(verts=len(V), max_abs_move_from_rest_m=float(np.abs(V - np.concatenate([orig_verts(m) for m in meshes])).max()),
                     bones=len(arm.data.bones), constraints=sum(len(pb.constraints) for pb in arm.pose.bones))
    print(fix, info[fix])
save_json("t7_bfa.json", info)
