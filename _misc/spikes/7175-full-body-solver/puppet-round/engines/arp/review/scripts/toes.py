"""IK foot target below reach: does the toe stay on the foot? Distance foot.l tail -> toes_01.l head, and which mesh part moves when the target is snapped back."""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rv
from rv import np, bpy, log
C = rv.Ctx(); R = C.R; ob = C.ob; HR = C.HR
for amt in (0.0, 0.005, 0.02, 0.08):
    C.reset("ik"); C.move_world("c_foot_ik.l", -R.up * amt * HR)
    gap = np.linalg.norm(C.bone_world("foot.l", "tail") - C.bone_world("toes_01.l", "head")) * 1e3
    toe_vs_ankle = np.linalg.norm(C.bone_world("toes_01.l", "head") - C.bone_world("foot.l", "head")) * 1e3
    names = {}
    for n in ("foot.l", "toes_01.l", "leg_twist.l", "leg_stretch.l"):
        names[n] = [round(float(x), 4) for x in C.bone_world(n)]
    log("TOES target down %.0f mm: foot tail to toe head %.1f mm, ankle to toe head %.1f mm; heads %s" % (amt * HR * 1e3, gap, toe_vs_ankle, names))
log("DONE")
