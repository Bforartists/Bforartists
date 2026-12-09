import sys, math, json, numpy as np
sys.path.insert(0,'code'); sys.path.insert(0,'code/p2')
import lab
from skel import log_b
KW = dict(scheme="soft", w_pin=3000.0, w_drag=30.0)
for name in ["sky", "Mixamo X Bot", "wooden doll", "MrBHead", "Rigify human (part 1)"]:
    rows = []
    for label, clav, lock_clav, spine in (("default clav +-0.4rad", None, False, None), ("clav +-40deg", 40, False, None), ("clav +-80deg", 80, False, None), ("clav locked", None, True, None), ("clav 80 + spine +-60deg", 80, False, 60)):
        S = lab.load(name, mode="anat_ankle", ankle_dorsi=45.0)
        if clav:
            for s in "LR": j = S.idx["clav_" + s]; S.lo[j] = -math.radians(clav); S.hi[j] = math.radians(clav)
        if spine:
            for n in ("spine1", "spine2", "spine3"): j = S.idx[n]; S.lo[j] = -math.radians(spine); S.hi[j] = math.radians(spine)
        if lock_clav:
            S.dof_joints = [j for j in S.dof_joints if not S.names[j].startswith("clav")]
            S.total_dof = 3 + sum(1 if S.is_hinge[j] else 3 for j in S.dof_joints)
        r, poses, tg = lab.run_case(S, "D5", KW)
        cj = [S.idx["clav_L"], S.idx["clav_R"]]
        cmax = max(math.degrees(np.abs(p.rv[j]).max()) for p in poses for j in cj)
        atlim = sum(1 for p in poses if any(np.any(np.abs(np.abs(p.rv[j]) - S.hi[j]) < 1e-4) for j in cj))
        rows.append((label, round(r["drag_err_mm"]["mean"], 2), round(r["drag_err_mm"]["max"], 1), round(r["hand_slip_mm"]["max"], 2), round(cmax, 1), atlim))
    print(name); [print("   ", x) for x in rows]
