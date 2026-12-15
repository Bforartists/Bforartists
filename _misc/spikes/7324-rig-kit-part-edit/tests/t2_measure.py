# SPDX-License-Identifier: GPL-2.0-or-later
"""T2 (#7324): the refit measured. The same hand-made arm (test_part_arm.blend) and the recipe arm are built at the arm joints of four bodies (both sides: the right side
is the mirrored refit) and compared:
  joint error     the deform bones' heads and tails against the placed shoulder, elbow, wrist, hand tip (mm)
  pole plane      the pole bone's distance from the plane of the three joints (mm) and whether it lies on the side the elbow bends to
  IK at rest      the deform bones posed by the rig at rest (IK on, then FK on) against their rest bones: a jump shows as a distance (mm)
  snap residual   FK to IK and IK to FK with the #7179 operators (the part's own tags): deform bones before and after (mm, degrees)
Writes results/t2_measure.json. Headless, no GPU."""
import sys, os, json, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tcommon import *
import bfa_rigging
from bfa_rigging import drop, ops, limb, tube, contract as C, refit, build as B
from mathutils import Vector, Matrix

BODIES = [("light", "mesh__biped_light.blend", "ref_light.json"), ("heavy", "mesh__biped_heavy.blend", "ref_heavy.json"),
          ("female", "mesh__body_female_stylized.blend", "ref_body_female_stylized.json"), ("male", "mesh__body_male_stylized.blend", "ref_body_male_stylized.json")]
SRC_BLEND = os.path.join(W, "blend", "test_part_arm.blend")
res = dict(bodies={}, program=bpy.app.version_string)


def load_part():
    """the hand-made arm and its contract, kept as JSON so it survives opening the body files; the arm is appended again for every build"""
    with bpy.data.libraries.load(SRC_BLEND, link=False) as (src, dst):
        dst.objects = ["Arm FKIK"]
    o = dst.objects[0]
    return o


def pose_positions(rig, names):
    rig.update_tag()
    bpy.context.view_layer.update()
    return {n: (Vector(rig.pose.bones[n].head), Vector(rig.pose.bones[n].tail)) for n in names}


def at_rest_jump(rig, names, ik):
    """IK (ik = 1) or FK (0) at rest: the deform bones' evaluated heads and tails against their rest bones (rig space), worst, mm"""
    sw = [b for b in rig.pose.bones if "ik" in b.keys() and b.get("ik") is not None and not b.name.startswith("MCH")]
    for b in sw:
        b["ik"] = float(ik)
    P = pose_positions(rig, names)
    worst = 0.0
    for n in names:
        rb = rig.data.bones[n]
        worst = max(worst, (P[n][0] - rb.head_local).length, (P[n][1] - rb.tail_local).length)
    for b in sw:
        b["ik"] = 1.0
    return worst * 1000


def pose_def(rig, names):
    rig.update_tag()
    bpy.context.view_layer.update()
    out = {}
    for n in names:
        p = rig.pose.bones[n]
        mw = rig.matrix_world @ p.matrix
        out[n] = (Vector(mw.translation), Vector(mw.col[1][:3]).normalized(), Vector(mw.col[0][:3]).normalized(), rig.matrix_world @ p.tail)
    return out


def residual(a, b):
    mm = deg = 0.0
    for n in a:
        h1, y1, x1, t1 = a[n]
        h2, y2, x2, t2 = b[n]
        mm = max(mm, (h1 - h2).length * 1000, (t1 - t2).length * 1000)
        for u, v in ((y1, y2), (x1, x2)):
            deg = max(deg, math.degrees(math.acos(max(-1.0, min(1.0, float(u.dot(v)))))))
    return round(mm, 3), round(deg, 3)


def tagged(rig):
    """the controls of the part by their #7179 tags"""
    ids = {int(b["bfa_rig_id"]): b.name for b in rig.data.bones if "bfa_rig_id" in b}
    ik_ctl = next(b.name for b in rig.data.bones if b.get("bfa_rig_mode") == "ik" and b.get("bfa_rig_role") == "joint")
    fk = sorted((b for b in rig.data.bones if b.get("bfa_rig_mode") == "fk"), key=lambda b: int(b["bfa_rig_index"]))
    return ik_ctl, [b.name for b in fk]


def snap_run(rig, defn_names):
    ik_ctl, fks = tagged(rig)
    pb = rig.pose.bones
    bpy.context.view_layer.objects.active = rig
    for o in bpy.context.view_layer.objects:
        o.select_set(o == rig)
    if rig.mode != 'POSE':
        bpy.ops.object.mode_set(mode='POSE')
    rig.data.bones.active = rig.data.bones[ik_ctl]
    IKH = pb[ik_ctl]

    def run(op, **kw):
        with bpy.context.temp_override(object=rig, active_object=rig, active_pose_bone=IKH):
            r = getattr(bpy.ops.bfa_rig, op)(**kw)
        return r, dict(ops.LAST)
    out = {}
    M0 = IKH.matrix.copy()
    IKH.matrix = Matrix.Translation(Vector((0.06, -0.12, -0.18))) @ M0 @ Matrix.Rotation(math.radians(25), 4, 'X')
    A = pose_def(rig, defn_names)
    r, last = run("snap_fk_to_ik")
    IKH["ik"] = 0.0
    B_ = pose_def(rig, defn_names)
    out["fk_to_ik"] = dict(result=list(r), residual_mm_deg=residual(A, B_))
    for n_, e in zip(fks, ((0.3, -0.4, 0.2), (0.9, 0.0, 0.15), (-0.4, 0.3, 0.0))):
        pb[n_].rotation_mode = 'XYZ'
        pb[n_].rotation_euler = e
    A = pose_def(rig, defn_names)
    r, last = run("snap_ik_to_fk")
    IKH["ik"] = 1.0
    B_ = pose_def(rig, defn_names)
    out["ik_to_fk"] = dict(result=list(r), residual_mm_deg=residual(A, B_))
    for p in pb:
        p.location = (0, 0, 0)
        p.rotation_euler = (0, 0, 0)
        p.rotation_quaternion = (1, 0, 0, 0)
    IKH["ik"] = 1.0
    bpy.ops.object.mode_set(mode='OBJECT')
    return out


def plane_stats(P_sh, P_el, P_wr, pole):
    n = (P_el - P_sh).cross(P_wr - P_sh)
    if n.length < 1e-9:
        return None, None
    n.normalize()
    dist = abs((pole - P_sh).dot(n))
    bend = (P_el - P_sh) - (P_wr - P_sh) * ((P_el - P_sh).dot(P_wr - P_sh) / (P_wr - P_sh).length_squared)
    side_ok = (pole - P_el).dot(bend) > 0
    return dist * 1000, bool(side_ok)


ops.register()
for key, blendf, reff in BODIES:
    bpy.ops.wm.open_mainfile(filepath=os.path.join(W, "blend", blendf))
    mesh = next(o for o in bpy.data.objects if o.type == 'MESH' and o.name == SUBJECTS[key]["obj"])
    R = json.load(open(os.path.join(W, "blend", reff)))
    MB = mesh.matrix_world
    per = {}
    for sd in ("L", "R"):
        lmk = {k: MB @ Vector(v) for k, v in R[sd].items() if v and k in ("shoulder", "elbow", "wrist", "hand_tip")}
        rec = dict()
        # recipe arm
        rep_a = B.build_part("arm", lmk, side=sd, variant="arm", name="Recipe %s %s" % (key, sd), mesh=None)
        rig_a = bpy.data.objects[rep_a["armature"]]
        # hand-made arm, refitted
        src = load_part()
        c = C.read(src)
        t0 = __import__("time").perf_counter()
        rep_b = refit.build_armature_part(c, c["variants"][0]["id"], src, lmk, side=sd, name="Refit %s %s" % (key, sd))
        t_refit = (__import__("time").perf_counter() - t0) * 1000
        rig_b = bpy.data.objects[rep_b["armature"]]
        s = ".%s" % sd
        # joint error
        A = {"shoulder": rig_a.data.bones["DEF-upper_arm" + s].head_local, "elbow": rig_a.data.bones["DEF-forearm" + s].head_local, "wrist": rig_a.data.bones["DEF-hand" + s].head_local,
             "hand_tip": rig_a.data.bones["DEF-hand" + s].tail_local}
        nm = rep_b["name_map"]
        Bj = {"shoulder": rig_b.data.bones[nm["DEF-upper.L"]].head_local, "elbow": rig_b.data.bones[nm["DEF-fore.L"]].head_local, "wrist": rig_b.data.bones[nm["DEF-hand.L"]].head_local,
              "hand_tip": rig_b.data.bones[nm["DEF-hand.L"]].tail_local}
        je_a = {k: round((Vector(A[k]) - lmk[k]).length * 1000, 4) for k in lmk}
        je_b = {k: round((Vector(Bj[k]) - lmk[k]).length * 1000, 4) for k in lmk}
        # pole plane
        pa = rig_a.data.bones["ik_arm_pole" + s].head_local
        pbn = rig_b.data.bones[nm["pole.L"]].head_local
        ps_a = plane_stats(Vector(A["shoulder"]), Vector(A["elbow"]), Vector(A["wrist"]), Vector(pa))
        ps_b = plane_stats(Vector(Bj["shoulder"]), Vector(Bj["elbow"]), Vector(Bj["wrist"]), Vector(pbn))
        # IK at rest and FK at rest
        def_a = ["DEF-upper_arm" + s, "DEF-forearm" + s, "DEF-hand" + s]
        def_b = [nm["DEF-upper.L"], nm["DEF-fore.L"], nm["DEF-hand.L"], nm["DEF-fore_twist.L"]]
        for rg in (rig_a, rig_b):
            bpy.context.view_layer.objects.active = rg
        rest_a = dict(ik_mm=round(at_rest_jump(rig_a, def_a, 1), 4), fk_mm=round(at_rest_jump(rig_a, def_a, 0), 4))
        rest_b = dict(ik_mm=round(at_rest_jump(rig_b, def_b[:3], 1), 4), fk_mm=round(at_rest_jump(rig_b, def_b[:3], 0), 4))
        # snaps
        sn_a = snap_run(rig_a, def_a)
        sn_b = snap_run(rig_b, def_b[:3])
        per[sd] = dict(recipe=dict(joint_error_mm=je_a, pole_plane_mm=ps_a[0], pole_side_ok=ps_a[1], rest=rest_a, snaps=sn_a),
                       refit=dict(joint_error_mm=je_b, pole_plane_mm=ps_b[0], pole_side_ok=ps_b[1], rest=rest_b, snaps=sn_b, pole_fit=rep_b["fits"], ms=round(t_refit, 1),
                                  frames=rep_b["frames"], mirror=rep_b["mirror"], bones=len(rep_b["bones"])))
        print("BODY", key, sd, json.dumps(per[sd]["refit"])[:400])
    res["bodies"][key] = per
# a summary
worst = dict(joint_error_mm=0.0, pole_plane_mm=0.0, ik_rest_mm=0.0, fk_rest_mm=0.0, snap_mm=0.0, snap_deg=0.0)
worst_a = dict(worst)
for key, per in res["bodies"].items():
    for sd, d in per.items():
        for tag, w in (("refit", worst), ("recipe", worst_a)):
            x = d[tag]
            w["joint_error_mm"] = max(w["joint_error_mm"], max(x["joint_error_mm"].values()))
            w["pole_plane_mm"] = max(w["pole_plane_mm"], x["pole_plane_mm"] or 0.0)
            w["ik_rest_mm"] = max(w["ik_rest_mm"], x["rest"]["ik_mm"])
            w["fk_rest_mm"] = max(w["fk_rest_mm"], x["rest"]["fk_mm"])
            for sn in x["snaps"].values():
                w["snap_mm"] = max(w["snap_mm"], sn["residual_mm_deg"][0])
                w["snap_deg"] = max(w["snap_deg"], sn["residual_mm_deg"][1])
res["worst_refit"], res["worst_recipe"] = worst, worst_a
res["pole_side_all_ok"] = all(per[sd][t]["pole_side_ok"] for per in res["bodies"].values() for sd in per for t in ("refit", "recipe"))
write_json("t2_measure.json", res)
print("WORST refit ", json.dumps(worst))
print("WORST recipe", json.dumps(worst_a))
print("pole side ok everywhere", res["pole_side_all_ok"])
