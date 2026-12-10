"""Own probe: in IK, with the body control turned, is the hand short of its IK target (arm gap)? And how far does the hand follow when the IK target alone
is moved 111 mm forward by hand (no tool)?"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rvlib import *
Mw = np.array(ob.matrix_world)
out = {}
for nm, ops in (("rest", []), ("body turn Y30", [("rot", BODY, (0, 30, 0))]), ("body tilt X30", [("rot", BODY, (30, 0, 0))]), ("body tilt (15,40,10)", [("rot", BODY, (15, 40, 10))]),
                ("body turn Y90", [("rot", BODY, (0, 90, 0))]), ("body roll Z90", [("rot", BODY, (0, 0, 90))]), ("body X20 Y60", [("rot", BODY, (20, 60, 0))])):
    reset("ik"); apply(ops)
    hand = np.array(PB["mixamorig:RightHand"].head); tgt = np.array(PB["Ctrl_Hand_IK_Right"].head)
    g = float(np.linalg.norm(Mw[:3, :3] @ (hand - tgt)) * 1e3)
    P0 = cap()["P"]; j = S.idx["hand_R"]
    d = role_disp("hand")              # puppet units = metres here
    # move the IK target control by d in world (through its parent space): use the evaluated matrix
    M = np.array(PB["Ctrl_Hand_IK_Right"].matrix); Mb = np.array(PB["Ctrl_Hand_IK_Right"].matrix_basis)
    base = M @ np.linalg.inv(Mb); dl = np.linalg.inv(base[:3, :3]) @ (np.linalg.inv(Mw[:3, :3]) @ d)
    PB["Ctrl_Hand_IK_Right"].location = np.array(PB["Ctrl_Hand_IK_Right"].location) + dl; R.vl.update()
    P1 = cap()["P"]
    miss = float(np.linalg.norm(P1[j] - (P0[j] + d * 1e3)))
    out[nm] = dict(arm_gap_mm=g, rig_alone_target_moved_111_hand_miss_mm=miss)
    log("ARMGAP %-22s hand short of its IK target by %.1f mm | rig alone, target moved 111 mm forward: hand misses %.1f mm" % (nm, g, miss))
dump("armgap.json", out)
