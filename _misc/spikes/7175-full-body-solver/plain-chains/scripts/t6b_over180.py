"""Keys past 180 degrees. The user keys a bone rotated by 200 degrees at frame 21 (rest at frame 1), checks the mesh at every frame (reference).
Then the tool touches a joint at frame 21 (rewrites every control from the puppet) and the controls are keyed again at frame 21. Mesh at frames 1..21 against the reference."""
import sys; sys.path.insert(0, (__import__("os").environ.get("PUPPET_WORK", ".") + "/plain-chains/scripts"))
import plain as pl, subjects as sj, numpy as np, json, bpy, puppet as pp
subj = sys.argv[sys.argv.index("--") + 1]; cfg = sj.CFG[subj]
R, m, g, p = pl.make_rig(subj, tag="_o180"); solver = sj.setup(R, cfg); S = R.S; sc = bpy.context.scene
controls = [it[0] for it in R.plan("fk")]
bones = [b.name for b in R.bones]
# candidate bones: one per rotation mode present (not the root), prefer a leaf-ish limb bone
cands = {}
for b in bones[1:]:
    cands.setdefault(R.pb[b].rotation_mode, b)
if not any(k in ("XYZ", "YXZ", "ZXY", "ZYX", "XZY", "YZX") for k in cands): cands["XYZ(forced)"] = bones[-2]
res = dict(subject=subj, cases=[])
for mode, b in cands.items():
    for deg, ax in ((200, 1), (270, 1), (400, 0)):
        if mode.endswith("(forced)"): R.pb[b].rotation_mode = 'XYZ'; mode_ = 'XYZ'
        else: mode_ = mode
        sc.frame_set(1); pl.reset(R)
        if R.ob.animation_data: R.clear_animation()
        R.key_controls(controls, 1, switch_props=False)
        sc.frame_set(21); pl.set_rot(R.pb[b], ax, deg); R.vl.update()
        R.key_controls(controls, 21, switch_props=False)
        ref = []
        for f in range(1, 22): sc.frame_set(f); ref.append(pl.mesh_pts(R).copy())
        sc.frame_set(21)
        raw = tuple(R.pb[b].rotation_quaternion) if mode_ == 'QUATERNION' else tuple(R.pb[b].rotation_euler)
        # tool touch at frame 21: press, no movement, release
        pose = R.read_pose()[0]; j = S.idx[S.names[-1]]
        sess = pp.DragSession(R, solver, "fk", pinned=[]).press(pose, j); sess.move(pose.P[j].copy()); sess.release()
        raw2 = tuple(R.pb[b].rotation_quaternion) if mode_ == 'QUATERNION' else tuple(R.pb[b].rotation_euler)
        at21 = pl.maxmm(pl.mesh_pts(R), ref[20])
        R.key_controls(controls, 21, switch_props=False)
        new = []
        for f in range(1, 22): sc.frame_set(f); new.append(pl.mesh_pts(R).copy())
        d = [pl.maxmm(new[i], ref[i]) for i in range(21)]
        res["cases"].append(dict(bone=b, rotation_mode=mode_, degrees=deg, axis=ax, channel_before=raw, channel_after_touch=raw2, mesh_diff_at_frame21_before_rekey_mm=at21,
                                 inbetween_max_mm=max(d[1:20]), at_frame21_mm=d[20], by_frame_mm=d))
        print(subj, mode_, b, deg, "touch at 21: %.4f mm | after re-key, in-between max %.1f mm" % (at21, max(d[1:20])), "| channel", [round(x, 2) for x in raw], "->", [round(x, 2) for x in raw2])
pl.dump(pl.W + "results/t6b_over180_%s.json" % subj, res)
