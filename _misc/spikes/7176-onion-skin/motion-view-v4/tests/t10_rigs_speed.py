"""T10: fill speed and memory on other rigs of the library (read-only loads; whatever pose the file has: no animation needed for timing). -- <blend path> <label>"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
path, label = args()[0], args()[1]
sc = bpy.context.scene
arms = [o for o in bpy.data.objects if o.type == 'ARMATURE' and o.pose and not o.name.startswith(("META", "WGT"))]
arm = max(arms, key=lambda o: len(o.data.bones))
pc = C.PoseCache(sc); a = pc.track_arm(arm); ms = pc.track_meshes(arm)
pc.need_bones[arm.name] = set(range(len(a.bnames))); f0 = sc.frame_current; pc.set_window(f0, f0 + 23); pc.want_mesh = set(range(f0, f0 + 24))
n, dt = fill_all(pc)
nv = {m: pc.meshes[m].nverts for m in ms}
r = dict(label=label, armature=arm.name, bones=len(a.bnames), meshes=len(ms), verts=sum(nv.values()), frames=n, ms_per_frame_with_meshes=dt * 1e3 / n,
         bytes_per_frame=pc.bytes() / n, mb_per_100_frames=pc.bytes() / n * 100 / 1048576)
pc.drop_all(); pc = C.PoseCache(sc); a = pc.track_arm(arm); pc.need_bones[arm.name] = set(range(len(a.bnames))); pc.set_window(f0, f0 + 23)
n, dt = fill_all(pc)
r["ms_per_frame_bones_only"] = dt * 1e3 / n; r["bytes_per_frame_bones_only"] = pc.bytes() / n
# correctness at 3 frames against direct evaluation
mx = max(float(np.abs(direct_arm(sc, arm, f) - a.mats[f]).max()) for f in (f0, f0 + 8, f0 + 20))
r["max_diff_vs_direct"] = mx
print("RIGSPEED", json.dumps(r))
save("t10_" + label, r)
