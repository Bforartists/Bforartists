"""T2 bend: pose the tail control(s) on the plain chain's bent pose; compare the evaluated mesh's section-to-section angles.
Reports for each case: max angle between neighbouring cross-sections (plain chain vs bendy), the same at/near unit borders,
mean and max distance between the cross-section centres of the two results, and the continuity of the B-Bone curve across shared controls.
Run: run_bfa.sh - tests/t2_bend.py"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
qb = load_addon(); qb.register()
THETA = math.radians(60)
out = []


def open_fix(name):
    bpy.ops.wm.open_mainfile(filepath=os.path.join(BLEND, name + ".blend"))
    return bpy.data.objects["Rig"], bpy.data.objects["Tube"]


def run_case(fix, cfg, label):
    arm, tube = open_fix(fix)
    rings, sides = tube["rings"], tube["sides"]
    names = [b.name for b in arm.data.bones]
    n = len(names)
    pos, jrot = bend_plain(arm, names, THETA)
    Vp = eval_verts(tube)
    ap = ring_angles(Vp, rings, sides)
    reset_pose(arm)
    to_mode(arm, 'OBJECT')
    kw = dict(cfg)
    r = convert(arm, **kw)
    units = sorted([b for b in arm.data.bones if b.bbone_segments > 1], key=lambda b: b.head_local.z + 0 * b.head_local.x)
    # order units along the chain by distance from the chain root
    root = arm.data.bones[names[0]] if names[0] in arm.data.bones else None
    uns = cfg.get('units', 'ALL')
    k = {'ALL': 1, 'PER_BONE': n}.get(uns, cfg.get('unit_count', 3))
    ctrls = []
    # controls in chain order: follow the parent links from the controls' root
    cs = [b for b in arm.data.bones if not b.use_deform]
    cs_root = [b for b in cs if b.parent is None or b.parent.use_deform][0]
    chain = [cs_root]
    while True:
        nxt = [c for c in cs if c.parent == chain[-1]]
        if not nxt:
            break
        chain.append(nxt[0])
    ctrl_names = [c.name for c in chain]
    joint_idx = [j * n // k for j in range(k + 1)]
    pose_controls(arm, ctrl_names, joint_idx, pos, jrot)
    Vb = eval_verts(tube)
    ab = ring_angles(Vb, rings, sides)
    # borders: ring index at arclength j/k of the tube
    border_rings = [int(round(j * (rings - 1) / k)) for j in range(1, k)]
    near = set()
    for br in border_rings:
        for d in (-2, -1, 0, 1):
            near.add(br + d - 0)
    near = {i for i in near if 0 <= i < len(ab)}
    far = [i for i in range(len(ab)) if i not in near]
    cp = ring_centres(Vp, rings, sides); cb = ring_centres(Vb, rings, sides)
    dev = np.linalg.norm(cp - cb, axis=1)
    # continuity of the curve across shared controls, from the B-Bone joint frames
    pbs = [arm.pose.bones[b.name] for b in units] if False else None
    ubones = [b for b in chain]  # placeholder to keep names
    unit_pb = []
    cur = None
    # units in chain order: by the head control order
    for c in ctrl_names[:-1]:
        for b in arm.data.bones:
            if b.use_deform and b.bbone_segments > 1 and b.parent and b.parent.name == c:
                unit_pb.append(arm.pose.bones[b.name])
    cont = []
    for u0, u1 in zip(unit_pb[:-1], unit_pb[1:]):
        e0 = u0.matrix @ u0.bbone_segment_matrix(u0.bone.bbone_segments, rest=False)
        s1 = u1.matrix @ u1.bbone_segment_matrix(0, rest=False)
        # tangent of the last/first segment (between its two joints) for a fair comparison with the in-unit change
        a0 = u0.matrix @ u0.bbone_segment_matrix(u0.bone.bbone_segments - 1, rest=False)
        a1 = u1.matrix @ u1.bbone_segment_matrix(1, rest=False)
        d0 = (e0.translation - a0.translation).normalized()
        d1 = (a1.translation - s1.translation).normalized()
        inner = []
        for u in (u0, u1):
            m = [u.matrix @ u.bbone_segment_matrix(i, rest=False) for i in range(u.bone.bbone_segments + 1)]
            ds = [(m[i + 1].translation - m[i].translation).normalized() for i in range(len(m) - 1)]
            inner += [math.degrees(ds[i].angle(ds[i + 1])) for i in range(len(ds) - 1)]
        cont.append(dict(pos_gap_m=(e0.translation - s1.translation).length,
                         frame_y_angle_deg=math.degrees(e0.to_3x3().col[1].angle(s1.to_3x3().col[1])),
                         segment_dir_change_across_deg=math.degrees(d0.angle(d1)),
                         max_segment_dir_change_inside_deg=max(inner) if inner else 0.0))
    rest_ang = ring_angles(orig_verts(tube), rings, sides)
    # a second pose: only the LAST control is moved and turned (what an animator does first)
    reset_pose(arm)
    last = arm.pose.bones[ctrl_names[-1]]
    last.rotation_mode = 'XYZ'
    last.location = (0.25, 0.0, 0.0)
    last.rotation_euler = (0.0, math.radians(50), 0.0)
    bpy.context.view_layer.update()
    Vt = eval_verts(tube)
    at = ring_angles(Vt, rings, sides)
    tail_only = dict(max_angle_deg=float(at.max()), near_borders_deg=float(at[list(near)].max()) if near else None,
                     elsewhere_deg=float(at[far].max()) if far else None, tip_move_m=float(np.linalg.norm(Vt - orig_verts(tube), axis=1).max()))
    res = dict(fixture=fix, label=label, cfg=cfg, result=str(r), bones=len(arm.data.bones),
               plain_max_angle_deg=float(ap.max()), bendy_max_angle_deg=float(ab.max()),
               ideal_per_section_deg=math.degrees(THETA) / (rings - 1),
               bendy_max_near_borders_deg=float(ab[list(near)].max()) if near else None,
               bendy_max_elsewhere_deg=float(ab[far].max()) if far else None,
               centre_dev_mean_m=float(dev.mean()), centre_dev_max_m=float(dev.max()),
               rest_max_angle_deg=float(rest_ang.max()), tail_only_pose=tail_only, continuity=cont)
    out.append(res)
    print(label, "rest %.2f tail-only max %.2f near %s else %s |" % (rest_ang.max(), tail_only['max_angle_deg'], tail_only['near_borders_deg'], tail_only['elsewhere_deg']), "plain %.2f bendy %.2f (near %s / else %s) dev mean %.4f max %.4f" % (
        res['plain_max_angle_deg'], res['bendy_max_angle_deg'], res['bendy_max_near_borders_deg'], res['bendy_max_elsewhere_deg'],
        res['centre_dev_mean_m'], res['centre_dev_max_m']), [(round(c['pos_gap_m'], 7), round(c['segment_dir_change_across_deg'], 3), round(c['max_segment_dir_change_inside_deg'], 3)) for c in cont])


for fix in ("straight6", "s12"):
    for label, cfg in [("1 unit", dict(units='ALL')), ("3 units", dict(units='COUNT', unit_count=3)),
                       ("per bone", dict(units='PER_BONE')),
                       ("3 units seg8", dict(units='COUNT', unit_count=3, segments_mode='FIXED', segments=8)),
                       ("3 units seg4", dict(units='COUNT', unit_count=3, segments_mode='FIXED', segments=4)),
                       ("3 units seg16", dict(units='COUNT', unit_count=3, segments_mode='FIXED', segments=16)),
                       # round 2: Follow Chain Curve (the default above) against the round 1 recipe (ease 1.0 everywhere)
                       ("2 units", dict(units='COUNT', unit_count=2)),
                       ("1 unit, Follow Chain Curve off", dict(units='ALL', fit_curve=False)),
                       ("2 units, Follow Chain Curve off", dict(units='COUNT', unit_count=2, fit_curve=False)),
                       ("3 units, Follow Chain Curve off", dict(units='COUNT', unit_count=3, fit_curve=False)),
                       ("per bone, Follow Chain Curve off", dict(units='PER_BONE', fit_curve=False))]:
        run_case(fix, cfg, fix + " " + label)
save_json("t2_bend.json", out)
