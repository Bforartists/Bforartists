"""Lock and pin-kind sheets from out/locks_<form>.json/.npz (plain Python). Same style as the comparison sheets."""
import sys, os, json
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import rv_core as C
import rv_sheets as SH

form = "lim"
d = json.load(open(C.RW + "out/locks_%s.json" % form)); A = np.load(C.RW + "out/locks_%s.npz" % form)
R = d["records"]; B = SH.B; ix = B.ix; S = B.S
I3 = np.tile(np.eye(3), (S.N, 1, 1))
NICE = {"D": "kit", "HFx1": "recommended", "F1": "mass springs (all)"}
KN = {"none": "nothing", "PIN_loc": "PIN location", "PIN_rot": "PIN rotation", "PIN_both": "PIN loc+rot", "LOCK_rot": "LOCK rotation",
      "LOCK_stop": "LOCK stop", "LOCK_both": "LOCK stop+rot", "LOCKw_rot": "LOCK rot (world)"}
JOINT = {"E1": "RightHand", "E2": "Neck", "E2b": "Neck", "E3": "RightArm", "E4": "RightFoot", "E4b": "RightToeBase", "E5": "Neck"}


def col(case, appr, kind, label):
    k = [i for i, r in enumerate(R) if r["case"] == case and r["approach"] == appr and r["kind"] == kind and r["label"] == label][0]; r = R[k]
    j = ix[C.mx(JOINT[case])]
    base_parts = {"E1": [], "E2": ["footL", "footR"], "E2b": [], "E3": [], "E4": ["footL"], "E4b": ["footL"], "E5": ["footL", "footR"]}[case]
    pins = SH.pins_markers(base_parts, ["LeftFoot", "RightFoot"])
    if kind in ("PIN_loc", "PIN_both", "PIN_rot"): pins.append((j, {"PIN_loc": "loc", "PIN_both": "both", "PIN_rot": "rot"}[kind]))
    locks = []
    if kind in ("LOCK_rot", "LOCK_stop", "LOCK_both"): locks.append((j, {"LOCK_rot": "rot", "LOCK_stop": "stop", "LOCK_both": "both"}[kind]))
    frozen = set()
    for n in r["frozen"]:
        jj = ix[C.mx(n)]; frozen.add(jj)
        for c_ in range(S.N):
            if S.parent[c_] == jj: frozen.add(c_)
    m = r["move"]
    cap = "miss %.0f mm\nhead %.0f  chest %.0f  hips %.0f\n%s turn: world %.0f, local %.0f deg" % (r["miss"], m["head"], m["chest"], m["hips"], JOINT[case].replace("Right", "R ").replace("ToeBase", "ball"),
                                                                                       r["joint_world_turn_deg"], r["joint_local_turn_deg"])
    if "foot_pitch_change_deg" in r: cap += "\nfoot pitch %+.0f deg, ball moved %.0f" % (r["foot_pitch_change_deg"], r["toe_move_mm"])
    return dict(P0=A["P0"][k], W0=I3, P1=A["P1"][k], W1=A["W1"][k], dj=ix[C.mx({"E1": "RightForeArm"}.get(case, None) or _drag(r))], target=A["target"][k],
                pins=pins, locks=locks, frozen=sorted(frozen), label="%s: %s" % (NICE[appr], KN[kind]), caption=cap)


def _drag(r):
    lab = r["label"]
    if lab.startswith("chest"): return "Spine2"
    if lab.startswith("hips"): return "Hips"
    if lab.startswith("head top"): return "HeadTop_End.tip"
    return "RightHand.tip"


FOOT = "kit = kit default.  recommended = hierarchy order + mass springs (my copy).  PIN = held in the room.  LOCK rotation = the joint does not bend.  LOCK stop = the solve does not reach past the joint."
SH.sheet("LOCK_E1_wrist.png", "E1  hold the wrist's angle while dragging the arm (right elbow dragged up 150 mm, nothing else pinned)",
         [col("E1", a, k, "elbow up150") for a, k in (("D", "none"), ("HFx1", "none"), ("HFx1", "LOCK_rot"), ("HFx1", "PIN_rot"), ("HFx1", "PIN_loc"), ("HFx1", "PIN_both"))], FOOT)
SH.sheet("LOCK_E2_neck.png", "E2  lock the neck and sweep the body (feet pinned, chest dragged forward 150 mm)",
         [col("E2", a, k, "chest fwd150") for a, k in (("D", "none"), ("D", "LOCK_both"), ("HFx1", "none"), ("HFx1", "LOCK_rot"), ("HFx1", "LOCK_both"), ("HFx1", "PIN_rot"))], FOOT)
SH.sheet("LOCK_E3_shoulder.png", "E3  lock a shoulder so only the arm works (nothing pinned, right hand up 300 + forward 300 mm, beyond reach)",
         [col("E3", a, k, "out of reach: up300+fwd300") for a, k in (("D", "none"), ("D", "PIN_loc"), ("D", "LOCK_stop"), ("HFx1", "none"), ("HFx1", "LOCK_stop"), ("HFx1", "LOCK_both"))], FOOT)
SH.sheet("LOCK_E3_shoulder_inreach.png", "E3  shoulder, target IN reach (nothing pinned, right hand forward 300 + inward 250 mm)",
         [col("E3", a, k, "in reach: fwd300+in250") for a, k in (("D", "none"), ("D", "PIN_loc"), ("D", "LOCK_stop"), ("HFx1", "none"), ("HFx1", "LOCK_stop"), ("HFx1", "LOCK_both"))], FOOT)
SH.sheet("LOCK_E4_foot.png", "E4  pin a foot by location so it can roll (left foot pinned fully, hips dragged down 150 mm; kinds on the right foot)",
         [col(c, a, k, "hips down150") for c, a, k in (("E4", "D", "none"), ("E4", "D", "PIN_loc"), ("E4b", "D", "PIN_loc"), ("E4", "D", "PIN_both"), ("E4", "HFx1", "PIN_loc"), ("E4b", "HFx1", "PIN_loc"))],
         FOOT + "\nE4 columns 2 and 5: pin at the ankle point.  Columns 3 and 6: pin at the ball of the foot (toe base joint).")
SH.sheet("LOCK_E5_headtop.png", "E5  the locked part itself is dragged (feet pinned, top of the head pulled forward 120 mm)",
         [col("E5", a, k, "head top fwd120") for a, k in (("D", "none"), ("D", "LOCK_rot"), ("D", "LOCK_both"), ("HFx1", "none"), ("HFx1", "LOCK_both"), ("HFx1", "PIN_rot"))], FOOT)
json.dump(SH.SIZES, open(C.RW + "out/picture_sizes_locks.json", "w"), indent=1)
