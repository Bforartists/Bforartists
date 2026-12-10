"""Own fit check: 15 solved poses (5 map scenarios x 3 sizes) written absolute (no press) with R.fit in FK and in IK.
Joint position error (mm) and orientation error (deg) between the rig's deform joints and the puppet pose, updates used, settled.
args: [cap] [min_updates]   env PUPPET_SAMEB / PUPPET_NIL are the frozen kit's own diagnosis switches."""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rvlib import *
A = sys.argv[sys.argv.index("--") + 1:]
cap = int(A[0]) if A else 10; mu = int(A[1]) if len(A) > 1 else 2
rows = []
for name in ["reach", "crouch", "step", "twist", "knee"]:
    for size in (0.4, 0.7, 1.0):
        sc_ = R.scenario(name, size)
        pose, pins, ms, _ = pp.solve_drag(R, SLV, sc_, mode="fk")
        for mode in ("fk", "ik"):
            reset(mode); R.clear_base()      # solve_drag presses a session: its press base must not be used by the absolute fit
            fr = R.fit(pose, mode, cap=cap, min_updates=mu)
            dist, angd = R.shift(pose)
            m = mesh_mm()
            rows.append(dict(scenario=name, size=size, mode=mode, joint_mm=float(dist.max() * 1e3 / R.K), angle_deg=float(angd.max()), updates=fr["updates"], settled=fr["settled"],
                             change_mm=fr["change_mm"], worst_joint=S.names[int(dist.argmax())]))
            log("FIT %-7s %.1f %s joint %.4f mm angle %.3f deg updates %d settled %s last change %s" % (name, size, mode, rows[-1]["joint_mm"], rows[-1]["angle_deg"], fr["updates"], fr["settled"],
                                                                                                    ["%.4f" % c for c in fr["change_mm"][-3:]]))
out = dict(version=VER, env=dict(PUPPET_SAMEB=os.environ.get("PUPPET_SAMEB"), PUPPET_NIL=os.environ.get("PUPPET_NIL")), cap=cap, min_updates=mu, rows=rows)
for mode in ("fk", "ik"):
    r = [x for x in rows if x["mode"] == mode]
    out[mode] = dict(joint_mm_max=max(x["joint_mm"] for x in r), angle_deg_max=max(x["angle_deg"] for x in r), updates_max=max(x["updates"] for x in r),
                     updates_mean=float(np.mean([x["updates"] for x in r])), settled=sum(x["settled"] for x in r), n=len(r))
    log("FIT SUMMARY", mode, json.dumps(out[mode]))
dump("fit.json", out)
