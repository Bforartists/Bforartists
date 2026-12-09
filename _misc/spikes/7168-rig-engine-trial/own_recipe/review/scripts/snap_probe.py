"""The generic FK->IK / IK->FK copy (same rule as the tester's 40-line operator, re-implemented here), run on a rig
under several settings to find what causes the leftover error on Rigify.

  bforartists -b --factory-startup <file> --python snap_probe.py -- <tester adapter.json> <out.json> [variants json]

The adapter format is the tester's (configs/adapter_*.json): modes, snap pairs, fk_controls, deform list.
variants: list of {"name", "set": [{"path", "value"}]} applied before the test.
"""
import bpy, sys, os, json, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rr import R
from mathutils import Vector, Matrix

argv = sys.argv[sys.argv.index("--") + 1:]
AD = json.load(open(argv[0]))
OUT = argv[1]
VARIANTS = json.load(open(argv[2])) if len(argv) > 2 else [{"name": "as_is", "set": []}]
r = R(AD["armature"])
SN = AD["snap"]
DEF = AD["deform"]


def snapshot():
    r.upd()
    return {n: r.M(n) for n in DEF}


def diff(a, b):
    mm = max((a[n].translation - b[n].translation).length for n in a) * 1000
    worst = max(a, key=lambda n: (a[n].translation - b[n].translation).length)
    dg = 0
    for n in a:
        d = math.degrees(a[n].to_quaternion().rotation_difference(b[n].to_quaternion()).angle)
        dg = max(dg, min(d, 360 - d))
    return round(mm, 3), round(dg, 3), worst


CUR = []


def fk_pose():
    r.reset()
    r.apply_settings(CUR)
    for n, deg in zip(AD["fk_controls"], (30, 40, 20, 30)):
        r.local_rot(n, 0, deg)
    r.upd()


def snap_fk_to_ik():
    F = SN["fk_to_ik"]
    for z in F.get("zero", []):
        p = r.pb[z]
        p.location = (0, 0, 0); p.rotation_euler = (0, 0, 0); p.rotation_quaternion = (1, 0, 0, 0)
    r.upd()
    jobs = []
    for dst, src, via in F["matrix"]:
        via = via or src
        jobs.append((dst, r.M(src) @ r.rest(via).inverted() @ r.rest(dst)))
    pole = F["pole"]
    hip, knee, ank = r.head(pole["hip"]), r.head(pole["knee"]), r.head(pole["ankle"])
    ax = (ank - hip).normalized()
    k = (knee - hip) - ax * (knee - hip).dot(ax)
    dist = (r.bones[pole["control"]].head_local - r.bones[pole["knee"]].head_local).length
    newpole = knee + k.normalized() * dist
    for dst, M in jobs:
        r.set_world(dst, M)
    Mp = r.M(pole["control"])
    Mp.translation = newpole
    r.set_world(pole["control"], Mp)
    return {"fk_ankle": tuple(ank), "fk_knee": tuple(knee)}


res = {"adapter": os.path.basename(argv[0]), "variants": {}}
for V in VARIANTS:
    CUR[:] = V["set"]
    r.reset()
    r.apply_settings(AD["modes"]["ik"])
    r.apply_settings(AD["stretch"]["off"])
    r.apply_settings(V["set"])
    # FK -> IK
    r.apply_settings(AD["modes"]["fk"])
    fk_pose()
    A = snapshot()
    info = snap_fk_to_ik()
    r.apply_settings(AD["modes"]["ik"])
    B = snapshot()
    row = {"fk_to_ik_mm_deg_worstbone": diff(A, B)}
    row["per_bone_mm"] = {n: round((A[n].translation - B[n].translation).length * 1000, 2) for n in DEF}
    row["ankle_vs_fk_ankle_mm"] = round((r.head(AD["ankle"]) - Vector(info["fk_ankle"])).length * 1000, 2)
    row["knee_vs_fk_knee_mm"] = round((r.head(AD["knee"]) - Vector(info["fk_knee"])).length * 1000, 2)
    row["ik_target_vs_fk_ankle_mm"] = round((r.head(AD["ik_target"]) - Vector(info["fk_ankle"])).length * 1000, 2)
    row["upper_lower_scale_y"] = [round(r.M(AD["hip"]).to_scale().y / r.rest(AD["hip"]).to_scale().y, 4),
                                  round(r.M(AD["knee"]).to_scale().y / r.rest(AD["knee"]).to_scale().y, 4)]
    # IK -> FK from the IK pose we just got
    A2 = snapshot()
    targets = [(dst, r.M(src)) for dst, src in SN["ik_to_fk"]]
    for dst, M in targets:
        r.set_world(dst, M)
    r.apply_settings(AD["modes"]["fk"])
    row["ik_to_fk_mm_deg_worstbone"] = diff(A2, snapshot())
    res["variants"][V["name"]] = row
    print("SNAP", V["name"], json.dumps({k: v for k, v in row.items() if k != "per_bone_mm"}))
json.dump(res, open(OUT, "w"), indent=1)
