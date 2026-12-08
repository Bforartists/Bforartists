"""bforartists -b --factory-startup rigify__biped_light.blend --python run_headless.py -- <test> <map.json> <results dir> <tmp dir>
test: fit | roundtrip | hold | repeat | all"""
import sys, os, json, time
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import bpy
import puppet as pp
import puppet_tests as pt
A = sys.argv[sys.argv.index("--") + 1:]
test, map_path, resdir, tmpdir = A[0], A[1], A[2], A[3]
os.makedirs(resdir, exist_ok=True)
R = pp.Rig(map_path, tmpdir)
solver = R.make_solver()
info = dict(blender=bpy.app.version_string, build=str(bpy.app.build_hash), file=os.path.basename(bpy.data.filepath), height_m=R.height, settings=pp.DEFAULTS)
def save(name, d):
    d["info"] = info; pp.dumpj(os.path.join(resdir, name), d)
if test in ("fit", "all"):
    probe = pp.MeshProbe(R); R.reset_pose("ik"); probe.set_rest()
    save("t1_t2_fit_shift_mesh.json", pt.t_fit_shift(R, probe, solver))
if test in ("hold", "all"):
    save("t4_foot_hold.json", pt.t_foot_hold(R, solver))
if test in ("repeat", "all"):
    save("t5_repeat_drag.json", pt.t_repeat(R, solver))
    save("t5_repeat_drag_no_posture_prior.json", pt.t_repeat(R, R.make_solver(mu=0.0)))
if test in ("roundtrip", "all"):
    r = pt.t_roundtrip(R, solver, map_path, tmpdir); r.pop("rig"); save("t3_roundtrip.json", r)
