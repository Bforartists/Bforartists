# SPDX-License-Identifier: GPL-2.0-or-later
"""Review H8: the cause of the refit pole's distance from the arm plane on the A-posed bodies, and of the larger IK to FK snap residual. The hand arm is built on the female
and the male body (left side) as in the builder's T2; the pole's weights per segment are read; the pole is evaluated again from the upper arm and forearm frames only; the hand
segment's angle out of the arm plane is measured; then the pole is put into the arm plane (same distance from the elbow), the pole angle fitted again, and the #7179 snaps
are run before and after. Also a trial pole fit that counts the bones' roll as well as their tails (for an exactly straight arm). Headless."""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rc import *
import math
from bfa_rigging import contract as C, refit, ops

BODIES = [("female", "mesh__body_female_stylized.blend", "ref_body_female_stylized.json", "GEO-body_female_stylized"),
          ("male", "mesh__body_male_stylized.blend", "ref_body_male_stylized.json", "GEO-body_male_stylized"),
          ("light", "mesh__biped_light.blend", "ref_light.json", "BIPED Light")]


def load_part():
    with bpy.data.libraries.load(wblend("test_part_arm.blend"), link=False) as (s, d):
        d.objects = ["Arm FKIK"]
    return d.objects[0]


def pose_def(rig, names):
    rig.update_tag(); bpy.context.view_layer.update()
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


def snaps(rig, defs):
    ik_ctl = next(b.name for b in rig.data.bones if b.get("bfa_rig_mode") == "ik" and b.get("bfa_rig_role") == "joint")
    fks = [b.name for b in sorted((b for b in rig.data.bones if b.get("bfa_rig_mode") == "fk"), key=lambda b: int(b["bfa_rig_index"]))]
    pb = rig.pose.bones
    bpy.context.view_layer.objects.active = rig
    for o in bpy.context.view_layer.objects:
        o.select_set(o == rig)
    bpy.ops.object.mode_set(mode='POSE')
    rig.data.bones.active = rig.data.bones[ik_ctl]
    IKH = pb[ik_ctl]

    def run(op):
        with bpy.context.temp_override(object=rig, active_object=rig, active_pose_bone=IKH):
            return getattr(bpy.ops.bfa_rig, op)()
    out = {}
    M0 = IKH.matrix.copy()
    IKH.matrix = Matrix.Translation(Vector((0.06, -0.12, -0.18))) @ M0 @ Matrix.Rotation(math.radians(25), 4, 'X')
    A = pose_def(rig, defs)
    run("snap_fk_to_ik")
    IKH["ik"] = 0.0
    out["fk_to_ik"] = residual(A, pose_def(rig, defs))
    for n_, e in zip(fks, ((0.3, -0.4, 0.2), (0.9, 0.0, 0.15), (-0.4, 0.3, 0.0))):
        pb[n_].rotation_mode = 'XYZ'
        pb[n_].rotation_euler = e
    A = pose_def(rig, defs)
    run("snap_ik_to_fk")
    IKH["ik"] = 1.0
    out["ik_to_fk"] = residual(A, pose_def(rig, defs))
    for p in pb:
        p.location = (0, 0, 0); p.rotation_euler = (0, 0, 0); p.rotation_quaternion = (1, 0, 0, 0)
    bpy.ops.object.mode_set(mode='OBJECT')
    return out


ops.register()
res = {}
for key, bf, rf, mname in BODIES:
    bpy.ops.wm.open_mainfile(filepath=wblend(bf))
    mesh = bpy.data.objects[mname]
    Rf = json.load(open(wblend(rf)))
    lmk = {k: mesh.matrix_world @ Vector(v) for k, v in Rf["L"].items() if v and k in ("shoulder", "elbow", "wrist", "hand_tip")}
    src = load_part()
    c = C.read(src)
    v = c["variants"][0]
    rep = refit.build_armature_part(c, v["id"], src, lmk, side="L", name="Refit %s" % key)
    rig = bpy.data.objects[rep["armature"]]
    nm = rep["name_map"]
    fit = json.loads(rig.data.collections_all[rep["part_collection"]]["bfa_rigging_fit"])
    P = [lmk[k] for k in ("shoulder", "elbow", "wrist", "hand_tip")]
    n = (P[1] - P[0]).cross(P[2] - P[0]).normalized()
    hand_out = math.degrees(math.asin(abs((P[3] - P[2]).normalized().dot(n))))
    pole = nm["pole.L"]
    pw = rig.matrix_world @ rig.data.bones[pole].head_local
    plane0 = abs((pw - P[0]).dot(n)) * 1000
    weights = [(s, round(w, 3)) for s, a, b, cc, w in fit["bones"][pole]["head"]]
    # the pole evaluated from the arm segments only (weights of segments 0 and 1 renormalised)
    rest = [Vector(p) for p in fit["rest"]]
    W2L = rig.matrix_world.inverted()
    placed = [W2L @ p for p in P]
    Fr, Fp = refit.placed_frames(rest, Vector(fit["hint"]), placed)
    h01 = [e for e in fit["bones"][pole]["head"] if e[0] in (0, 1)]
    tot = sum(e[4] for e in h01)
    h01 = [[e[0], e[1], e[2], e[3], e[4] / tot] for e in h01]
    p01 = rig.matrix_world @ refit.eval_point(Fp, h01, fit["mirror"])
    plane01 = abs((p01 - P[0]).dot(n)) * 1000
    defs = [nm["DEF-upper.L"], nm["DEF-fore.L"], nm["DEF-hand.L"]]
    before = snaps(rig, defs)
    # the pole moved into the arm plane (same distance from the elbow), pole angle fitted again
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode='EDIT')
    e = rig.data.edit_bones[pole]
    d = e.tail - e.head
    hl = W2L @ (pw - n * (pw - P[0]).dot(n))
    e.head, e.tail = hl, hl + d
    bpy.ops.object.mode_set(mode='OBJECT')
    fits = refit.fit_poles(rig, list(nm.values()))
    after = snaps(rig, defs)
    res[key] = dict(hand_segment_out_of_arm_plane_deg=round(hand_out, 2), pole_plane_mm=round(plane0, 2), pole_weights_per_segment=weights,
                    pole_plane_mm_from_arm_segments_only=round(plane01, 3), snaps_before=before, snaps_pole_in_plane=after, fits_after=fits)
    print("BODY", key, json.dumps(res[key]))

# an exactly straight arm placed straight in another direction: the pole fit by tails only, against a fit that also counts the roll of the chain bones
bpy.ops.wm.read_factory_settings(use_empty=True)
import runpy
H2 = runpy.run_path(os.path.join(HERE, "h2_refit.py"), run_name="h2lib") if False else None


def straight_part():
    src = load_part()
    bpy.context.scene.collection.objects.link(src)
    bpy.context.view_layer.objects.active = src
    bpy.ops.object.mode_set(mode='EDIT')
    eb = src.data.edit_bones
    S = eb["DEF-upper.L"].head.copy()
    E0, W0, T0 = eb["DEF-fore.L"].head.copy(), eb["DEF-hand.L"].head.copy(), eb["DEF-hand.L"].tail.copy()
    Lu, Lf, Lh = (E0 - S).length, (W0 - E0).length, (T0 - W0).length
    mv = {"S": (S, S), "E": (E0, S + Vector((Lu, 0, 0))), "W": (W0, S + Vector((Lu + Lf, 0, 0))), "T": (T0, S + Vector((Lu + Lf + Lh, 0, 0)))}

    def near(p):
        k = min(mv, key=lambda k: (mv[k][0] - p).length)
        return mv[k][1] + (p - mv[k][0])
    for e in eb:
        z = e.z_axis.copy()
        e.head, e.tail = near(e.head), near(e.tail)
        if abs(z.dot((e.tail - e.head).normalized())) < 0.99:
            e.align_roll(z)
    bpy.ops.object.mode_set(mode='OBJECT')
    for pbn in src.pose.bones:
        for con in pbn.constraints:
            if con.type == 'STRETCH_TO':
                con.rest_length = 0.0
    bpy.context.scene.collection.objects.unlink(src)
    return src


def ik_rest(rig, names):
    sw = [b for b in rig.pose.bones if "ik" in b.keys()]
    for b in sw:
        b["ik"] = 1.0
    rig.update_tag(); bpy.context.view_layer.update()
    worst = (0.0, 0.0)
    for nn in names:
        pbn, b = rig.pose.bones[nn], rig.data.bones[nn]
        q = pbn.matrix.to_quaternion().rotation_difference(b.matrix_local.to_quaternion())
        dg = math.degrees(q.angle); dg = min(dg, 360 - dg)
        worst = (max(worst[0], (pbn.tail - b.tail_local).length * 1000, (pbn.head - b.head_local).length * 1000), max(worst[1], dg))
    return round(worst[0], 3), round(worst[1], 3)


def fit_poles_roll(rig, names):
    """trial: the pole fit also counts each chain bone's X axis against its rest X axis (so a straight chain does not come out turned about itself)"""
    ctx = bpy.context
    pb = rig.pose.bones
    out = []
    for nn in names:
        if nn not in pb:
            continue
        for con in pb[nn].constraints:
            if con.type != 'IK' or con.pole_target is None or not con.pole_subtarget or con.mute:
                continue
            chain, b = [], pb[nn]
            for _ in range(con.chain_count if con.chain_count > 0 else 4):
                if b is None:
                    break
                chain.append(b)
                b = b.parent
            rest = [(p, rig.data.bones[p.name].tail_local.copy(), Vector(rig.data.bones[p.name].matrix_local.col[0][:3]), rig.data.bones[p.name].length) for p in chain]

            def err():
                ctx.view_layer.update()
                return sum((p.tail - t).length + L * (Vector(p.matrix.col[0][:3]) - x).length for p, t, x, L in rest)
            best = (1e9, 0.0)
            for deg in range(-180, 180, 4):
                con.pole_angle = math.radians(deg)
                e = err()
                if e < best[0]:
                    best = (e, deg)
            for step in (1.0, 0.2, 0.04):
                base = best[1]
                for k in range(-12, 13):
                    con.pole_angle = math.radians(base + k * step)
                    e = err()
                    if e < best[0]:
                        best = (e, base + k * step)
            con.pole_angle = math.radians(best[1])
            out.append({"bone": nn, "pole_angle_deg": round(best[1], 3)})
    return out


straight = {}
for label, d, side in (("down_L", Vector((0.5, -0.2, -0.85)), "L"), ("down_R", Vector((-0.5, -0.2, -0.85)), "R"), ("forward_L", Vector((0.3, -0.9, 0.0)), "L")):
    for mode in ("builder", "roll_fit"):
        src = straight_part()
        c = C.read(src)
        v = c["variants"][0]
        rj = refit.joint_rest_positions(src, v)
        ids = [j["id"] for j in v["joints"]]
        Ls = [(rj[b] - rj[a]).length for a, b in zip(ids, ids[1:])]
        P = [Vector((0.2 if side == "L" else -0.2, 0, 1.4))]
        for l in Ls:
            P.append(P[-1] + d.normalized() * l)
        lm = dict(zip(ids, P))
        orig = refit.fit_poles
        if mode == "roll_fit":
            refit.fit_poles = fit_poles_roll
        rep = refit.build_armature_part(c, v["id"], src, lm, side=side, name="Straight %s %s" % (label, mode), frame=Matrix.Identity(4))
        refit.fit_poles = orig
        rig = bpy.data.objects[rep["armature"]]
        nm = rep["name_map"]
        names = [nm[x] for x in ("ik_upper.L", "ik_fore.L", "DEF-upper.L", "DEF-fore.L", "DEF-hand.L", "DEF-fore_twist.L")]
        straight["%s/%s" % (label, mode)] = dict(fits=rep["fits"], ik_at_rest_mm_deg=ik_rest(rig, names))
        print("STRAIGHT", label, mode, straight["%s/%s" % (label, mode)])
res["straight"] = straight
write_json("h8_pole.json", res)
