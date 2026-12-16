"""T4 options (and T1 for every combination): every option combination of Quick Bendy Bone on the 6-bone tail runs without error,
gives the documented bone counts (units+1 controls and units bendy bones with controls; units bendy bones without),
keeps the rest pose (max vertex displacement), keeps the total weight per vertex, and names the vertex groups after the new bendy bones.
Also the Auto segments table.   Run: run_bfa.sh - tests/t4_options.py"""
import os, sys, itertools, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
qb = load_addon(); qb.register()
from bfa_quick_bendy import recipe

rows = []
fails = []
UN = [('ALL', {}, 1), ('PER_BONE', {}, 6), ('COUNT', {'unit_count': 2}, 2), ('COUNT', {'unit_count': 4}, 4)]
t0 = time.time()
combos = []
for (u, ukw, k) in UN:
    for sm, skw in (('AUTO', {}), ('FIXED', {'segments': 5})):
        for kw_ in (True, False):
            for ctrl in (True, False):
                if ctrl:
                    for ht in ('TANGENT', 'ABSOLUTE', 'AUTOMATIC'):
                        for st, kv in ((True, False), (True, True), (False, False)):
                            combos.append((u, ukw, k, sm, skw, kw_, ctrl, ht, st, kv))
                else:
                    combos.append((u, ukw, k, sm, skw, kw_, False, 'TANGENT', False, False))
print("combinations:", len(combos))
for (u, ukw, k, sm, skw, keepw, ctrl, ht, st, kv) in combos:
    bpy.ops.wm.open_mainfile(filepath=os.path.join(BLEND, "straight6.blend"))
    arm = bpy.data.objects["Rig"]; tube = bpy.data.objects["Tube"]
    V0 = orig_verts(tube)
    w0 = np.zeros(len(V0))
    for v in tube.data.vertices:
        w0[v.index] = sum(g.weight for g in v.groups)
    cfg = dict(units=u, segments_mode=sm, keep_weights=keepw, controls=ctrl, handle_type=ht, stretch=st, keep_volume=kv, **ukw, **skw)
    err = None
    try:
        r = convert(arm, **cfg)
    except Exception as e:
        err = repr(e); r = None
    row = dict(cfg=cfg, error=err)
    if err is None:
        bones = arm.data.bones
        nb = len(bones)
        nctrl = len([b for b in bones if not b.use_deform])
        nbendy = len([b for b in bones if b.use_deform])
        cons = sum(len(pb.constraints) for pb in arm.pose.bones)
        exp_bones = (k + 1 + k) if ctrl else k
        exp_cons = k if (ctrl and st) else 0
        V1 = eval_verts(tube)
        w1 = np.zeros(len(V0))
        for v in tube.data.vertices:
            w1[v.index] = sum(g.weight for g in v.groups)
        groups = sorted(g.name for g in tube.vertex_groups)
        bn = sorted(b.name for b in bones if b.use_deform)
        row.update(result=str(r), bones=nb, expected_bones=exp_bones, controls=nctrl, bendy=nbendy, constraints=cons, expected_constraints=exp_cons,
                   rest_disp_max_m=float(np.abs(V1 - V0).max()),
                   weight_sum_max_change=float(np.abs(w1 - w0).max()) if keepw else None,
                   groups_match_bendy=(groups == bn) if keepw else None,
                   segments=sorted(b.bbone_segments for b in bones if b.use_deform))
        ok = (nb == exp_bones and cons == exp_cons and row['rest_disp_max_m'] < 1e-5 and 'FINISHED' in r
              and (not keepw or (row['weight_sum_max_change'] < 1e-5 and row['groups_match_bendy'])))
        row['ok'] = ok
        if not ok:
            fails.append(row)
    else:
        row['ok'] = False
        fails.append(row)
    rows.append(row)
print("runs", len(rows), "failed", len(fails), "time %.0f s" % (time.time() - t0))
for f in fails[:10]:
    print("FAIL", f)

# Auto segments table (recipe rule): unit length vs thickness (radius)
table = []
for L in (0.1, 0.25, 0.5, 1.0, 2.0, 3.0, 6.0):
    table.append(dict(unit_length=L, **{"radius_%g" % r: recipe.auto_segments(L, r) for r in (0.02, 0.05, 0.1, 0.25)},
                      thickness_unknown=recipe.auto_segments(L, 0.0), seg_len_0_25=recipe.auto_segments(L, 0.1, 0.25)))
for t in table:
    print(t)
# what the tool picks on the real rigs (units per bone / one unit)
picks = []
for fix, cfg in (("straight6", dict(units='ALL')), ("straight6", dict(units='PER_BONE')), ("s12", dict(units='ALL')), ("s12", dict(units='COUNT', unit_count=4)),
                 ("branch", dict(units='ALL')), ("arms", dict(units='ALL')), ("arms", dict(units='PER_BONE'))):
    bpy.ops.wm.open_mainfile(filepath=os.path.join(BLEND, fix + ".blend"))
    arm = bpy.data.objects["Rig"]
    chain_names = [b.name for b in arm.data.bones if b.name != 'chest']
    convert(arm, names=chain_names, **cfg)
    picks.append(dict(fixture=fix, cfg=cfg, units=[(b.name, round(b.length, 3), b.bbone_segments) for b in arm.data.bones if b.use_deform]))
    print(picks[-1])
save_json("t4_options.json", dict(rows=rows, fails=fails, table=table, picks=picks, total=len(rows)))
