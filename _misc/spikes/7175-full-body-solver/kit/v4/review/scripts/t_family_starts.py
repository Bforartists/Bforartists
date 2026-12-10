"""Single-feature starts (one kind of hand edit each, sometimes with a turned body control), then touch and real drags. Used to find which edit
causes a failure, and to test the causes the v4 report names. Run with PUPPET_DIAG=nolimits to open the puppet's limits (diagnosis)."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rvlib import *
import starts as ST
from starts import rotw, locw, aa, sw, pole_on, FWD, UP, LAT


def bend(c, j, deg):
    """bend a hinge control by deg about its own X axis, in the direction the puppet accepts (the sign with the smaller read clamp at joint j)"""
    s0 = snap(); best = None
    for sg in (1, -1):
        restore(s0); rot(c, "X", sg * deg); R.vl.update()
        u = R.read_pose(clamp=False)[0]; cpose = R.read_pose(clamp=True)[0]; d = float(np.degrees(np.linalg.norm(u.rv[J[j]] - cpose.rv[J[j]])))
        if best is None or d < best[0]: best = (d, sg)
    restore(s0); rot(c, "X", best[1] * deg)


def f_L1(): mode_all("fk"); rotw("torso", UP, 30); locw("spine_fk.001", (0, -0.04, 0))
def f_L2(): mode_all("ik"); locw("spine_fk.002", (0, 0, 0.045)); rotw("spine_fk.002", LAT, 15)
def f_L3(): mode_all("fk"); locw("upper_arm_fk.L", (0.0, -0.02, 0.03)); rotw("upper_arm_fk.L", FWD, 25); bend("forearm_fk.L", "farm_L", 40)
def f_L4(): mode_all("fk"); locw("neck", (0, -0.03, 0)); rotw("head", LAT, 20)
def f_L5(): mode_all("ik"); locw("hips", (0, -0.04, 0)); rotw("hips", UP, 20)
def f_L6(): mode_all("ik"); locw("tweak_spine.001", (0, -0.03, 0))
def f_L7(): mode_all("fk"); rotw("chest", LAT, 25); locw("chest", (0, -0.03, 0))
def f_L8(): mode_all("fk"); rotw("torso", UP, 35); rotw("torso", LAT, 12); locw("spine_fk.001", (0, -0.02, 0.025)); rotw("spine_fk.001", LAT, 15)
def f_T1(): mode_all("fk"); rot("torso", (0.3, 0.6, 0.74), 60)
def f_T2(): mode_all("ik"); rotw("torso", UP, 120); pole_on("arm_L"); pole_on("leg_L"); rotw("upper_arm_ik_target.L", UP, 45); locw("upper_arm_ik_target.L", (0, 0.05, 0)); rotw("thigh_ik_target.L", LAT, 45)
def f_S1(): mode_all("fk"); scl("torso", (1.2, 1.2, 1.2))
def f_S2(): mode_all("ik"); scl("torso", (1.2, 1.2, 1.2))
def f_S3(): mode_all("fk"); scl("upper_arm_fk.L", (1.4, 1.0, 1.0)); bend("forearm_fk.L", "farm_L", 50)
def f_S4(): mode_all("fk"); scl("thigh_fk.L", (1.0, 1.15, 1.0))
def f_S5(): mode_all("fk"); scl("spine_fk.001", (1.0, 1.2, 1.0))
def f_W1(): mode_all("fk"); rot("spine_fk", (0.4, 0.4, 0.82), 150)
def f_W2(): mode_all("fk"); rot("spine_fk", (0.4, 0.4, 0.82), 200)
def f_W2i(): mode_all("ik"); rot("spine_fk", (0.4, 0.4, 0.82), 200)
def f_W4(): mode_all("ik"); rotw("torso", UP, 90)
def f_W4f(): mode_all("fk"); rotw("torso", UP, 90)
def f_W5(): mode_all("fk"); rot("foot_fk.R", "Y", 30)
def f_W6(): mode_all("fk"); bend("shin_fk.L", "shin_L", 30); bend("shin_fk.R", "shin_R", 30); locw("torso", (0, 0, -0.03))
def f_W7(): mode_all("fk"); rot("shin_fk.L", "X", -12)      # a knee straightened past its rest bend (a slight back bend)


FAM = dict(L1_spinefk001_loc_turned_body=f_L1, L2_spinefk002_loc_ik=f_L2, L3_uarm_loc_fk=f_L3, L4_neck_loc=f_L4, L5_hips_ctl_moved_ik=f_L5, L6_tweak_moved_ik=f_L6,
           L7_chest_ctl_fk=f_L7, L8_A_body_and_spine=f_L8, T1_torso_oblique60=f_T1, T2_torso120_poles_ik=f_T2, S1_torso_scale_fk=f_S1, S2_torso_scale_ik=f_S2,
           S3_uarm_nonuniform=f_S3, S4_thigh_len=f_S4, S5_spine1_len=f_S5, W1_hipsfk150=f_W1, W2_hipsfk200=f_W2, W2i_hipsfk200_ik=f_W2i, W4_torso90_ik=f_W4,
           W4f_torso90_fk=f_W4f, W5_foot_roll30=f_W5, W6_knees_bent=f_W6, W7_knee_backbent=f_W7)

