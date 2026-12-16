"""The maintainer's test meshes (tentacle, tail, snake): T1 rest displacement and a 60 degree bend of the converted rig against the same bend on the plain chain
(vertex distance between the two results, metres and as a fraction of the chain length; mean and 95th percentile and max). Run: run_bfa.sh - tests/t_meshes.py"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
qb = load_addon(); qb.register()
out = []
BASE = dict(units='ALL', unit_count=3, segments_mode='AUTO', segments=8, segment_length=0.0, ease_in=1.0, ease_out=1.0, handle_type='TANGENT',
            controls=True, control_length=0.15, stretch=True, keep_volume=False, keep_weights=True, action='CONVERT')
for key, n, cfgs in (("tentacle", 6, [("1 unit", dict(units='ALL')), ("3 units", dict(units='COUNT', unit_count=3)), ("per bone", dict(units='PER_BONE'))]),
                     ("tail", 5, [("1 unit", dict(units='ALL')), ("per bone", dict(units='PER_BONE'))]),
                     ("snake", 14, [("1 unit", dict(units='ALL')), ("2 units", dict(units='COUNT', unit_count=2)), ("per bone", dict(units='PER_BONE'))])):
    for label, cfg in cfgs:
        bpy.ops.wm.open_mainfile(filepath=os.path.join(BLEND, key + ".blend"))
        arm = bpy.data.objects["Rig"]; mesh = bpy.data.objects["Mesh"]
        V0 = orig_verts(mesh)
        names = [b.name for b in arm.data.bones]
        length = sum(b.length for b in arm.data.bones)
        pos, jrot = bend_plain(arm, names, math.radians(60))
        Vp = eval_verts(mesh)
        reset_pose(arm)
        convert(arm, **{**BASE, **cfg})
        V1 = eval_verts(mesh)
        rest = float(np.abs(V1 - V0).max())
        # controls in chain order
        cs = [b for b in arm.data.bones if not b.use_deform]
        root = [b for b in cs if b.parent is None or b.parent.use_deform][0]
        chain = [root]
        while True:
            nx = [c for c in cs if c.parent == chain[-1]]
            if not nx: break
            chain.append(nx[0])
        k = len(chain) - 1
        pose_controls(arm, [c.name for c in chain], [j * n // k for j in range(k + 1)], pos, jrot)
        Vb = eval_verts(mesh)
        d = np.linalg.norm(Vb - Vp, axis=1)
        row = dict(mesh=key, config=label, bones_plain=n, units=k, length_m=length, rest_disp_max_m=rest, bent_vs_plain_mean_m=float(d.mean()),
                   bent_vs_plain_p95_m=float(np.percentile(d, 95)), bent_vs_plain_max_m=float(d.max()),
                   max_frac_of_length=float(d.max() / length), finite=bool(np.isfinite(Vb).all()),
                   segments=sorted(b.bbone_segments for b in arm.data.bones if b.use_deform))
        out.append(row)
        print(key, label, {k_: (round(v, 5) if isinstance(v, float) else v) for k_, v in row.items() if k_ not in ('mesh', 'config')})
save_json("t_meshes.json", out)
