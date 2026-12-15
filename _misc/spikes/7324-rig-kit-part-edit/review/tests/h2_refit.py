# SPDX-License-Identifier: GPL-2.0-or-later
"""Review H2: the refit (builder (a)) measured on the reviewer's parts (rv_parts.blend: finger, wing, hind leg, neck) and the builder's hand arm, in seven placements:
identity, one segment stretched 2x, the bend increased by 90 degrees, mirrored to the right side, into a target rig object that is non-uniformly scaled and rotated, exactly
straight at rest and at the placement (straight variants made here; also straight on the right side), and a second build into a rig that already has the part's names.
Per build: joint error (a tautology: joint bone ends are segment origins), where off-chain bones land relative to the segment they hang off ("carried" deviation: the
distance from where the nearest segment's frame would carry them, mm, and the turn of their direction in that frame, deg), the pole (distance from the bend plane, side,
distance from the bend joint over the limb length), the roll of the chain bones against the segment-carried roll, the rest stability (every bone posed at rest against its rest
bone: mm, deg), world/pose-space constraints whose rest relation changed, custom shape scale, Stretch To / Limit Distance against the rest distance, the finger's bone-length
driver. Headless. Writes results/h2_refit.json."""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rc import *
import math, copy, re
from mathutils import Quaternion
from bfa_rigging import contract as C, refit

PARTS = os.path.join(R, "blend", "rv_parts.blend")


def load(path, name):
    with bpy.data.libraries.load(path, link=False) as (src, dst):
        dst.objects = [name]
    o = dst.objects[0]
    if os.environ.get("LINKSRC"):
        bpy.context.scene.collection.objects.link(o)
    return o


def contract_for(rig, kind, joints, plug_accepts, mode="LR", name=None):
    c = C.guess_from_armature(rig, name or rig.name)
    c["kind"] = kind
    v = c["variants"][0]
    v["joints"] = [dict(id=i, label=C.label_from_id(i), bone=b, end=e) for i, b, e in joints]
    v["finder"] = dict(C.FINDER_DEFAULTS["chain"])
    c["plug"] = dict(joint=joints[0][0], accepts=plug_accepts)
    c["sides"]["mode"] = mode
    c["builder"]["payload"] = dict(description=refit.describe_source(rig))
    return c


def straighten(rig, chain, axis=Vector((1, 0, 0))):
    """moves the chain's bones (and every bone whose head sits in a chain segment, keeping its offset from the segment start) onto a straight line: a straight variant"""
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode='EDIT')
    eb = rig.data.edit_bones
    start = eb[chain[0]].head.copy()
    p = start.copy()
    new_heads = {}
    for n in chain:
        L = eb[n].length
        new_heads[n] = (p.copy(), p + axis * L)
        p = p + axis * L
    for n, (h, t) in new_heads.items():
        e = eb[n]
        z = e.z_axis.copy()
        e.head, e.tail = h, t
        e.align_roll(z)
    bpy.ops.object.mode_set(mode='OBJECT')


def straight_arm(rig):
    """the hand arm made exactly straight along +X (all FK, IK, DEF bones on the line; the pole and controls keep their offset from the elbow / wrist)"""
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode='EDIT')
    eb = rig.data.edit_bones
    S = eb["DEF-upper.L"].head.copy()
    E0, W0, T0 = eb["DEF-fore.L"].head.copy(), eb["DEF-hand.L"].head.copy(), eb["DEF-hand.L"].tail.copy()
    Lu, Lf, Lh = (E0 - S).length, (W0 - E0).length, (T0 - W0).length
    E, Wr, T = S + Vector((Lu, 0, 0)), S + Vector((Lu + Lf, 0, 0)), S + Vector((Lu + Lf + Lh, 0, 0))
    mv = {"S": (S, S), "E": (E0, E), "W": (W0, Wr), "T": (T0, T)}

    def nearest(p):
        k = min(mv, key=lambda k: (mv[k][0] - p).length)
        return mv[k][1] + (p - mv[k][0])
    for e in eb:
        z = e.z_axis.copy()
        e.head, e.tail = nearest(e.head), nearest(e.tail)
        if abs(z.dot((e.tail - e.head).normalized())) < 0.99:
            e.align_roll(z)
    bpy.ops.object.mode_set(mode='OBJECT')
    rig.data.bones["stretch.L"]  # noqa
    for pb in rig.pose.bones:
        for con in pb.constraints:
            if con.type == 'STRETCH_TO':
                con.rest_length = 0.0
    bpy.context.view_layer.update()


def bend_more(P, k, deg, hint_n=None):
    """the joints after joint k turned about joint k in the chain's bend plane by deg more (the bend grows)"""
    a, b = P[k] - P[k - 1], P[k + 1] - P[k]
    n = a.cross(b)
    if n.length < 1e-9:
        n = hint_n
    q = Quaternion(n.normalized(), math.radians(deg))
    return P[:k + 1] + [P[k] + q @ (p - P[k]) for p in P[k + 1:]]


def stretch_seg(P, k, f):
    d = (P[k + 1] - P[k]) * (f - 1.0)
    return P[:k + 1] + [p + d for p in P[k + 1:]]


def angle(u, v):
    if u.length < 1e-12 or v.length < 1e-12:
        return 0.0
    return math.degrees(u.angle(v, 0.0))


def frame_coords(F, s, p, mirror=False):
    o, X, Y, Z, L = F[s]
    q = p - o
    return Vector(((-1 if mirror else 1) * q.dot(X) / L, q.dot(Y) / L, q.dot(Z) / L))


def frame_dir(F, s, d, mirror=False):
    o, X, Y, Z, L = F[s]
    return Vector(((-1 if mirror else 1) * d.dot(X), d.dot(Y), d.dot(Z)))


def rest_stability(rig, names):
    rig.update_tag(); bpy.context.view_layer.update()
    worst = (0.0, 0.0, "", "")
    out = {}
    for n in names:
        pb, b = rig.pose.bones[n], rig.data.bones[n]
        mm = max((pb.head - b.head_local).length, (pb.tail - b.tail_local).length) * 1000
        q = pb.matrix.to_quaternion().rotation_difference(b.matrix_local.to_quaternion())
        dg = math.degrees(q.angle); dg = min(dg, 360 - dg)
        out[n] = (round(mm, 3), round(dg, 3))
    return out


def relation(arm_bones, owner, con, sub):
    if sub not in arm_bones or owner not in arm_bones:
        return None
    o, t = arm_bones[owner], arm_bones[sub]
    ht = getattr(con, "head_tail", 0.0)
    tp = Vector(t.head_local).lerp(Vector(t.tail_local), ht)
    rot = math.degrees(o.matrix_local.to_quaternion().rotation_difference(t.matrix_local.to_quaternion()).angle)
    aimv = tp - Vector(o.head_local)
    return dict(rot=min(rot, 360 - rot), dist=(tp - Vector(o.head_local)).length, aim=angle(Vector(o.matrix_local.col[1][:3]), aimv))


def measure(case, src, c, side, lm_world, built, rep, mirror_expected=False, rig_obj=None, extra=None):
    v = c["variants"][0]
    ids = [j["id"] for j in v["joints"]]
    rig = built
    nm = rep["name_map"]
    M = rig.matrix_world
    W2L = M.inverted()
    rest_j = refit.joint_rest_positions(src, v)
    rest = [rest_j[i] for i in ids]
    placed = [W2L @ Vector(lm_world[i]) for i in ids]
    hint = refit.rest_hint(src, v, rest_j)
    Fr, Fp = refit.placed_frames(rest, hint, placed)
    mirror = rep["mirror"]
    out = dict(case=case, side=side, mirror=mirror, suffix=rep["suffix"], frames=rep["frames"], ms=round(rep["ms"], 1), pole_fits=rep["fits"])
    # joint error (world): tautology check
    je = 0.0
    for j in v["joints"]:
        b = rig.data.bones[nm[j["bone"]]]
        p = M @ Vector(b.head_local if j["end"] == "head" else b.tail_local)
        je = max(je, (p - Vector(lm_world[j["id"]])).length)
    out["joint_error_mm"] = round(je * 1000, 5)
    chain_len_p = sum((b - a).length for a, b in zip(placed, placed[1:]))
    # off-chain bones: carried deviation in the nearest segment's frame
    joint_bones = {j["bone"] for j in v["joints"]}
    carried = {}
    rolls = {}
    for b in src.data.bones:
        n2 = nm.get(b.name)
        if n2 is None or n2 not in rig.data.bones:
            continue
        bb = rig.data.bones[n2]
        h0, t0 = Vector(b.head_local), Vector(b.tail_local)
        s = min(range(len(rest) - 1), key=lambda i: refit._seg_dist((h0 + t0) / 2, rest[i], rest[i + 1]))
        qh_r, qt_r = frame_coords(Fr, s, h0), frame_coords(Fr, s, t0)
        qh_b, qt_b = frame_coords(Fp, s, Vector(bb.head_local), mirror), frame_coords(Fp, s, Vector(bb.tail_local), mirror)
        Lp = Fp[s][4]
        dev = max((qh_b - qh_r).length, (qt_b - qt_r).length) * Lp * 1000
        dturn = angle(qt_r - qh_r, qt_b - qh_b)
        z_r = frame_dir(Fr, s, Vector(b.matrix_local.col[2][:3]))
        z_b = frame_dir(Fp, s, Vector(bb.matrix_local.col[2][:3]), mirror)
        # roll error: the angle between the two Z axes after removing the bone's own direction change (project both onto the plane square to the built direction)
        y_b = (qt_b - qh_b).normalized() if (qt_b - qh_b).length > 1e-12 else Vector((0, 1, 0))
        zr_p = z_r - y_b * z_r.dot(y_b)
        zb_p = z_b - y_b * z_b.dot(y_b)
        rolls[n2] = round(angle(zr_p, zb_p), 3)
        carried[n2] = dict(seg=s, carried_dev_mm=round(dev, 3), carried_dev_rel=round(dev / 1000 / max(chain_len_p, 1e-9), 5), turn_deg=round(dturn, 3), roll_deg=rolls[n2],
                           len_ratio=round(bb.length / max(b.length, 1e-9), 4), on_chain=b.name in joint_bones)
    out["bones"] = carried
    offc = {k: d for k, d in carried.items() if not d["on_chain"]}
    out["worst_offchain_carried"] = max(offc.items(), key=lambda kv: kv[1]["carried_dev_mm"]) if offc else None
    out["worst_offchain_turn"] = max(offc.items(), key=lambda kv: kv[1]["turn_deg"]) if offc else None
    chainb = {k: d for k, d in carried.items() if d["on_chain"]}
    out["worst_chain_roll_deg"] = max((d["roll_deg"] for d in chainb.values()), default=0.0)
    # pole
    for con in src.pose.bones[next(iter(src.pose.bones)).name].constraints:
        pass
    poles = [(pb.name, con.pole_subtarget) for pb in src.pose.bones for con in pb.constraints if con.type == 'IK' and con.pole_subtarget]
    if poles:
        owner, pole = poles[0]
        P = [M @ Vector(lm_world_i) for lm_world_i in []]
        Pw = [Vector(lm_world[i]) for i in ids]
        k = 1
        n = (Pw[k] - Pw[k - 1]).cross(Pw[k + 1] - Pw[k])
        pw = M @ Vector(rig.data.bones[nm[pole]].head_local)
        bend = (Pw[k] - Pw[k - 1]) - (Pw[k + 1] - Pw[k - 1]) * ((Pw[k] - Pw[k - 1]).dot(Pw[k + 1] - Pw[k - 1]) / max((Pw[k + 1] - Pw[k - 1]).length_squared, 1e-12))
        Lw = sum((b - a).length for a, b in zip(Pw, Pw[1:]))
        pr = Vector(src.data.bones[pole].head_local)
        Lr = sum((b - a).length for a, b in zip(rest, rest[1:]))
        out["pole"] = dict(plane_mm=round(abs((pw - Pw[0]).dot(n.normalized())) * 1000, 3) if n.length > 1e-12 else None,
                           bend_side=bool((pw - Pw[k]).dot(bend) > 0) if bend.length > 1e-9 else None,
                           front_side_vs_rest_dir=None,
                           dist_rel_built=round((pw - Pw[k]).length / Lw, 4), dist_rel_rest=round((pr - rest[k]).length / Lr, 4))
    # rest stability of every bone and the deform bones
    st = rest_stability(rig, [nm[b.name] for b in src.data.bones if nm.get(b.name) in rig.data.bones])
    out["rest_worst"] = max(st.items(), key=lambda kv: kv[1][0] + kv[1][1] * 0.0) if st else None
    out["rest_worst_deg"] = max(st.items(), key=lambda kv: kv[1][1]) if st else None
    defs = [k for k in st if rig.data.bones[k].use_deform]
    out["rest_deform_worst_mm"] = max((st[k][0] for k in defs), default=0.0)
    out["rest_deform_worst_deg"] = max((st[k][1] for k in defs), default=0.0)
    # world/pose-space constraints whose rest relation changed
    changed = []
    for b in src.data.bones:
        sp = src.pose.bones[b.name]
        n2 = nm.get(b.name)
        if n2 not in rig.pose.bones:
            continue
        for sc, bc in zip(sp.constraints, rig.pose.bones[n2].constraints):
            sub = getattr(sc, "subtarget", "")
            if not sub or getattr(sc, "target_space", 'WORLD') not in ('WORLD', 'POSE'):
                continue
            a = relation(src.data.bones, b.name, sc, sub)
            bb = relation(rig.data.bones, n2, bc, getattr(bc, "subtarget", ""))
            if a and bb:
                sc_ = bb["dist"] / max(a["dist"], 1e-9) if a["dist"] > 1e-6 else None
                d = dict(owner=n2, type=sc.type, target=bc.subtarget, rot_rest=round(a["rot"], 3), rot_built=round(bb["rot"], 3), aim_rest=round(a["aim"], 3), aim_built=round(bb["aim"], 3),
                         dist_rest_mm=round(a["dist"] * 1000, 2), dist_built_mm=round(bb["dist"] * 1000, 2))
                if abs(a["rot"] - bb["rot"]) > 0.5 or (a["aim"] < 0.5 and bb["aim"] > 0.5):
                    changed.append(d)
    out["relations_changed"] = changed
    # distances
    dist = []
    for pb in rig.pose.bones:
        for con in pb.constraints:
            if con.type in ('STRETCH_TO', 'LIMIT_DISTANCE') and con.subtarget in rig.data.bones:
                val = con.rest_length if con.type == 'STRETCH_TO' else con.distance
                if con.type == 'STRETCH_TO':
                    rd = refit.con_distance(rig.data.bones, pb.name, con) if False else (Vector(rig.data.bones[con.subtarget].head_local).lerp(Vector(rig.data.bones[con.subtarget].tail_local), con.head_tail) - Vector(rig.data.bones[pb.name].head_local)).length
                else:
                    rd = refit.con_distance(rig.data.bones, pb.name, con)
                dist.append(dict(owner=pb.name, type=con.type, value=round(val, 5), rest_distance=round(rd, 5), bone_len=round(rig.data.bones[pb.name].length, 5)))
    out["distance_constraints"] = dist
    shapes = []
    for b in src.pose.bones:
        n2 = nm.get(b.name)
        if b.custom_shape is not None and n2 in rig.pose.bones:
            shapes.append(dict(bone=n2, src_scale=[round(x, 4) for x in b.custom_shape_scale_xyz], built_scale=[round(x, 4) for x in rig.pose.bones[n2].custom_shape_scale_xyz],
                               bone_size=b.use_custom_shape_bone_size, len_ratio=carried.get(n2, {}).get("len_ratio")))
    out["shapes"] = shapes
    # drivers: valid, and the finger's bone-length driver value
    drv = []
    if rig.animation_data:
        for fc in rig.animation_data.drivers:
            ok = fc.driver.is_valid
            tg = [(t.bone_target, t.data_path) for var in fc.driver.variables for t in var.targets]
            drv.append(dict(path=fc.data_path, valid=ok, targets=tg))
    out["drivers"] = drv
    if extra:
        out.update(extra(rig, nm))
    return out


def finger_extra(rig, nm):
    rig.update_tag(); bpy.context.view_layer.update()
    n = nm["finger_curl.L"]
    return dict(reach_driver_value=round(rig.pose.bones[n].get("reach", -1.0), 4))


# ------------------------------------------------------------------ parts
bpy.ops.wm.read_factory_settings(use_empty=True)
res = dict(program=bpy.app.version_string, cases={})

SPECS = {
    "finger": dict(file=PARTS, obj="rv_finger", kind="chain", accepts=["digit_root"], mode="LR", bend_k=1,
                   joints=[("root", "DEF-finger_01.L", "head"), ("k1", "DEF-finger_01.L", "tail"), ("k2", "DEF-finger_02.L", "tail"), ("tip", "DEF-finger_03.L", "tail")], extra=finger_extra),
    "wing": dict(file=PARTS, obj="rv_wing", kind="chain", accepts=["limb_root"], mode="LR", bend_k=1,
                 joints=[("shoulder", "DEF-wing_inner.L", "head"), ("wrist", "DEF-wing_inner.L", "tail"), ("tip", "DEF-wing_outer.L", "tail")]),
    "hindleg": dict(file=PARTS, obj="rv_hindleg", kind="leg", accepts=["leg_root"], mode="LR", bend_k=1,
                    joints=[("hip", "DEF-thigh.L", "head"), ("stifle", "DEF-thigh.L", "tail"), ("hock", "DEF-shin.L", "tail"), ("fetlock", "DEF-meta.L", "tail"), ("toe_tip", "DEF-toe.L", "tail")]),
    "neck": dict(file=PARTS, obj="rv_neck", kind="other", accepts=["head_root"], mode="C", bend_k=1,
                 joints=[("base", "DEF-neck_01", "head"), ("mid", "DEF-neck_01", "tail"), ("top", "DEF-neck_02", "tail"), ("head_tip", "DEF-head", "tail")]),
    "arm": dict(file=wblend("test_part_arm.blend"), obj="Arm FKIK", kind="arm", accepts=["limb_root"], mode="LR", bend_k=1, joints=None),
}


def get_part(key, straight=False):
    sp = SPECS[key]
    src = load(sp["file"], sp["obj"])
    if straight:
        bpy.context.scene.collection.objects.link(src)
        if key == "arm":
            straight_arm(src)
        else:
            straighten(src, [j[1] for j in sp["joints"][1:]] if False else list(dict.fromkeys(j[1] for j in sp["joints"])))
        bpy.context.scene.collection.objects.unlink(src)
    if sp["joints"] is None:
        c = C.read(src)
        c = copy.deepcopy(c)
        c["builder"]["payload"] = dict(description=refit.describe_source(src))
    else:
        c = contract_for(src, sp["kind"], sp["joints"], sp["accepts"], sp["mode"])
    return src, c


def world_rest(src, c):
    v = c["variants"][0]
    rj = refit.joint_rest_positions(src, v)
    return [src.matrix_world @ rj[j["id"]] for j in v["joints"]], [j["id"] for j in v["joints"]]


def run_case(key, case, side="L", transform=None, straight=False, into=None, twice=False):
    src, c = get_part(key, straight)
    P, ids = world_rest(src, c)
    if transform:
        P = transform(P, src, c)
    lm = dict(zip(ids, P))
    v = c["variants"][0]
    name = "B_%s_%s" % (key, case)
    rep = refit.build_armature_part(c, v["id"], src, lm, side=side, name=name, frame=Matrix.Identity(4), armature=into)
    rig = bpy.data.objects[rep["armature"]]
    extra = SPECS[key].get("extra")
    if twice:
        rep2 = refit.build_armature_part(c, v["id"], src, lm, side=side, name=name, armature=rig)
        nm2 = rep2["name_map"]
        bad_c, bad_d = [], []
        new = set(nm2.values())
        for n in new:
            for con in rig.pose.bones[n].constraints:
                for k in ("subtarget", "pole_subtarget"):
                    st = getattr(con, k, "")
                    if st and st not in new:
                        bad_c.append("%s.%s -> %s" % (n, con.name, st))
        for fc in (rig.animation_data.drivers if rig.animation_data else []):
            m = re.match(r'pose\.bones\["([^"]+)"\]', fc.data_path)
            if m and m.group(1) in new:
                for var in fc.driver.variables:
                    for t in var.targets:
                        mm = re.search(r'pose\.bones\["([^"]+)"\]', t.data_path or "")
                        bn = (mm.group(1) if mm else "") or t.bone_target
                        if bn and bn not in new:
                            bad_d.append("%s <- %s" % (fc.data_path, bn))
        out = dict(case=case, suffix_first=rep["suffix"], suffix_second=rep2["suffix"], bones_second=len(rep2["bones"]), constraints_pointing_at_first_copy=bad_c,
                   drivers_reading_first_copy=bad_d, part_collections=[cc.name for cc in rig.data.collections_all if "bfa_rigging_bones" in cc])
    else:
        out = measure(case, src, c, side, lm, rig, rep, extra=extra)
    res["cases"]["%s/%s" % (key, case)] = out
    s = out.get("worst_offchain_carried")
    print("CASE", key, case, "je", out.get("joint_error_mm"), "offchain", s[0] if s else None, s[1]["carried_dev_mm"] if s else None, s[1]["turn_deg"] if s else None,
          "roll", out.get("worst_chain_roll_deg"), "rest_def", out.get("rest_deform_worst_mm"), out.get("rest_deform_worst_deg"), "pole", out.get("pole"),
          "relchg", len(out.get("relations_changed", [])), "reach", out.get("reach_driver_value"), out if twice else "")
    return out


def T_stretch(k):
    return lambda P, src, c: stretch_seg(P, k, 2.0)


def T_bend(k, deg=90):
    def f(P, src, c):
        v = c["variants"][0]
        hint = refit.rest_hint(src, v, refit.joint_rest_positions(src, v))
        n = (P[-1] - P[0]).cross(hint)
        return bend_more(P, k, deg, n)
    return f


def T_mirror(P, src, c):
    return [Vector((-p.x, p.y, p.z)) for p in P]


def T_shift(P, src, c):
    return [p + Vector((0.3, -0.2, 0.1)) for p in P]


def T_down(P, src, c):
    """a straight chain placed straight, pointing down and a little forward (A pose)"""
    L = [(b - a).length for a, b in zip(P, P[1:])]
    d = Vector((0.5, -0.2, -0.85)).normalized()
    out = [P[0].copy()]
    for l in L:
        out.append(out[-1] + d * l)
    return out


def T_down_R(P, src, c):
    return T_mirror(T_down(P, src, c), src, c)


def T_straight_R(P, src, c):
    return T_mirror(P, src, c)


def target_rig():
    arm = bpy.data.armatures.new("Target")
    t = bpy.data.objects.new("Target", arm)
    bpy.context.scene.collection.objects.link(t)
    t.location = (0.3, -0.2, 0.1)
    t.rotation_euler = (0.0, 0.0, math.radians(30))
    t.scale = (1.0, 2.0, 0.5)
    bpy.context.view_layer.objects.active = t
    bpy.ops.object.mode_set(mode='EDIT')
    e = arm.edit_bones.new("base")
    e.head, e.tail = (0, 0, 0), (0, 0, 0.1)
    bpy.ops.object.mode_set(mode='OBJECT')
    bpy.context.view_layer.update()
    return t


for key in ("arm", "finger", "wing", "hindleg", "neck"):
    k = SPECS[key]["bend_k"]
    run_case(key, "identity")
    run_case(key, "stretch2x_seg2", transform=T_stretch(1))
    run_case(key, "bend_plus90", transform=T_bend(k, 90))
    if SPECS[key]["mode"] != "C":
        run_case(key, "mirror_R", side="R", transform=T_mirror)
    run_case(key, "target_scaled_rotated", into=target_rig(), transform=T_shift)
    run_case(key, "name_collision", twice=True)
for key in ("arm", "finger"):
    run_case(key, "straight_identity", straight=True)
    run_case(key, "straight_placed_down", straight=True, transform=T_down)
    run_case(key, "straight_mirror_R", side="R", straight=True, transform=T_straight_R)
    run_case(key, "straight_down_R", side="R", straight=True, transform=T_down_R)
write_json(os.environ.get("H2OUT", "h2_refit.json"), res)
