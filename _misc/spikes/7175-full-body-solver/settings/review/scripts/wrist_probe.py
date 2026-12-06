"""D5 on T-pose rigs: pins on the wrist joints (spike) vs pins on the palm end (hand_end) with a free wrist (hand joint gets 3 DOF,
wrist limit +-70 deg per axis), vs the wrist pinned with the hand's orientation also pinned (a stricter 'hold the hand' pin)."""
import sys, math, json, numpy as np
sys.path.insert(0,'code'); sys.path.insert(0,'code/p2')
import lab
from skel import Pose, log_b
from solver2 import M2DLS2
from drags2 import make_drag_gen2, STEPS
KW = dict(scheme="soft", w_pin=3000.0, w_drag=30.0)
for name in ["sky", "Mixamo X Bot", "wooden doll", "MrBHead", "Rigify human (part 1)", "Body Mechanics Jill"]:
    for variant in ("wrist pin (spike)", "palm pin + free wrist"):
        S = lab.load(name, mode="anat_ankle", ankle_dorsi=45.0)
        if variant.startswith("palm"):
            for s in "LR":
                j = S.idx["hand_" + s]; S.dof_joints.append(j); S.lo[j] = -math.radians(70); S.hi[j] = math.radians(70)
            S.dof_joints.sort(); S.total_dof = 3 + sum(1 if S.is_hinge[j] else 3 for j in S.dof_joints)
        pins, dj, tg, info = make_drag_gen2(S, "D5")
        if variant.startswith("palm"):
            pins = [(j, p) for j, p in pins if not S.names[j].startswith("hand")] + [(S.idx["hand_end_" + s], S.P0[S.idx["hand_end_" + s]].copy()) for s in "LR"]
        sol = M2DLS2(S, vec=True, drag_clamp=0.10 * info["drag_scale"], **KW); pose = Pose(S)
        de, hs, wr = [], [], []
        for k in range(STEPS):
            pose = sol.solve(pose, pins, (dj, tg[k])); de.append(np.linalg.norm(pose.P[dj] - tg[k]) * 1e3)
            hs.append(max(np.linalg.norm(pose.P[j] - p) for j, p in pins if S.names[j].startswith("hand")) * 1e3)
            wr.append(max(math.degrees(np.linalg.norm(pose.rv[S.idx["hand_" + s]])) for s in "LR"))
        print("%-24s %-24s D5 drag miss mean %.1f max %.1f | hand pin slip max %.2f | wrist bend max %.1f deg" % (name, variant, np.mean(de), np.max(de), np.max(hs), np.max(wr)), flush=True)
