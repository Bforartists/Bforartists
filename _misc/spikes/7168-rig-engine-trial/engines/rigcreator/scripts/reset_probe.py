import bpy, math, sys, json
sys.argv = [sys.argv[0], "--", "template", "<work>/engines/rigcreator/configs/rigcreator__biped_light.json", "<work>/engines/rigcreator/work/_x.json", "ik"]
src = open("<work>/engines/rigcreator/scripts/rebuild_rc.py").read()
src = src[:src.index("# ---- run ----")]
exec(compile(src, "rb", "exec"))
fresh = None
names = deform_names()
pose_and_key(True)
m0 = {f: mats(names, [f])[f] for f in FR}
b0 = {b.name: (b.matrix_local.copy(), b.bbone_segments) for b in rig.data.bones}
cons0 = {pb.name: [(c.type, getattr(c, "rest_length", None), c.influence) for c in pb.constraints] for pb in rig.pose.bones}
for i in range(3):
    press()
    m = {f: mats(names, [f])[f] for f in FR}
    print("press", i, {f: diff({f: m0[f]}, {f: m[f]}) for f in FR})
    # which bones differ
    worst = sorted(((n, (m0[21][n].translation - m[21][n].translation).length * 1000) for n in names), key=lambda x: -x[1])[:5]
    print(" worst@21", [(n, round(v, 2)) for n, v in worst])
    cons1 = {pb.name: [(c.type, getattr(c, "rest_length", None), c.influence) for c in pb.constraints] for pb in rig.pose.bones}
    chg = [n for n in cons0 if cons0[n] != cons1[n]]; print(" constraints changed on", len(chg), chg[:8])
    bm = [b.name for b in rig.data.bones if (b.matrix_local - b0[b.name][0]).median_scale > 1e-6 if False]
    print(" bone matrix changed", sum(1 for b in rig.data.bones if max(abs(x) for r in (b.matrix_local - b0[b.name][0]) for x in r) > 1e-6))
