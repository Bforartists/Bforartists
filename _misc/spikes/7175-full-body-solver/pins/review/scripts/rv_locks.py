"""Locks and pin kinds (claims 5, 6 and point 3). The owner's four examples, each joint under each kind, solved with the kit default (D)
and with the recommended form (HFx1, mine). Plain Python. Writes out/locks_<form>.json and .npz (poses for pictures).
Kinds (my definitions):
  none        nothing on the joint
  PIN_loc     the joint's point held in the world (kit pin)
  PIN_rot     the joint's world orientation held (kit hold_orientation, weight 3000 = the kit's orientation pin weight), position free
  PIN_both    both (kit pin + pins.orient)
  LOCK_rot    the joint's own rotation is not solved: the part beyond it stays rigid with the part before it (my copy: frozen columns)
  LOCK_stop   the solve does not reach past the joint: every joint on the far side of it (seen from the drag) is frozen, the body position too
  LOCK_both   LOCK_stop + LOCK_rot
  LOCKw_rot   the tester's 'world reading' of a rotation lock (= hold orientation), to show it is PIN_rot"""
import sys, os
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import rv_core as C
from rv_core import mx, UP, FWD, RIGHT, LEFT
from skel_gen import rot_angle_deg

form = sys.argv[1] if len(sys.argv) > 1 else "lim"
B = C.Body(form); S = B.S; ix = B.ix; p = lambda n: B.P(mx(n))


def subtree(j): return [k for k in range(S.N) if k == j or S.anc[k, j]]


def far_side(jn, dname):
    j = ix[mx(jn)]; dj = ix[mx(dname)]; sub = set(subtree(j))
    if dj in sub: return [S.names[k].replace(C.MX, "") for k in S.dof_joints if k not in sub], True        # drag below: freeze the rest of the body and its position
    return [S.names[k].replace(C.MX, "") for k in S.dof_joints if k in sub and k != j], False             # drag elsewhere: freeze what hangs below the joint


def kind_args(kind, jn, dname, base_parts, base_orient):
    parts = list(base_parts); orient = list(base_orient); frozen = []; root = False; hold = []
    pid = {"RightHand": "wristR", "Neck": "neck", "RightArm": "shR", "RightFoot": "ankleR", "RightToeBase": "toeR", "Head": "head"}[jn]
    if kind in ("PIN_loc", "PIN_both"): parts.append(pid)
    if kind == "PIN_both": orient.append(jn)
    if kind in ("PIN_rot", "LOCKw_rot"): hold.append(jn)
    if kind in ("LOCK_rot", "LOCK_both"): frozen.append(jn)
    if kind in ("LOCK_stop", "LOCK_both"):
        f, r = far_side(jn, dname); frozen += f; root = root or r
    return parts, orient, sorted(set(frozen)), root, hold


C.PARTS["toeR"] = ["RightToeBase"]; C.ORIENT_J["toeR"] = "RightToeBase"
tip = p("RightHand.tip")
feet = ["footL", "footR"]; fo = ["LeftFoot", "RightFoot"]
CASES = {
    # E1 hold the wrist's angle while dragging the arm (the elbow is dragged; nothing else pinned / feet pinned)
    "E1": dict(joint="RightHand", base=([], []), note="drag the right elbow; kinds on the right wrist",
               drags=[("elbow up150", "RightForeArm", p("RightForeArm") + 0.15 * UP), ("elbow fwd150+up100", "RightForeArm", p("RightForeArm") + 0.15 * FWD + 0.10 * UP),
                      ("elbow down200+in100", "RightForeArm", p("RightForeArm") - 0.20 * UP + 0.10 * LEFT)]),
    # E2 lock the neck and sweep the body (feet pinned, chest and hips dragged)
    "E2": dict(joint="Neck", base=(feet, fo), note="feet pinned; drag chest or hips; kinds on the neck",
               drags=[("chest fwd150", "Spine2", p("Spine2") + 0.15 * FWD), ("chest right120", "Spine2", p("Spine2") + 0.12 * RIGHT), ("hips down120+fwd60", "Hips", p("Hips") - 0.12 * UP + 0.06 * FWD),
                      ("chest back100+down60", "Spine2", p("Spine2") - 0.10 * FWD - 0.06 * UP)]),
    # E2b the same with nothing pinned and the hand pulled (the head is not on the dragged path)
    "E2b": dict(joint="Neck", base=([], []), note="nothing pinned; pull the right hand; kinds on the neck",
                drags=[("hand up300+fwd300", "RightHand.tip", tip + 0.3 * UP + 0.3 * FWD), ("hand fwd400+in300", "RightHand.tip", tip + 0.4 * FWD + 0.3 * LEFT)]),
    # E3 lock a shoulder so only the arm works (nothing pinned; targets in and out of reach)
    "E3": dict(joint="RightArm", base=([], []), note="nothing pinned; pull the right hand; kinds on the right shoulder joint",
               drags=[("in reach: fwd300+in250", "RightHand.tip", tip + 0.30 * FWD + 0.25 * LEFT), ("in reach: down400+fwd200", "RightHand.tip", tip - 0.40 * UP + 0.20 * FWD),
                      ("out of reach: up300+fwd300", "RightHand.tip", tip + 0.3 * UP + 0.3 * FWD)]),
    # E4 pin a foot by location so it can roll (right foot under each kind at the ankle and at the ball; left foot pinned fully; hips dragged)
    "E4": dict(joint="RightFoot", base=(["footL"], ["LeftFoot"]), note="left foot pinned fully; drag hips; kinds on the right ankle",
               drags=[("hips down150", "Hips", p("Hips") - 0.15 * UP), ("hips fwd150+down60", "Hips", p("Hips") + 0.15 * FWD - 0.06 * UP), ("hips back120+down80", "Hips", p("Hips") - 0.12 * FWD - 0.08 * UP)]),
    # E5 the locked part itself is dragged (tester's K7 idea, own targets): feet pinned, head top pulled; kinds on the neck
    "E5": dict(joint="Neck", base=(feet, fo), note="feet pinned; pull the top of the head; kinds on the neck",
               drags=[("head top fwd120", "HeadTop_End.tip", p("HeadTop_End.tip") + 0.12 * FWD), ("head top left120+down60", "HeadTop_End.tip", p("HeadTop_End.tip") + 0.12 * LEFT - 0.06 * UP)]),
    "E4b": dict(joint="RightToeBase", base=(["footL"], ["LeftFoot"]), note="left foot pinned fully; drag hips; kinds on the right ball of the foot",
                drags=[("hips down150", "Hips", p("Hips") - 0.15 * UP), ("hips fwd150+down60", "Hips", p("Hips") + 0.15 * FWD - 0.06 * UP), ("hips back120+down80", "Hips", p("Hips") - 0.12 * FWD - 0.08 * UP)]),
}
KINDS = ["none", "PIN_loc", "PIN_rot", "PIN_both", "LOCK_rot", "LOCK_stop", "LOCK_both", "LOCKw_rot"]
out = []; arr = {k: [] for k in ("P0", "P1", "W1", "target")}
for cn, cs in CASES.items():
    jn = cs["joint"]; j = ix[mx(jn)]
    for appr in ("D", "HFx1", "F1"):
        for kind in KINDS:
            for lab, dname, tgt in cs["drags"]:
                parts, orient, frozen, root, hold = kind_args(kind, jn, dname, *cs["base"])
                sol = C.make(B, appr, orient=orient, frozen=frozen, frozen_root=root, hold=hold, hold_w=3000.0, drag=dname)
                p0 = C.rest(B); p1, info = C.drag(B, sol, p0, dname, tgt, parts)
                r = C.measure(B, p0, p1, info)
                par = S.parent[j]
                rec = dict(case=cn, approach=appr, kind=kind, label=lab, miss=r["miss_mm"], pin_max=r["pin_max_mm"],
                           joint_move_mm=float(np.linalg.norm(p1.P[j] - p0.P[j]) * 1e3), joint_world_turn_deg=float(rot_angle_deg(p0.W[j], p1.W[j])),
                           joint_local_turn_deg=float(rot_angle_deg(p0.L[j], p1.L[j])), head_world_turn_deg=r["head_turn_deg"],
                           move=r["move"], frozen=frozen, frozen_root=root, P1=p1.P)
                # toe roll: angle of the foot bone (ankle -> toe base) against the floor
                if cn.startswith("E4"):
                    a, b_ = ix[mx("RightFoot")], ix[mx("RightToeBase")]
                    v0 = p0.P[b_] - p0.P[a]; v1 = p1.P[b_] - p1.P[a]
                    rec["foot_pitch_change_deg"] = float(np.degrees(np.arcsin(np.clip(v1[2] / np.linalg.norm(v1), -1, 1)) - np.arcsin(np.clip(v0[2] / np.linalg.norm(v0), -1, 1))))
                    rec["toe_move_mm"] = float(np.linalg.norm(p1.P[b_] - p0.P[b_]) * 1e3)
                out.append(rec)
                arr["P0"].append(p0.P); arr["P1"].append(p1.P); arr["W1"].append(p1.W); arr["target"].append(info["target"])
                print("%-4s %-5s %-9s %-26s miss %6.1f pin %5.2f joint %6.0f mm wturn %5.1f lturn %5.1f | head %4.0f chest %4.0f hips %4.0f handL %4.0f footR %4.0f %s" % (
                    cn, appr, kind, lab, rec["miss"], rec["pin_max"], rec["joint_move_mm"], rec["joint_world_turn_deg"], rec["joint_local_turn_deg"],
                    r["move"]["head"], r["move"]["chest"], r["move"]["hips"], r["move"]["handL"], r["move"]["footR"],
                    ("pitch %.1f toe %.0f" % (rec["foot_pitch_change_deg"], rec["toe_move_mm"])) if "foot_pitch_change_deg" in rec else ""), flush=True)
# pairwise: how far each kind's end pose is from 'none' and from PIN_rot (max joint difference, mm), per case and approach
diffs = {}
for cn in CASES:
    for appr in ("D", "HFx1", "F1"):
        for kind in KINDS:
            a = [r["P1"] for r in out if r["case"] == cn and r["approach"] == appr and r["kind"] == kind]
            n = [r["P1"] for r in out if r["case"] == cn and r["approach"] == appr and r["kind"] == "none"]
            pr = [r["P1"] for r in out if r["case"] == cn and r["approach"] == appr and r["kind"] == "PIN_rot"]
            diffs["%s|%s|%s" % (cn, appr, kind)] = dict(vs_none=float(max(np.abs(x - y).max() for x, y in zip(a, n)) * 1e3), vs_pin_rot=float(max(np.abs(x - y).max() for x, y in zip(a, pr)) * 1e3))
print("\nmax joint difference (mm) to 'none' / to 'PIN_rot'")
for k, v in diffs.items(): print("%-28s %8.2f %8.2f" % (k, v["vs_none"], v["vs_pin_rot"]))
for r in out: r.pop("P1")
C.dump(C.RW + "out/locks_%s.json" % form, dict(records=out, diffs=diffs, kinds=KINDS, cases={k: dict(joint=v["joint"], note=v["note"]) for k, v in CASES.items()}))
np.savez_compressed(C.RW + "out/locks_%s.npz" % form, **{k: np.array(v) for k, v in arr.items()})
