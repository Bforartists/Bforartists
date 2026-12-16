"""Round 2, review defect 7: the drawn bendy bone leaves the mesh on a curved chain with few units.
Measured with and without Follow Chain Curve (the ease fit of recipe.fit_ease):
  rest curve  : distance (mm) between the bendy bones' rest curves and the old chain, two-sided (curve points to the old chain and old
                chain points to the curve), mean and max. Old chain = the old bones' polyline (every rig) and, for the tubes, the
                centre of the tube's rings (the smooth truth the old bones only approximate). Segments are fixed to 32 so the
                drawn polyline is a good picture of the true curve.
  bent pose   : the 60 degree bend of T2 / t_meshes (controls put on the plain chain's posed joints): vertex distance between
                the bent converted mesh and the same bend on the plain chain, mean and max in mm.
  tail pulled : only the last control moved and turned (what an animator does first): largest section angle (tubes only).
Run: run_bfa.sh - tests/t_follow.py     Writes results/t_follow.json"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
qb = load_addon(); qb.register()
BASE = dict(units='ALL', unit_count=3, segments_mode='FIXED', segments=32, segment_length=0.0, ease_in=1.0, ease_out=1.0, handle_type='TANGENT',
            controls=True, control_length=0.15, stretch=True, keep_volume=False, keep_weights=True, action='CONVERT', fit_curve=True)
out = []


def dist_to_polyline(P, Q):
    """distance of every point of P [n,3] to the polyline through Q [m,3] (to the lines between the points)"""
    A, B = Q[:-1], Q[1:]
    AB = B - A
    L2 = np.maximum((AB * AB).sum(1), 1e-18)
    d = P[:, None, :] - A[None]
    t = np.clip((d * AB[None]).sum(2) / L2[None], 0, 1)
    q = d - t[..., None] * AB[None]
    return np.sqrt((q * q).sum(2)).min(1)


def rest_curve(arm):
    """dense points of all bendy bones' rest curves, in chain order (armature space = world here)"""
    pts = []
    for b in sorted([b for b in arm.data.bones if b.use_deform], key=lambda b: -b.head_local.z if False else 0):
        pass
    bones = [b for b in arm.data.bones if b.use_deform and b.bbone_segments > 1]
    for b in bones:
        pb = arm.pose.bones[b.name]
        pts.append(np.array([list(arm.matrix_world @ (pb.matrix @ pb.bbone_segment_matrix(i, rest=False)).translation) for i in range(b.bbone_segments + 1)]))
    return pts


def two_sided(curves, ref):
    allc = np.concatenate(curves)
    d1 = dist_to_polyline(allc, ref)
    # reference samples to the nearest curve piece
    best = np.full(len(ref), 1e9)
    for c in curves:
        best = np.minimum(best, dist_to_polyline(ref, c))
    d2 = best
    return float(np.concatenate([d1, d2]).mean() * 1000), float(max(d1.max(), d2.max()) * 1000)


def densify(poly, per=20):
    out = []
    for a, b in zip(poly[:-1], poly[1:]):
        for k in range(per):
            out.append(a + (b - a) * k / per)
    out.append(poly[-1])
    return np.array(out)


def run(fix, mesh_name, cfgs, tube):
    for label, cfg in cfgs:
        for fit in (False, True):
            bpy.ops.wm.open_mainfile(filepath=os.path.join(BLEND, fix + ".blend"))
            arm = bpy.data.objects["Rig"]; mesh = bpy.data.objects[mesh_name]
            names = [b.name for b in arm.data.bones]
            n = len(names)
            old_poly = np.array([list(arm.data.bones[names[0]].head_local)] + [list(arm.data.bones[x].tail_local) for x in names])
            ring_ref = None
            if tube:
                ring_ref = ring_centres(orig_verts(mesh), mesh["rings"], mesh["sides"])
            length = sum(b.length for b in arm.data.bones)
            pos, jrot = bend_plain(arm, names, math.radians(60))
            Vp = eval_verts(mesh)
            reset_pose(arm)
            convert(arm, **{**BASE, **cfg, 'fit_curve': fit})
            to_mode(arm, 'POSE'); bpy.context.view_layer.update()
            curves = rest_curve(arm)
            row = dict(rig=fix, config=label, follow_chain_curve=fit, units=len(curves),
                       ease=[(round(b.bbone_easein, 2), round(b.bbone_easeout, 2)) for b in arm.data.bones if b.use_deform])
            m, x = two_sided(curves, densify(old_poly))
            row.update(rest_curve_to_old_bones_mean_mm=m, rest_curve_to_old_bones_max_mm=x)
            if ring_ref is not None:
                m, x = two_sided(curves, ring_ref)
                row.update(rest_curve_to_tube_centre_mean_mm=m, rest_curve_to_tube_centre_max_mm=x)
            # bent pose against the plain chain bent the same way
            cs = [b for b in arm.data.bones if not b.use_deform]
            root = [b for b in cs if b.parent is None or b.parent.use_deform][0]
            chain = [root]
            while True:
                nx = [c for c in cs if c.parent == chain[-1]]
                if not nx:
                    break
                chain.append(nx[0])
            k = len(chain) - 1
            reset_pose(arm)
            pose_controls(arm, [c.name for c in chain], [j * n // k for j in range(k + 1)], pos, jrot)
            Vb = eval_verts(mesh)
            d = np.linalg.norm(Vb - Vp, axis=1)
            row.update(bent_vs_plain_mean_mm=float(d.mean() * 1000), bent_vs_plain_max_mm=float(d.max() * 1000), bent_max_frac_of_length=float(d.max() / length))
            if tube:
                reset_pose(arm)
                last = arm.pose.bones[chain[-1].name]
                last.rotation_mode = 'XYZ'; last.location = (0.25, 0.0, 0.0); last.rotation_euler = (0.0, math.radians(50), 0.0)
                bpy.context.view_layer.update()
                row['tail_pulled_max_section_angle_deg'] = float(ring_angles(eval_verts(mesh), mesh["rings"], mesh["sides"]).max())
                row['rest_section_angle_deg'] = float(ring_angles(orig_verts(mesh), mesh["rings"], mesh["sides"]).max())
            out.append(row)
            print(fix, label, "fit" if fit else "off", {k_: (round(v, 2) if isinstance(v, float) else v) for k_, v in row.items() if k_ not in ('rig', 'config', 'follow_chain_curve', 'ease')}, "ease", row['ease'][:4])


run("straight6", "Tube", [("1 unit", dict(units='ALL')), ("3 units", dict(units='COUNT', unit_count=3)), ("per bone", dict(units='PER_BONE'))], True)
run("s12", "Tube", [("1 unit", dict(units='ALL')), ("2 units", dict(units='COUNT', unit_count=2)), ("3 units", dict(units='COUNT', unit_count=3)),
                    ("4 units", dict(units='COUNT', unit_count=4)), ("per bone", dict(units='PER_BONE'))], True)
run("tentacle", "Mesh", [("1 unit", dict(units='ALL')), ("2 units", dict(units='COUNT', unit_count=2)), ("3 units", dict(units='COUNT', unit_count=3)), ("per bone", dict(units='PER_BONE'))], False)
run("tail", "Mesh", [("1 unit", dict(units='ALL')), ("2 units", dict(units='COUNT', unit_count=2)), ("per bone", dict(units='PER_BONE'))], False)
run("snake", "Mesh", [("1 unit", dict(units='ALL')), ("2 units", dict(units='COUNT', unit_count=2)), ("4 units", dict(units='COUNT', unit_count=4)), ("per bone", dict(units='PER_BONE'))], False)
save_json("t_follow.json", out)
