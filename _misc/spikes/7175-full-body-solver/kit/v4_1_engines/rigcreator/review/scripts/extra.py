"""Extra keyed starts: a key that Blender itself inserted between two distant quaternion keys (its stored value is the interpolated, un-normalised one), and keys
stored with w >= 0 (the way matrix.to_quaternion and mathutils Quaternion(axis, angle) give them). usage: extra.py"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.argv = sys.argv[:sys.argv.index("--") + 1] + ["keys"] if "--" in sys.argv else sys.argv + ["--", "keys"]
_src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "cases.py")).read().split("\nt0 = time.time()")[0]
exec(compile(_src, "cases.py", "exec"), globals())
sts = []
for it in ("BEZIER", "LINEAR"):
    t = it[0]
    sts.append(dict(name="x|body Y 0-400 + Blender key at 11|" + t, group="extra", keys=[("q", TR, "Y", [(1, 0), (21, 400)]), ("bkey", TR, 11)], interp=it, drag_frames=[11, 6]))
    sts.append(dict(name="x|body Y 0-340 + Blender key at 11|" + t, group="extra", keys=[("q", TR, "Y", [(1, 0), (21, 340)]), ("bkey", TR, 11)], interp=it, drag_frames=[11]))
    sts.append(dict(name="x|uarm R X 160-200 stored w>=0|" + t, group="extra", keys=[("q", "fk_arm_R.001", "X", [(1, 160), (21, 200)], {"wpos": 1})], interp=it, drag_frames=[11, 6]))
    sts.append(dict(name="x|body Y 170-190 stored w>=0|" + t, group="extra", keys=[("q", TR, "Y", [(1, 170), (21, 190)], {"wpos": 1})], interp=it, drag_frames=[11, 6]))
    sts.append(dict(name="x|body Y 0-60 keys length 0.5 and 2|" + t, group="extra", keys=[("q", TR, "Y", [(1, 0)], {"len": 0.5}), ("q", TR, "Y", [(21, 60)], {"len": 2.0})], interp=it, drag_frames=[11]))
t0 = time.time()
for st in sts:
    for f in st["drag_frames"]:
        st2 = dict(st, frame=f)
        for role, size in (("hand", "full"), ("hips", "full"), ("hand", 1.0), ("hand", 0.1)):
            try: run_row(st2, role, size, f)
            except Exception as e:
                import traceback; traceback.print_exc()
zero(); dump("rows.json", dict(rows=rows, seconds=time.time() - t0))
