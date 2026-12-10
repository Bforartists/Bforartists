"""Reviewer's proposed map-checker test: TWIST EACH TRUNK CONTROL ABOUT ITS OWN AXIS AND READ BACK.
For every control the map writes for a trunk joint (hips, spine, chest, neck, head, the body control, IK targets of a trunk limb) in the current switch state, the control is turned
about its own bone axis (local Y) by +A, -A and +2A degrees. After the update the pose is read exactly as a press reads it (Rig.read_pose, clamp on and off), the puppet skeleton is
put in that pose (forward kinematics with the map's rest offsets) and compared with the joints the rig shows (Rig.joint_world): the READ-BACK GAP. A map passes when the twist adds
less than TOL mm to the gap the untouched rig has. Also: the puppet-skinned mesh against the rig's mesh (SkinProbe) at the read pose, to see whether the twist is in the mesh at all.
bforartists -b --factory-startup <blend> --python twistchk.py -- <map.json> <keep|fk> <out.json> [deg=20] [tol=5] [extra=ctrl1,ctrl2] [mesh=1]
"""
import sys, os, json, math
A = sys.argv[sys.argv.index("--") + 1:]
MAP, MODE, OUT = A[0], A[1], A[2]
OPT = dict(a.split("=", 1) for a in A[3:] if "=" in a)
CODE = os.environ.get("PUPPET_CODE", (__import__("os").environ.get("PUPPET_WORK", ".") + "/kit/v5_3/code")).replace("\\", "/")
for p_ in (CODE + "/solver", CODE):
    if p_ not in sys.path: sys.path.insert(0, p_)
import bpy
import numpy as np
from mathutils import Quaternion, Matrix
import puppet as pp
import solve_puppet as SP

DEG = float(OPT.get("deg", 20)); TOL = float(OPT.get("tol", 5)); MESH = OPT.get("mesh", "1") == "1"
R = pp.Rig(MAP, os.environ.get("TEMP", "."))
S = R.S; K = R.K
R.reset_pose("fk" if MODE == "fk" else None); R.vl.update()
st = SP.derive_stages(S, R.up, R.map.get("solver", {}).get("stages"))
trunk = set(int(j) for j in st["trunk_set"]) | {0}
for g in R.map.get("solver", {}).get("share_groups", []):
    trunk |= set(S.idx[n] for n in g)
items = R.plan("fk" if MODE == "fk" else "keep")
ctrls = []
for c, kind, j, g in items:
    if kind == "pole": continue
    if j in S.idx and S.idx[j] in trunk and c not in [x[0] for x in ctrls]: ctrls.append((c, kind, j))
for c in [x for x in OPT.get("extra", "").split(",") if x]:
    if c in R.pb and c not in [x[0] for x in ctrls]: ctrls.append((c, "extra", "-"))
probe = None
if MESH:
    try: probe = pp.SkinProbe(R); probe.set_rest() if False else None
    except Exception as ex: print("no skin probe", ex); probe = None
if probe is not None:
    # rest coordinates of the mesh = the rig at rest (every channel zero, switches as now)
    probe.x0 = probe.coords()


def mm(x): return float(x) / K * 1e3


def set_rot(pb, q):
    if pb.rotation_mode == 'QUATERNION': pb.rotation_quaternion = q
    elif pb.rotation_mode == 'AXIS_ANGLE': ax, an = q.to_axis_angle(); pb.rotation_axis_angle = (an, *ax)
    else: pb.rotation_euler = q.to_euler(pb.rotation_mode)


def measure():
    P, D = R.joint_world()
    out = {}
    for cl in (True, False):
        pose = R.read_pose(clamp=cl)[0]
        d = np.linalg.norm(pose.P - P, axis=1)
        out["gap_clamp" if cl else "gap_raw"] = round(mm(d.max()), 2)
        out["worst_clamp" if cl else "worst_raw"] = S.names[int(np.argmax(d))]
        if cl and probe is not None:
            m = probe.measure(pose); out["mesh_max"] = round(m["max"] / K, 1); out["mesh_regions"] = m["worst_regions"]
    return out


base = measure()
rows = []
for c, kind, j in ctrls:
    pb = R.pb[c]
    lo, ro = R.replace_info(c) if R.has_cons[c] else (0.0, 0.0)
    row = dict(control=c, kind=kind, joint=j, rot_replaced=round(ro, 2))
    if ro >= 0.999:
        row["skipped"] = "rotation replaced by a constraint in this state"; rows.append(row); print("TWIST", json.dumps(row)); continue
    q0 = (pb.rotation_quaternion.copy() if pb.rotation_mode == 'QUATERNION' else (Quaternion(pb.rotation_axis_angle[1:], pb.rotation_axis_angle[0]) if pb.rotation_mode == 'AXIS_ANGLE' else pb.rotation_euler.to_quaternion()))
    res = {}
    for a in (DEG, -DEG, 2 * DEG):
        set_rot(pb, q0 @ Quaternion((0, 1, 0), math.radians(a))); R.vl.update()
        res["%+d" % a] = measure()
    set_rot(pb, q0); R.vl.update()
    worst = max(res.values(), key=lambda r: r["gap_raw"])
    row.update(res=res, added_raw_mm=round(max(r["gap_raw"] for k, r in res.items() if abs(float(k)) <= DEG) - base["gap_raw"], 2),
               added_raw_2x_mm=round(res["%+d" % (2 * DEG)]["gap_raw"] - base["gap_raw"], 2),
               added_clamp_mm=round(max(r["gap_clamp"] for k, r in res.items() if abs(float(k)) <= DEG) - base["gap_clamp"], 2))
    row["verdict"] = "FAIL" if row["added_raw_mm"] > TOL else ("LIMIT" if row["added_clamp_mm"] > TOL else "pass")
    rows.append(row); print("TWIST", json.dumps({k: v for k, v in row.items() if k != "res"}), json.dumps({k: (v["gap_raw"], v["worst_raw"], v.get("mesh_max"), v.get("mesh_regions", [])[:2]) for k, v in res.items()}))
summary = dict(map=MAP, blend=bpy.data.filepath, mode=MODE, deg=DEG, tol=TOL, K=K, base=base, n=len(rows), fail=[r["control"] for r in rows if r.get("verdict") == "FAIL"],
               limit=[r["control"] for r in rows if r.get("verdict") == "LIMIT"], skipped=[r["control"] for r in rows if "skipped" in r],
               switches={"%s.%s" % (b, p): float(R.pb[b][p]) for b, p in R.switches})
print("SUMMARY", json.dumps(summary))
json.dump(dict(summary=summary, rows=rows), open(OUT, "w"), indent=1)
