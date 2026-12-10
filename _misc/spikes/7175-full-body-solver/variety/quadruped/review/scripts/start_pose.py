"""Reviewer: is a start pose made by hand with the FK controls read correctly? One control turned at a time (and all together); prints the clamped and unclamped read vs the rig (mm),
the joint that disagrees most, and the hinge angle the read gives. usage: -- <map json> <out json> <short=bone pairs: name:axis:deg,...>"""
import sys, os, json
CODE = os.environ.get("PUPPET_CODE", (__import__("os").environ.get("PUPPET_WORK", ".") + "/kit/v5_3/code")).replace("\\", "/")
for p in (CODE + "/solver", CODE):
    if p not in sys.path: sys.path.insert(0, p)
import bpy, numpy as np
from mathutils import Quaternion
import puppet as pp
A = sys.argv[sys.argv.index("--") + 1:]
R = pp.Rig(A[0], os.environ.get("TEMP", ".")); S = R.S
items = []
for t in A[2].split(","):
    j, ax, deg = t.split(":"); items.append((j, int(ax), float(deg)))
def ctrl(j):
    e = R.map["fk"].get(j)
    if e: return e["control"]
    tr = R.map.get("translate", {})
    return tr.get("control") if tr.get("anchor") == j else None
def apply(lst):
    R.reset_pose(None)
    for j, ax, deg in lst:
        v = [0, 0, 0]; v[ax] = 1; pb = R.pb[ctrl(j)]; q = Quaternion(v, np.radians(deg))
        if pb.rotation_mode == 'QUATERNION': pb.rotation_quaternion = q
        else: pb.rotation_euler = q.to_euler(pb.rotation_mode)
    R.vl.update(); P = R.joint_world()[0]; pc = R.read_pose()[0]; pu = R.read_pose(clamp=False)[0]
    d = np.linalg.norm(pc.P - P, axis=1) / R.K * 1e3; du = np.linalg.norm(pu.P - P, axis=1) / R.K * 1e3; k = int(np.argmax(d))
    return dict(turned=["%s %s %+g deg" % (j, "xyz"[ax], deg) for j, ax, deg in lst], read_vs_rig_mm=round(float(d.max()), 2), worst_joint=S.names[k], unclamped_vs_rig_mm=round(float(du.max()), 2))
out = [apply([it]) for it in items] + [apply(items)]
for o in out: print("START", o)
json.dump(out, open(A[1], "w"), indent=1)
