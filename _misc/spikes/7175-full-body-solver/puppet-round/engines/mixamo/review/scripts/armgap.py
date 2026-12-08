import sys; sys.path.insert(0, "<work>/engines/mixamo/review/scripts")
from rv import *
def hook_abs(sess):
    c = "Ctrl_Hand_IK_Right"
    if c in R.base["M"]: del R.base["M"][c]
for lab, v in (("right hand IK target -lat 148 mm (outward)", -LAT * 0.08 * H), ("right hand IK target +fwd 148 mm", FWD * 0.08 * H)):
    zero(0.0); mov("Ctrl_Hand_IK_Right", v)
    gap = float(np.linalg.norm(head_w("Ctrl_Hand_IK_Right") - head_w("mixamorig:RightHand")) * 1e3)
    a = drag("hand"); b = drag("hand", hook=hook_abs)
    log("ARMGAP %-44s gap %.1f mm | hand drag frozen miss %.2f | absolute hand target miss %.2f" % (lab, gap, a["miss_mm"], b["miss_mm"]))
