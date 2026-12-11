"""R1b: after a plain frame change, the next scan (any update of the armature, e.g. a selection click) re-dirties channels driven by
drivers / NLA because their ORIGINAL values follow the playhead. How much refill does a scrub cost? (dependency scene and Rigify scene)"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rcommon import *
import scene_dep

rep = Rep("r1b_scrub" + os.environ.get("R_TAG", ""))
kind = args()[0] if args() else "dep"
sc = bpy.context.scene
if kind == "dep":
    S = scene_dep.build(); A = S["A"]
else:
    A = bpy.data.objects["RIG BIPED Light"]
pc = C.PoseCache(sc)
a = pc.track_arm(A); pc.track_meshes(A)
pc.need_bones[A.name] = set(range(len(a.bnames)))
pc.set_window(sc.frame_start, sc.frame_end)
pc.want_mesh = {sc.frame_start + 4, sc.frame_start + 10}
fill_all(pc); pc.scan_changes(); fill_all(pc)
res = []
for f in (13, 14, 15, 20):
    sc.frame_set(f)
    f0 = pc.stats["frames_filled"]
    ev = pc.scan_changes()
    nb = sum(int((~v).sum()) for v in a.bvalid.values())
    nm = sum(1 for mc in pc.meshes.values() for g, ok in mc.valid.items() if not ok)
    t = time.perf_counter(); fill_all(pc); dt = (time.perf_counter() - t) * 1e3
    res.append(dict(frame=f, events=[e[:2] for e in ev][:6], dirty_bone_frames=nb, dirty_mesh_frames=nm, refilled=pc.stats["frames_filled"] - f0, refill_ms=dt))
rep(kind + ": scan after each frame change", res)
rep.save()
