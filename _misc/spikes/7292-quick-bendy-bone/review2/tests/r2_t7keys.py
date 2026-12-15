"""Review 2: a file with MOVED keys (s12, Per Bone, Euler keys resampled) evaluated in plain Blender without the add-on.
  save : (Bforartists, add-on loaded) key, convert, evaluate the mesh at frames, save tmp/r2_keys_s12.blend + tmp/r2_keys_s12.npy
  plain: (plain Blender, NO add-on) open that file, evaluate at the same frames, compare. Writes results/r2_t7keys_<tag>.json"""
import os, sys, random
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy, json, math
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); R2 = os.path.dirname(HERE)
FR = (1, 4.5, 8, 13, 20, 27, 30)
mode = sys.argv[sys.argv.index("--") + 1]
BL = os.path.join(R2, "tmp", "r2_keys_s12.blend"); NP = os.path.join(R2, "tmp", "r2_keys_s12.npy")


def ev(ob):
    out = []
    for f in FR:
        bpy.context.scene.frame_set(int(f), subframe=f - int(f))
        dg = bpy.context.evaluated_depsgraph_get()
        me = ob.evaluated_get(dg).to_mesh()
        a = np.empty(len(me.vertices) * 3); me.vertices.foreach_get('co', a)
        ob.evaluated_get(dg).to_mesh_clear()
        out.append(a.reshape(-1, 3))
    return np.array(out)


if mode == "save":
    from r2common import load_addon, open_fix, select_edit, push, op, to_mode
    load_addon()
    arm = open_fix("s12")
    names = [b.name for b in arm.data.bones]
    to_mode(arm, 'POSE')
    rnd = random.Random(4)
    for f in (1, 10, 20, 30):
        for n in names:
            pb = arm.pose.bones[n]; pb.rotation_mode = 'XYZ'
            pb.rotation_euler = (rnd.uniform(-.3, .3), 0, rnd.uniform(-.3, .3)); pb.keyframe_insert('rotation_euler', frame=f)
    select_edit(arm, set(names), names[-1]); push()
    print(op(action='CONVERT', units='PER_BONE', segments_mode='AUTO', fit_curve=True, controls=True, stretch=True, keep_weights=True))
    to_mode(arm, 'OBJECT')
    V = ev(bpy.data.objects["Tube"])
    np.save(NP, V)
    bpy.ops.wm.save_as_mainfile(filepath=BL, compress=True)
else:
    bpy.ops.wm.open_mainfile(filepath=BL)
    has = hasattr(bpy.types, "ARMATURE_OT_bfa_quick_bendy_bone")
    V = ev(bpy.data.objects["Tube"]); V0 = np.load(NP)
    d = float(np.abs(V - V0).max())
    res = dict(addon_present=has, frames=FR, max_abs_diff_m=d, program=bpy.app.version_string + " " + bpy.app.build_hash.decode())
    print(res)
    json.dump(res, open(os.path.join(R2, "results", "r2_t7keys_plain.json"), "w"), indent=1)
