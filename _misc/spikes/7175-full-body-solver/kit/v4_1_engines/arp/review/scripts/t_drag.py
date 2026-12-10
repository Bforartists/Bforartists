"""Static starts (one frame, no keys) made with the rig's own controls, then real drags. usage: run.sh <ver> <tag> t_drag.py <group>
groups: clean, loc, body, animator, tiny"""
import os, sys, traceback
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rvlib import *

grp = ARGS[0]
cm = 0.001


def st_rest_fk(): set_limbs(1, 1)
def st_rest_ik(): set_limbs(0, 0)
def st_pose_fk(): set_limbs(1, 1); fk_pose()
def st_pose_ik(): set_limbs(0, 0); ik_pose()
def st_pose_fk_hyper(): set_limbs(1, 1); fk_pose(); rot("c_forearm_fk.l", 2, 40)     # left elbow bent 20 deg the wrong way
def st_mixed_armsFK_legsIK(): set_limbs(1, 0); fk_pose(); ik_pose_legs()
def st_mixed_armsIK_legsFK(): set_limbs(0, 1); fk_pose(); ik_pose_arms()


def ik_pose_legs():
    loc_world(BODY, -0.04 * H * UP); loc_world("c_foot_ik.l", 0.06 * H * FWD); rot("c_foot_ik.l", 0, 10); loc_world("c_foot_ik.r", -0.03 * H * FWD + 0.01 * H * LAT)


def ik_pose_arms():
    loc_world("c_hand_ik.r", 0.10 * H * FWD - 0.05 * H * UP); loc_world("c_hand_ik.l", 0.05 * H * FWD - 0.10 * H * UP)


# written controls whose location the animator moved
def st_loc_spine01_fk(): set_limbs(1, 1); loc_world("c_spine_01.x", 40 * cm * FWD)
def st_loc_spine02_neck_fk(): set_limbs(1, 1); loc_world("c_spine_02.x", 30 * cm * FWD); loc_world("c_neck.x", -30 * cm * FWD + 10 * cm * UP)
def st_loc_root_ik(): set_limbs(0, 0); loc_world("c_root.x", 50 * cm * LAT)
def st_loc_shoulder_head_ik(): set_limbs(0, 0); ik_pose(); loc_world("c_shoulder.r", 30 * cm * UP); loc_world("c_head.x", 40 * cm * FWD)
def st_loc_posed_fk(): set_limbs(1, 1); fk_pose(); loc_world("c_spine_02.x", 40 * cm * FWD); loc_world("c_shoulder.r", 25 * cm * UP)


# body control turned and tilted (c_root_master.x: local Y is up)
def st_body_yawtilt_fk(): set_limbs(1, 1); rot(BODY, 1, 40); rot(BODY, 0, 20)
def st_body_yawtilt_ik(): set_limbs(0, 0); rot(BODY, 1, 40); rot(BODY, 0, 20)
def st_body_tiltroll_ik(): set_limbs(0, 0); rot(BODY, 0, 25); rot(BODY, 2, 15)
def st_body_yaw170_ik(): set_limbs(0, 0); rot(BODY, 1, 170); rot(BODY, 0, 10)
def st_body_posed_ik(): set_limbs(0, 0); ik_pose(); rot(BODY, 1, 30); rot(BODY, 0, -15)


# animator poses the tester did not try
def st_combo():
    """several controls at once: arms FK, legs IK; spine moved and turned, root moved, body turned and tilted, an arm posed, feet targets moved"""
    set_limbs(1, 0); fk_pose(); ik_pose_legs()
    loc_world("c_spine_02.x", 30 * cm * FWD); rot("c_spine_02.x", 0, 15); loc_world("c_root.x", 20 * cm * LAT)
    rot(BODY, 1, 35); rot(BODY, 0, 10)
def st_thighb_fk(): set_limbs(1, 1); rot("c_thigh_b.l", 0, 25); rot("c_thigh_b.l", 2, 10); rot("c_thigh_b.r", 0, -15)
def st_thighb_ik(): set_limbs(0, 0); ik_pose(); rot("c_thigh_b.l", 0, 25); rot("c_thigh_b.l", 2, 10); rot("c_thigh_b.r", 0, -15)
def st_footroll_ik():
    set_limbs(0, 0); ik_pose()
    p = PB["c_foot_roll_cursor.l"]; p.location = (p.location[0] + 0.05, p.location[1], p.location[2] + 0.03)
    rot("c_foot_01.r", 0, 20)
def st_footroll2_ik():
    set_limbs(0, 0); ik_pose()
    p = PB["c_foot_roll_cursor.l"]; p.location = (p.location[0] - 0.05, p.location[1], p.location[2] - 0.03)
    p = PB["c_foot_roll_cursor.r"]; p.location = (p.location[0], p.location[1], p.location[2] + 0.05)


def st_twist_fk(): set_limbs(1, 1); fk_pose(); rot("c_arm_fk.r", 1, 30); rot("c_thigh_fk.l", 1, 25)
def st_twist_ik(): set_limbs(0, 0); ik_pose(); rot("c_hand_ik.r", 1, 30); loc_world("c_leg_pole.l", 0.1 * LAT)


STARTS = dict(
    twist=[st_twist_fk, st_twist_ik, st_body_yawtilt_ik, st_body_posed_ik],
    clean=[st_rest_fk, st_rest_ik, st_pose_fk, st_pose_ik, st_mixed_armsFK_legsIK, st_mixed_armsIK_legsFK],
    loc=[st_loc_spine01_fk, st_loc_spine02_neck_fk, st_loc_root_ik, st_loc_shoulder_head_ik, st_loc_posed_fk],
    body=[st_body_yawtilt_fk, st_body_yawtilt_ik, st_body_tiltroll_ik, st_body_yaw170_ik, st_body_posed_ik],
    animator=[st_combo, st_thighb_fk, st_thighb_ik, st_footroll_ik, st_footroll2_ik, st_pose_fk_hyper],
)
rows = []
if grp in STARTS:
    for st in STARTS[grp]:
        for d in ("hand", "hips", "chest", "foot"):
            try:
                zero(); st(); upd()
                r = drag_measure(d); r["start"] = st.__name__[3:]; rows.append(r)
                log("%-26s %-5s miss %8.2f pup %7.2f pinned %7.2f gap %7.2f locchg %s body %.3f clamp %.1f unw %d" % (r["start"], d, r["miss_mm"], r["puppet_miss_mm"], r["pinned_moved_mm"],
                    r["rig_vs_puppet_gap_mm"], max(r["written_loc_change_mm"].values() or [0]), r["body_turn_change_deg"], r["clamp_deg"], len(r["unwritten_changed"])))
            except Exception:
                traceback.print_exc(); rows.append(dict(start=st.__name__, drag=d, error=traceback.format_exc()))
elif grp == "flip":
    # a pose made in one mode, dragged with the other write mode (the tool flips the switches after press)
    for st, mode in ((st_pose_ik, "fk"), (st_pose_fk, "ik"), (st_rest_ik, "fk"), (st_rest_fk, "ik"), (st_pose_fk_hyper, "ik"), (st_combo, "fk"), (st_combo, "ik")):
        for d in ("hand", "hips", "foot"):
            try:
                zero(); st(); upd()
                r = drag_measure(d, mode=mode); r["start"] = st.__name__[3:] + "->" + mode; rows.append(r)
                log("%-26s %-5s miss %8.2f pup %7.2f pinned %7.2f gap %7.2f mesh %.2f" % (r["start"], d, r["miss_mm"], r["puppet_miss_mm"], r["pinned_moved_mm"], r["rig_vs_puppet_gap_mm"], r["mesh_mm"]))
            except Exception:
                traceback.print_exc(); rows.append(dict(start=st.__name__, drag=d, error=traceback.format_exc()))
        # zero-length (touch) with the flip: does the pose survive the flip alone
        try:
            zero(); st(); upd(); r = drag_measure("hand", size_m=0.0, mode=mode); r["start"] = st.__name__[3:] + "->" + mode; r["drag"] = "touch"; rows.append(r)
            log("%-26s touch mesh %.3f" % (r["start"], r["mesh_mm"]))
        except Exception:
            traceback.print_exc()
elif grp == "tiny":
    allst = [st_rest_fk, st_rest_ik, st_loc_spine01_fk, st_loc_root_ik, st_loc_posed_fk, st_body_yawtilt_ik, st_body_yaw170_ik, st_body_posed_ik, st_combo, st_thighb_ik]
    for st in allst:
        for d, size in (("hand", 0.0), ("hand", 0.0001), ("hand", 0.001), ("hand", 0.002), ("hips", 0.0001), ("hips", 0.001)):
            try:
                zero(); st(); upd()
                r = drag_measure(d, size_m=size); r["start"] = st.__name__[3:]; r["size_mm"] = size * 1e3; rows.append(r)
                log("%-22s %-5s %5.1fmm mesh %8.3f miss %6.3f pinned %6.3f locchg %s body %.4f poles %.2f ikt %.2f unw %d nchg %s" % (r["start"], d, size * 1e3, r["mesh_mm"], r["miss_mm"], r["pinned_moved_mm"],
                    round(max(r["written_loc_change_mm"].values() or [0]), 4), r["body_turn_change_deg"], max(r["poles_world_move_mm"].values()), max(r["ik_targets_world_move_mm"].values()), len(r["unwritten_changed"]), r["n_changed"]))
            except Exception:
                traceback.print_exc(); rows.append(dict(start=st.__name__, drag=d, error=traceback.format_exc()))
dump("drag_%s_%s.json" % (grp, TAG), dict(rows=rows))
log("done", len(rows))
