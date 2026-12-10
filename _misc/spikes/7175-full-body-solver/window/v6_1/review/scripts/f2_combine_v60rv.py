"""REVIEW v6.0 finding-2 question: does making the first contact (Layer method: active action set to Combine, a Replace layer strip under it) change an existing animation?
-- <kind plain|rigify> <out> <variant: plain|nla|scale>   variant nla: the animator already has an NLA track with a strip (Replace) under the active action"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rv, json, math, random, numpy as np, bpy
from mathutils import Euler, Quaternion
A = sys.argv[sys.argv.index("--") + 1:]; OUT, KIND, VAR = A[0], A[1], A[2]  # RV61: arg order of review/scripts/run.sh
G = rv.init(KIND, OUT); C, R, S, E, V60, LAY, B = G["C"], G["R"], G["S"], G["E"], G["V60"], G["LAY"], G["B"]
RES = dict(kind=KIND, variant=VAR); sc = rv.sc(); sc.frame_start = 1; sc.frame_end = 24
rng = random.Random(7); ob = G["arm"]
ctrls = [it[0] for it in R.plan(C.mode)]
up = np.array(R.up, float)
# ---- the animator's animation (normal-mode keys, KEYFRAME): rotations, root translation, scale keys, custom properties with non-default values
props = []
if KIND == "plain":
    for bn, nm, val, dflt in (("mixamorig:LeftArm", "ik_fk", 0.7, 0.0), ("mixamorig:RightUpLeg", "stretch", 0.4, 1.0), ("mixamorig:Spine1", "follow", 2.0, 1.0)):
        pb = R.pb[bn]; pb[nm] = val; pb.id_properties_ui(nm).update(default=dflt, min=-10, max=10); props.append((bn, nm))
else:
    for b, pr in R.switches: props.append((b, pr))
    for bn, nm in (("torso", "neck_follow"), ("torso", "head_follow")):
        if bn in R.pb and nm in R.pb[bn].keys(): props.append((bn, nm))
RES["props"] = props
root = (R.map.get("translate") or {}).get("control") or ctrls[0]
scale_bones = [c for c in ctrls if c != root][:3]
for f in (1, 12, 24):
    rv.at(f)
    for c in ctrls:
        pb = R.pb[c]
        e = Euler((rng.uniform(-0.25, 0.25), rng.uniform(-0.25, 0.25), rng.uniform(-0.25, 0.25)))
        if pb.rotation_mode == 'QUATERNION': pb.rotation_quaternion = pb.rotation_quaternion @ e.to_quaternion()
        elif pb.rotation_mode != 'AXIS_ANGLE': pb.rotation_euler = tuple(np.array(pb.rotation_euler) + np.array(e))
    pbr = R.pb[root]; pbr.location = tuple(np.array(pbr.location) + np.array([rng.uniform(-0.05, 0.05) for _ in range(3)]))
    if "scale" in VAR or "nla" in VAR:
        for c in scale_bones: R.pb[c].scale = (1.0 + rng.uniform(-0.15, 0.15), 1.0 + rng.uniform(-0.15, 0.15), 1.0 + rng.uniform(-0.15, 0.15))
    for bn, nm in props:
        v = R.pb[bn][nm]
        if isinstance(v, float): R.pb[bn][nm] = float(rng.choice([0.0, 0.3, 1.0])) if KIND == "rigify" else float(v + rng.uniform(-0.3, 0.3))
        R.pb[bn].keyframe_insert(data_path='["%s"]' % nm, frame=f, group=bn)
    for c in ctrls: rv.key_bone(c, f)
ad = ob.animation_data; RES["blend_of_file"] = ad.action_blend_type
if "replace" in VAR: ad.action_blend_type = 'REPLACE'     # Blender's default for a new action on most rigs (ARP, Rig Creator files are REPLACE): the risky case
RES["blend0"] = ad.action_blend_type
if "nla" in VAR:   # an existing NLA layer below: another action animating the root and the first spine control, pushed into a track, the animator's action on top (Replace)
    base = bpy.data.actions.new("Base walk"); sl = base.slots.new(id_type='OBJECT', name=ob.name); lay = base.layers.new("L"); cb = lay.strips.new(type='KEYFRAME').channelbag(sl, ensure=True)
    for c in (root, scale_bones[0]):
        for i in range(3):
            fc = cb.fcurves.new('pose.bones["%s"].location' % c, index=i)
            for f in (1, 24): fc.keyframe_points.insert(f, 0.03 * (i + 1) * (1 if f == 1 else -1))
        fc = cb.fcurves.new('pose.bones["%s"].scale' % c, index=0); fc.keyframe_points.insert(1, 1.2); fc.keyframe_points.insert(24, 0.9)
    tr = ad.nla_tracks.new(); tr.name = "Animator base"; st = tr.strips.new("Base walk", 1, base); st.action_slot = sl; st.blend_type = 'REPLACE'
FR = [x * 0.25 for x in range(4, 24 * 4 + 1)]
base_m = rv.bonemats(FR); base_m2 = rv.bonemats(list(reversed(FR))); RES["determinism_two_orders"] = rv.matdiff_split(base_m, base_m2); stat0 = rv.static_channels(); d0 = rv.adump(); RES["counts0"] = rv.count_types(d0)
# ---- 1) the pure flip, exactly as LAY.ensure does it, with no layer key: what changes?
ctx = B.make_ctx(C, 5, [], [], []); st_ = E.load(); LAY.ensure(ctx, st_, 4, 10); E.save(st_); B.restore_view(ctx)
RES["after_ensure_layer"] = rv.layer_state(); m1 = rv.bonemats(FR); RES["pure_flip_vs_before"] = rv.matdiff_split(base_m, m1)
# quaternion property values (not matrices) under Combine: normalised by NLA
qd = 0.0
for f in (5.5, 17.25):
    rv.at(f)
for f in (5.5, 17.25):
    pass
LAY.cleanup_if_empty(ctx, st_); E.save(st_); RES["after_cleanup"] = rv.layer_state(); m1b = rv.bonemats(FR); RES["pure_flip_removed_vs_before"] = rv.matdiff_split(base_m, m1b)
# ---- 2) the real thing: one contact on a foot, frames 5..8 (on at 5, off at 9), through the window's toggle with Auto key
ends = [n for i, n in enumerate(S.names) if S.is_end[i]]; rv.at(5); P = rv.Pw(); foot = min(ends, key=lambda n: float(P[S.idx[n]] @ up)); RES["foot"] = foot
rv.autokey(True); rv.at(5); RES["on"] = rv.toggle(foot); rv.at(9); RES["off"] = rv.toggle(foot)
RES["contacts"] = [(c["jn"], c["a"], c["b"], c["e"], E.methods.get(c.key())) for c in E.read()]; RES["layer_with_contact"] = rv.layer_state()
d1 = rv.adump(); rows = rv.adiff(d0, d1); RES["anim_rows_with_contact"] = dict(n=len(rows), kinds=sorted({(r[0], r[3], r[7]) for r in rows}, key=str)[:40])
import re
keyed_bones = sorted({re.match(r'pose\.bones\["(.+?)"\]', r[1]).group(1) for r in rows if r[1].startswith("pose.bones")})
m2 = rv.bonemats(FR); RES["keyed_bones_by_switch"] = keyed_bones
outside = [f for f in FR if f <= 3 or f >= 11]
RES["contact_vs_before_outside_4_10_unkeyed_bones"] = rv.matdiff_split({f: base_m[f] for f in outside}, {f: m2[f] for f in outside}, skip_bones=keyed_bones)
RES["contact_vs_before_outside_4_10_all_bones"] = rv.matdiff_split({f: base_m[f] for f in outside}, {f: m2[f] for f in outside})
# ---- 3) remove the contact (list delete button)
for c in E.read(): V60.delete_contact(C, c)
RES["layer_after_removal"] = rv.layer_state(); d2 = rv.adump(); rows2 = rv.adiff(d0, d2)
RES["anim_rows_after_removal"] = dict(n=len(rows2), by=sorted({(r[0], r[3], r[6], r[7]) for r in rows2}, key=str)[:40])
m3 = rv.bonemats(FR); RES["removed_vs_before_all"] = rv.matdiff_split(base_m, m3)
# ---- 4) the same with the seen-pose keys taken out again (keys that were not there before): is everything else exactly as before?
for fc in rv.fcurves_of(rv.action()):
    k0 = d0.get((fc.data_path, fc.array_index), {})
    for kp in reversed(list(fc.keyframe_points)):
        if round(kp.co.x, 4) not in k0: fc.keyframe_points.remove(kp)
    fc.update()
d3 = rv.adump(); rows3 = rv.adiff(d0, d3); RES["anim_rows_after_removing_added_keys"] = dict(n=len(rows3), rows=[r[:6] for r in rows3[:20]])
m4 = rv.bonemats(FR); RES["removed_and_added_keys_out_vs_before"] = rv.matdiff_split(base_m, m4)
try:
    import puppet_v61_live as LIVE_
except ImportError: LIVE_ = None
rv.at(5); rv.at(9); rv.autokey(True); rv.at(5); rv.toggle(foot); rv.at(9); rv.toggle(foot); rv.autokey(False); mL = rv.bonemats(FR)   # RV61: a contact again (Live), every quarter frame scrubbed
st_mid = rv.static_channels(); RES["static_changed_after_live_scrub"] = {b: round(float(np.abs(st_mid[b] - stat0[b]).max()), 5) for b in stat0 if b in st_mid and float(np.abs(st_mid[b] - stat0[b]).max()) > 1e-6}
ok_, b_ = LIVE_.bake_blocking(C) if LIVE_ else (None, None); mB = rv.bonemats(FR); st_b = rv.static_channels(); RES["bake_state"] = LIVE_.S["state"] if LIVE_ else None; RES["layer_after_bake"] = rv.layer_state(); RES["static_changed_after_bake"] = {b: round(float(np.abs(st_b[b] - stat0[b]).max()), 5) for b in stat0 if b in st_b and float(np.abs(st_b[b] - stat0[b]).max()) > 1e-6}
(LIVE_.remove_bake(C) if LIVE_ else None); rv.bonemats(FR)
stat1 = rv.static_channels(); RES["static_channels_changed_by_tool"] = {b: round(float(np.abs(stat1[b] - stat0[b]).max()), 5) for b in stat0 if b in stat1 and float(np.abs(stat1[b] - stat0[b]).max()) > 1e-6}
rv.dumpj("f2_%s_%s.json" % (KIND, VAR), RES); rv.log("F2 DONE", json.dumps(RES, default=str)[:6000])
