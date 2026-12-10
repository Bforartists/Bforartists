"""diagnosis: does a custom property set from Python (ik_fk_switch) reach the drivers with view_layer.update() alone?"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rvlib import *
zero(); set_limbs(1, 1); rot("c_arm_fk.r", 2, -40); upd()
h0 = np.array(PB["hand.r"].head)
PB["c_hand_ik.r"]["ik_fk_switch"] = 0.0; R.vl.update(); h1 = np.array(PB["hand.r"].head)
log("FK arm turned 40, switch set to IK, view_layer.update only: hand moved %.2f mm" % (np.linalg.norm(h1 - h0) * 1e3))
ob.update_tag(refresh={'TIME'}); R.vl.update(); h2 = np.array(PB["hand.r"].head)
log("after update_tag(TIME): hand moved %.2f mm from FK" % (np.linalg.norm(h2 - h0) * 1e3))
zero(); set_limbs(1, 1); rot("c_arm_fk.r", 2, -40); upd(); PB["c_hand_ik.r"]["ik_fk_switch"] = 0.0; PB["c_hand_ik.r"].location = PB["c_hand_ik.r"].location; R.vl.update()
log("after a channel re-set (tags the pose): hand moved %.2f mm from FK" % (np.linalg.norm(np.array(PB["hand.r"].head) - h0) * 1e3))
zero(); set_limbs(1, 1); rot("c_arm_fk.r", 2, -40); upd(); PB["c_hand_ik.r"]["ik_fk_switch"] = 0.0; upd(); m = mesh(); R.vl.update()
log("rvlib upd() then mesh(): hand moved %.2f mm from FK" % (np.linalg.norm(np.array(PB["hand.r"].head) - h0) * 1e3))
