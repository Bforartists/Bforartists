"""V1 wrist, V2 head, V3 foot: the same joint under each kind of pin and lock.
kinds: none | Ploc | Prot | Pboth (world space) | Lloc | Lrotl | Lrotw | Lboth (hierarchy) | Lloc_k Lrotl_k Lboth_k (locks through the kit's stiffness table only: k = 1e7)
Reference for a location lock: the frame of the grandparent of the joint (a joint's location in its parent's frame is fixed by the bone length, so only the grandparent frame gives a lock anything to do):
  Lloc  = rotation of the joint's parent frozen (the joint keeps its place in the grandparent's frame), its own rotation free
  Lrotl = the joint's own rotation and everything beyond frozen (keeps its local rotation relative to the parent), location free
  Lrotw = world orientation of the joint and everything beyond held (soft task, weight 3000)
  Lboth = Lloc + Lrotl"""
import sys
sys.path.insert(0, (__import__("os").environ.get("PUPPET_WORK", ".") + "/pins/scripts"))
import numpy as np, pinslib as pl, scen as sc
from pinslib import mx
a = sys.argv[sys.argv.index("--") + 1:]
scens = (a[a.index("--scen") + 1] if "--scen" in a else "V1,V2,V3").split(",")
R, m = pl.make_rig(limits=True); S = R.S; ix = S.idx
R.map["pins"]["parts"].update(sc.PARTS)
P0 = S.P0
def p(n): return P0[ix[mx(n)]]
UP, FWD, OUTR, OUTL = sc.UP, sc.FWD, sc.OUTR, sc.OUTL
feet_both = dict(pinned=["footL", "footR"], orient=[mx("LeftFoot"), mx("RightFoot")])
# V1: elbow swung about the wrist (distance kept) 40 degrees up, forward, down, back
wr = p("RightHand"); el = p("RightForeArm"); Lf = np.linalg.norm(el - wr); d0 = (el - wr) / Lf
def swing(dirv, ang=40.0):
    a_ = np.radians(ang); return wr + Lf * (np.cos(a_) * d0 + np.sin(a_) * dirv)
V1T = [("elbow swing up 40", mx("RightForeArm"), swing(UP)), ("elbow swing fwd 40", mx("RightForeArm"), swing(FWD)), ("elbow swing down 40", mx("RightForeArm"), swing(-UP)), ("elbow swing back 40", mx("RightForeArm"), swing(-FWD))]
hips = mx("Hips")
V2T = [("hips fwd60", hips, p("Hips") + 0.06 * FWD), ("hips right60", hips, p("Hips") + 0.06 * OUTR), ("hips back60", hips, p("Hips") - 0.06 * FWD), ("hips down30+fwd60", hips, p("Hips") - 0.03 * UP + 0.06 * FWD)]
V3T = [("hips down100", hips, p("Hips") - 0.10 * UP), ("hips down150", hips, p("Hips") - 0.15 * UP), ("hips left100", hips, p("Hips") + 0.10 * OUTL), ("hips fwd100", hips, p("Hips") + 0.10 * FWD)]
foot_R_full = dict(pinned=["footR"], orient=[mx("RightFoot")])
tip = p("RightHand.tip"); V1bT = [("tip up100", mx("RightHand.tip"), tip + 0.1 * UP), ("tip fwd100", mx("RightHand.tip"), tip + 0.1 * FWD), ("tip down100", mx("RightHand.tip"), tip - 0.1 * UP), ("tip back100", mx("RightHand.tip"), tip - 0.1 * FWD)]
SPEC = {"V1b": dict(joint=mx("RightHand"), label="wrist R", targets=V1bT, base=dict(pinned=["hips"], orient=[mx("Hips")]), note="drag the fingertip; the wrist under each kind of pin and lock"),
        "V1": dict(joint=mx("RightHand"), label="wrist R", targets=V1T, base=dict(pinned=["hips"], orient=[mx("Hips")]), note="drag the arm by the elbow; the wrist under each kind of pin and lock"),
        "V2": dict(joint=mx("Head"), label="head", targets=V2T, base=feet_both, note="pull the hips (both feet pinned); the head under each kind of pin and lock"),
        "V3": dict(joint=mx("LeftFoot"), label="foot L", targets=V3T, base=foot_R_full, note="pull the hips (right foot pinned, location + rotation); the left foot under each kind of pin and lock")}
def subtree_dof(j): return [k for k in range(S.N) if (k == j or S.anc[k, j]) and not S.is_end[k]]
KINDS = ["none", "Ploc", "Prot", "Pboth", "Lloc", "Lrotl", "Lrotw", "Lboth", "Lloc_k", "Lrotl_k", "Lboth_k"]
for sn in scens:
    sp = SPEC[sn]; J = sp["joint"]; j = ix[J]; par = int(S.parent[j]); part = "tj"; R.map["pins"]["parts"][part] = [J]
    sub = subtree_dof(j)
    for kind in KINDS:
        pinned = list(sp["base"]["pinned"]); orient = list(sp["base"]["orient"]); frozen = []; hold = []; marker = None; mode = None
        if kind == "Ploc": pinned.append(part)
        if kind == "Pboth": pinned.append(part); orient.append(J)
        if kind == "Prot": hold = [S.names[k] for k in [j]]
        if kind.startswith("Lloc") or kind.startswith("Lboth"): frozen += [S.names[par]]
        if kind.startswith("Lrotl") or kind.startswith("Lboth"): frozen += [S.names[k] for k in sub]
        if kind == "Lrotw": hold = [S.names[k] for k in sub]
        if kind.endswith("_k"):
            kv = np.ones(S.N)
            for n in frozen: kv[ix[n]] = 1e7
            solver = pl.make_solver(R, orient=orient, k=kv)
        elif frozen:
            solver = pl.make_solver_x(R, orient=orient, frozen=frozen)
        elif hold:
            solver = pl.make_solver(R, orient=orient, hold_joints=[ix[n] for n in hold], hold_w=3000.0, hold_when_dragged=True)
        else:
            solver = pl.make_solver(R, orient=orient)
        recs = []; arrs = {k: [] for k in ("P0", "P1", "M0", "M1", "target", "start", "pin_j")}
        for lab, dname, tgt in sp["targets"]:
            pl.reset(R); pose = R.rest_pose()
            rec, _, ar = pl.run_drag(R, solver, pose, ix[dname], tgt, pinned)
            rec["label"] = lab
            rec["test_joint_move_mm"] = float(np.linalg.norm(ar["P1"][j] - ar["P0"][j]) * 1e3)
            rec["test_joint_world_turn_deg"] = rec["world_turn_all_deg"][j]; rec["test_joint_local_turn_deg"] = rec["joint_turn_all_deg"][j]
            rec["parent_joint_local_turn_deg"] = rec["joint_turn_all_deg"][par]
            rec["frozen_local_turn_max_deg"] = float(max([rec["joint_turn_all_deg"][ix[n]] for n in frozen], default=0.0))
            rec["frozen_names"] = frozen; rec["hold_names"] = hold
            recs.append(rec)
            for k in arrs: arrs[k].append(ar[k] if k != "pin_j" else np.pad(ar[k], (0, 12 - len(ar[k])), constant_values=-1))
            print(sn, kind, lab, "miss %.1f | joint moved %.0f mm turned world %.1f local %.1f | parent turn %.1f frozen turn %.2f | head %.0f hips %.0f footL %.0f footR %.0f | pin %.2f exc %.1f" % (
                rec["target_miss_mm"], rec["test_joint_move_mm"], rec["test_joint_world_turn_deg"], rec["test_joint_local_turn_deg"], rec["parent_joint_local_turn_deg"], rec["frozen_local_turn_max_deg"],
                rec["named_move_mm"]["head"], rec["named_move_mm"]["hips"], rec["named_move_mm"]["footL"], rec["named_move_mm"]["footR"], rec["pin_move_max_mm"], rec["limit_excess_max_deg"]), flush=True)
        meta = dict(scenario=sn, variant=kind, note=sp["note"], test_joint=J, test_label=sp["label"], pinned=pinned, pin_labels={q: [sc.PART_LABEL[q][0], sc.PART_LABEL[q][1]] for q in pinned if q in sc.PART_LABEL},
                    base_pinned=sp["base"]["pinned"], targets=[t[0] for t in sp["targets"]], joint_names=S.names, records=recs, lock_joint_ids=[ix[n] for n in frozen] + [ix[n] for n in hold],
                    frozen=frozen, hold=hold)
        pl.dump(pl.W + "results/%s_%s.json" % (sn, kind), meta)
        np.savez_compressed(pl.W + "results/npz/%s_%s.npz" % (sn, kind), **{k: np.array(v) for k, v in arrs.items()})
