# SPDX-License-Identifier: GPL-2.0-or-later
"""Helpers of the headless build tests (M2): weights, the description validator, the #7179 operators on a built arm, inside test.
Taken over from the round 2 review helpers (read-only sibling folder) and adapted to the round 3 package."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tcommon import *
import bfa_rigging
from bfa_rigging import drop, ops, limb, tube, placement
import headless_views as HV

ASSET = os.path.join(W, "bfa_rigging", "parts.blend")


def definition():
    return drop.read_definition_from_file(ASSET, "Part Arm")


def release_ray(o, d, defn, variant="arm", flip=False, max_radius=0.12, finder=None):
    """what a release does: make_state for the cursor ray, then build_from_state (as BFA_RIG_OT_drop_part.confirm)"""
    dg = bpy.context.evaluated_depsgraph_get()
    st = drop.make_state(dg, bpy.context.scene, defn, variant, o, d, flip=flip, max_radius=max_radius, finder=finder)
    if st["kind"] != "ok":
        return st, None
    rep = drop.build_from_state(bpy.context, st, defn)
    return st, rep


def write_result(name, data):
    return write_json(name, data)


def weights(mesh):
    names = {g.index: g.name for g in mesh.vertex_groups}
    return [{names[g.group]: g.weight for g in v.groups if g.weight > 0.0} for v in mesh.data.vertices]


def weight_diff(before, after, ignore=()):
    """per vertex: max change of any group that is not in `ignore`; and the weight sums"""
    ch = []
    for a, b in zip(before, after):
        ks = (set(a) | set(b)) - set(ignore)
        ch.append(max((abs(a.get(k, 0.0) - b.get(k, 0.0)) for k in ks), default=0.0))
    return ch


def validate(rig):
    """the description rules of anim-rig-08 (version 1) that can be checked on data: required fields, ids unique, references resolve"""
    arm = rig.data
    errs = []
    if not isinstance(arm.get("bfa_rig_version"), int):
        errs.append("armature: bfa_rig_version missing or not int")
    for k in ("bfa_rig_prov", "bfa_rig_body"):
        if k not in arm:
            errs.append("armature: %s missing (required in the note)" % k)
    ids = {}
    for b in arm.bones:
        if "bfa_rig_id" in b:
            ids.setdefault(int(b["bfa_rig_id"]), []).append("bone:" + b.name)
            if b.get("bfa_rig_id_name") != b.name:
                errs.append("bone %s: bfa_rig_id_name %r differs from the name" % (b.name, b.get("bfa_rig_id_name")))
    parts = {}
    for c in arm.collections_all:
        if "bfa_rig_kind" in c:
            if "bfa_rig_id" not in c:
                errs.append("part %s: no id" % c.name)
                continue
            ids.setdefault(int(c["bfa_rig_id"]), []).append("part:" + c.name)
            parts[int(c["bfa_rig_id"])] = c
            for k in ("bfa_rig_id_name", "bfa_rig_kind", "bfa_rig_prov"):
                if k not in c:
                    errs.append("part %s: %s missing" % (c.name, k))
            if c.get("bfa_rig_id_name") != c.name:
                errs.append("part %s: bfa_rig_id_name %r differs from the name" % (c.name, c.get("bfa_rig_id_name")))
            if "bfa_rig_switch_bone" in c and not all(k in c for k in ("bfa_rig_switch_path", "bfa_rig_switch_fk")):
                errs.append("part %s: switch without path/fk" % c.name)
    dup = {i: v for i, v in ids.items() if len(v) > 1}
    if dup:
        errs.append("duplicate ids: %s" % dup)
    bone_ids = {int(b["bfa_rig_id"]) for b in arm.bones if "bfa_rig_id" in b}

    def ref(owner, field, val, pool):
        if int(val) not in pool:
            errs.append("%s: %s = %s does not resolve" % (owner, field, val))
    for c in parts.values():
        for f in ("bfa_rig_pin", "bfa_rig_switch_bone"):
            if f in c:
                ref("part " + c.name, f, c[f], bone_ids)
    n_ctl = 0
    for b in arm.bones:
        if "bfa_rig_part" in b:
            n_ctl += 1
            ref("bone " + b.name, "bfa_rig_part", b["bfa_rig_part"], parts)
            for f in ("bfa_rig_id", "bfa_rig_joint", "bfa_rig_deform", "bfa_rig_index", "bfa_rig_takes", "bfa_rig_prov"):
                if f not in b:
                    errs.append("control %s: %s missing" % (b.name, f))
            for f in ("bfa_rig_deform", "bfa_rig_follow_bone", "bfa_rig_ik_target"):
                if f in b:
                    ref("bone " + b.name, f, b[f], bone_ids)
            if "bfa_rig_switch_bone" in (parts.get(int(b["bfa_rig_part"])) or {}):
                pass
    if "bfa_rig_body" in arm:
        ref("armature", "bfa_rig_body", arm["bfa_rig_body"], bone_ids)
    # switch path resolves
    for c in parts.values():
        if "bfa_rig_switch_bone" in c:
            nm = [b.name for b in arm.bones if "bfa_rig_id" in b and int(b["bfa_rig_id"]) == int(c["bfa_rig_switch_bone"])]
            if nm:
                try:
                    rig.pose.bones[nm[0]].path_resolve(c["bfa_rig_switch_path"].lstrip("."))
                except Exception as ex:
                    errs.append("part %s: switch path does not resolve (%s)" % (c.name, ex))
    socks = {b.name: (b["bfa_rig_socket"], list(b.get("bfa_rig_socket_offset", []))) for b in arm.bones if "bfa_rig_socket" in b}
    return dict(errors=errs, parts=sorted(c.name for c in parts.values()), controls=n_ctl, ids=len(ids), sockets=socks)


def pose_def(rig, names):
    rig.update_tag(); bpy.context.view_layer.update()
    M = rig.matrix_world
    out = {}
    for n in names:
        p = rig.pose.bones[n]
        mw = M @ p.matrix
        out[n] = (Vector(mw.translation), Vector(mw.col[1][:3]).normalized(), Vector(mw.col[0][:3]).normalized(), M @ p.tail)
    return out


def residual(a, b):
    mm = deg = 0.0
    for n in a:
        h1, y1, x1, t1 = a[n]
        h2, y2, x2, t2 = b[n]
        mm = max(mm, (h1 - h2).length * 1000, (t1 - t2).length * 1000)
        for u, v in ((y1, y2), (x1, x2)):
            c = max(-1.0, min(1.0, sum(float(p) * float(q) for p, q in zip(u, v))))
            deg = max(deg, math.degrees(math.acos(c)))
    return round(mm, 4), round(deg, 4)


def run_7179(rig, suf):
    """the #7179 operators on the built arm, with the review's own poses. Residual = deform bones before the operator against after,
    with the switch moved to the mode the operator prepared (as the operators' own D10 rule)."""
    pass          # registered by the caller
    pb = rig.pose.bones
    bpy.context.view_layer.objects.active = rig
    if rig.mode != 'POSE':
        bpy.ops.object.mode_set(mode='POSE')
    DEFN = [b.name for b in rig.data.bones if b.use_deform and b.name.endswith(suf) and b.name.startswith("DEF-")]
    rig.data.bones.active = rig.data.bones["ik_hand" + suf]
    IKH = pb["ik_hand" + suf]

    def run(op, **kw):
        with bpy.context.temp_override(object=rig, active_object=rig, active_pose_bone=IKH):
            r = getattr(bpy.ops.bfa_rig, op)(**kw)
        return r, dict(ops.LAST)
    out = {}
    M0 = IKH.matrix.copy()
    IKH.matrix = Matrix.Translation(Vector((0.06, -0.12, -0.18))) @ M0 @ Matrix.Rotation(math.radians(25), 4, 'X')
    A = pose_def(rig, DEFN)
    r, last = run("snap_fk_to_ik")
    IKH["ik"] = 0.0
    B = pose_def(rig, DEFN)
    out["snap_fk_to_ik"] = dict(result=list(r), deform_residual_mm_deg=residual(A, B), operator=[last.get("residual_mm"), last.get("residual_deg")])
    for n_, e in (("fk_upper_arm" + suf, (0.3, -0.4, 0.2)), ("fk_forearm" + suf, (0.9, 0.0, 0.15)), ("fk_hand" + suf, (-0.4, 0.3, 0.0))):
        pb[n_].rotation_euler = e
    A = pose_def(rig, DEFN)
    r, last = run("snap_ik_to_fk")
    IKH["ik"] = 1.0
    B = pose_def(rig, DEFN)
    out["snap_ik_to_fk"] = dict(result=list(r), deform_residual_mm_deg=residual(A, B), operator=[last.get("residual_mm"), last.get("residual_deg")])
    A = pose_def(rig, DEFN)
    r1, l1 = run("switch_ikfk", mode='FK')
    B = pose_def(rig, DEFN)
    r2, l2 = run("switch_ikfk", mode='IK')
    C = pose_def(rig, DEFN)
    out["switch_to_fk"] = dict(result=list(r1), deform_residual_mm_deg=residual(A, B))
    out["switch_to_ik"] = dict(result=list(r2), deform_residual_mm_deg=residual(B, C))
    for p in pb:
        p.location = (0, 0, 0); p.rotation_euler = (0, 0, 0); p.rotation_quaternion = (1, 0, 0, 0)
    IKH["ik"] = 1.0
    bpy.ops.object.mode_set(mode='OBJECT')
    return out


def ik_bend(rig, suf, frac=0.35):
    """move the IK hand toward the shoulder by frac of the shoulder-wrist distance: which way does the elbow go (rig-local unit vector)"""
    pb = rig.pose.bones
    sh, wr = rig.data.bones["DEF-upper_arm" + suf].head_local, rig.data.bones["DEF-hand" + suf].head_local
    el0 = rig.data.bones["DEF-forearm" + suf].head_local.copy()
    IKH = pb["ik_hand" + suf]
    if "ik" in IKH:
        IKH["ik"] = 1.0
    M0 = IKH.matrix.copy()
    IKH.matrix = Matrix.Translation((sh - wr) * frac) @ M0
    rig.update_tag(); bpy.context.view_layer.update()
    el1 = pb["DEF-forearm" + suf].head.copy()
    IKH.matrix = M0
    rig.update_tag(); bpy.context.view_layer.update()
    v = el1 - el0
    return [round(x, 3) for x in v.normalized()], round(v.length * 1000, 1)


def far_motion(mesh, rig, bones, move=Vector((0, 0, 0.2)), far=0.30):
    """move the part's IK hand (or rotate its first bone) and measure how far vertices more than `far` m from the part's deform bones move"""
    dg = bpy.context.evaluated_depsgraph_get()
    def coords():
        dg2 = bpy.context.evaluated_depsgraph_get()
        ev = mesh.evaluated_get(dg2)
        me = ev.to_mesh()
        c = [mesh.matrix_world @ v.co for v in me.vertices]
        ev.to_mesh_clear()
        return c
    c0 = coords()
    Mi = rig.matrix_world
    segs = [(Mi @ rig.data.bones[n].head_local, Mi @ rig.data.bones[n].tail_local) for n in bones]
    farv = [i for i, p in enumerate(c0) if min(seg_dist(p, a, b) for a, b in segs) > far]
    pb = rig.pose.bones
    ik = [p for p in pb if p.name.startswith("ik_hand") and p.name in [b for b in pb.keys()]]
    first = pb[bones[0]]
    # rotate the first control of the chain (FK) or move the IK hand
    suf = bones[0][len("DEF-upper_arm"):]            # the part's own suffix (.R, .R.001): never the stand's other arm
    tgt = [p for p in pb if p.name == "ik_hand" + suf]
    if tgt:
        tgt[-1].location = Vector(tgt[-1].location) + (tgt[-1].matrix.to_3x3().inverted() @ move)
    else:
        ctl = [p for p in pb if p.name.startswith("seg1")]
        ctl[-1].rotation_euler = (0.0, 0.0, 0.8)
    rig.update_tag(); bpy.context.view_layer.update()
    c1 = coords()
    d = [(c1[i] - c0[i]).length * 1000 for i in farv]
    for p in pb:
        p.location = (0, 0, 0); p.rotation_euler = (0, 0, 0)
    rig.update_tag(); bpy.context.view_layer.update()
    return dict(far_vertices=len(farv), moved_over_1mm=sum(1 for x in d if x > 1.0), max_mm=round(max(d), 1) if d else 0.0)


def seg_dist(p, a, b):
    ab = b - a
    t = max(0.0, min(1.0, (p - a).dot(ab) / max(ab.length_squared, 1e-12)))
    return (p - (a + ab * t)).length


def inside(dg, obj, p):
    """ray parity in +X and -X against obj only (Scene.ray_cast, other objects passed through)"""
    sc = dg.scene
    for sg in (1, -1):
        d = Vector((sg, 0, 0))
        o, n = Vector(p), 0
        for _ in range(64):
            hit, loc, nor, _f, ob, _m = sc.ray_cast(dg, o, d, distance=50.0)
            if not hit:
                break
            if ob == obj:
                n += 1
            o = loc + d * 1e-4
        if n % 2 == 0:
            return False
    return True



def inside_union(dg, obj, p, need=5):
    """a point is inside the mesh (or inside the union of its shells, for a mesh made of intersecting shells) when the first hit of a ray from it is an EXIT
    (the surface normal faces along the ray) in at least `need` of the six axis directions. The parity test of `inside` counts the overlap of two shells
    as outside; this does not."""
    sc = dg.scene
    n = 0
    for d in (Vector((1, 0, 0)), Vector((-1, 0, 0)), Vector((0, 1, 0)), Vector((0, -1, 0)), Vector((0, 0, 1)), Vector((0, 0, -1))):
        o = Vector(p)
        for _ in range(8):
            hit, loc, nor, _f, ob, _m = sc.ray_cast(dg, o, d, distance=50.0)
            if not hit:
                break
            if ob == obj:
                if nor.dot(d) > 0.0:
                    n += 1
                break
            o = loc + d * 1e-4
    return n >= need
