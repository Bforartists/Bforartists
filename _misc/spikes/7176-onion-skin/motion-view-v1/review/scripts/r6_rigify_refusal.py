"""R6: which Rigify controls would the patched refusal check refuse (launcher pins + common controls). Needs MV_CODE = patched copy."""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rcommon import *
rep = Rep("r6p_rigify_refusal")
sc = bpy.context.scene
arm = bpy.data.objects["RIG BIPED Light"]
pc = C.PoseCache(sc); a = pc.track_arm(arm); pc.need_bones[arm.name] = set(); pc.set_window(sc.frame_start, sc.frame_end); fill_all(pc)
out = {}
for b in ("hand_ik.L", "hand_ik.R", "torso", "hand_fk.L", "forearm_fk.L", "upper_arm_fk.L", "foot_ik.L", "upper_arm_ik_target.L", "chest", "hips", "head", "neck", "shoulder.L"):
    if b not in a.bidx:
        out[b] = "missing"; continue
    r = {}
    for pt, tb in (('HEAD', False), ('TIP', False), ('TIP', True)):
        s = M.DragSession(pc, P.PathSpec('BONE', arm.name, b, pt), sc.frame_start, cfg())
        r["%s%s" % (pt, "+2bone" if tb else "")] = ("not movable" if not s.movable() else (s.refusal(tb) or "OK"))
    out[b] = r
rep("refusal per control (frame %d)" % sc.frame_start, out)
pc.finish(); rep.save()
