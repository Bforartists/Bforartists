"""v5.7 feature B acceptance (pin ranges, bake, remove, undo, playback identity). bforartists -b <rig> --python b_accept.py -- <code> <plain|rigify> <out dir> <tag>"""
import sys, os, json, math, time
sys.path.insert(0, (__import__("os").environ.get("PUPPET_WORK", ".") + "/window/v6_0/tests/v57"))
import numpy as np, bpy
import v57h as H
from r5 import G
import r5
A = sys.argv[sys.argv.index("--") + 1:]; KIND, OUT, TAG = A[1], A[2], A[3]
H.init(KIND, OUT, register=True)
C, R, S, J, CT, PW, V57 = G["C"], G["R"], G["S"], G["J"], G["CT"], G["PW"], G["V57"]
TOOL = [True]; PW.puppet_tool_now = lambda: TOOL[0]; PW._push_later = lambda msg: bpy.ops.ed.undo_push(message=msg)
lat = np.cross(R.up, R.fwd); out = dict(kind=KIND, cases={})
def case(n, d): out["cases"][n] = d; print(TAG, n, json.dumps(r5.r2(d, 3), default=str), flush=True)
def idx(k): return S.idx[J[k]]
def at(f): bpy.context.scene.frame_set(f); R.rebind(); R.vl.update()
def posn(): return r5.rigP_world()
def curves():
    d = {}
    for fc, _ in V57.rig_fcurves(C): d["%s|%d" % (fc.data_path, fc.array_index)] = [(round(float(k.co.x), 4), round(float(k.co.y), 6), k.interpolation, k.type) for k in fc.keyframe_points]
    return d
def curves_equal(a, b):
    ka, kb = set(a), set(b)
    diff = [k for k in ka | kb if a.get(k) != b.get(k)]
    return dict(curves_before=len(a), curves_after=len(b), keys_before=sum(len(v) for v in a.values()), keys_after=sum(len(v) for v in b.values()), differing_curves=len(diff), exact=(not diff))
def all_bones():
    ob = R.ob; Mw = np.array(ob.matrix_world); return np.array([(Mw @ np.append(np.array(p.head), 1))[:3] for p in R.pb] + [(Mw @ np.append(np.array(p.tail), 1))[:3] for p in R.pb])
def setup(frames=(1, 24)):
    r5.reset("fk"); C.pins = {}; C.tracks = {}; bpy.context.scene.tool_settings.use_keyframe_insert_auto = True
    at(1); pb = R.pb[CT["body"]]
    for dp in ("location", "rotation_quaternion", "rotation_euler"): pb.keyframe_insert(data_path=dp, frame=1)
    at(24); r5.move(CT["body"], lat * 0.30 - R.up * 0.15)
    for dp in ("location", "rotation_quaternion", "rotation_euler"): pb.keyframe_insert(data_path=dp, frame=24)
    at(1)
    for k in ("foot_L", "foot_R"): C.toggle(J[k], "PIN_LOC")
    for jn in list(C.tracks): C.tracks[jn][0]["b"] = 24
    V57.write_keys(C); C.save_pins(); bpy.ops.ed.undo_push(message="scene")
    return {k: np.array(C.tracks[J[k]][0]["loc"]) for k in ("foot_L", "foot_R")}
def slide(plant, fr):
    s = {}
    for f in fr:
        at(f); P = posn(); s[f] = max(float(np.linalg.norm(P[idx(k)] - R.to_world(plant[k])) * 1e3) for k in plant)
    return s
def knee(fr):
    a = {}
    for f in fr:
        at(f); P = posn(); v = []
        for sd in ("L", "R"):
            u = P[idx("thigh_" + sd)] - P[idx("knee_" + sd)]; w = P[idx("foot_" + sd)] - P[idx("knee_" + sd)]; v.append(math.degrees(math.acos(max(-1, min(1, u @ w / np.linalg.norm(u) / np.linalg.norm(w))))))
        a[f] = v
    return a
FR = list(range(1, 25))
plant = setup(); pre = curves()
s0 = slide(plant, FR); case("scene: before bake", dict(slide_mm_max=max(s0.values()), slide_mm_by_frame={f: round(v, 1) for f, v in s0.items() if f in (1, 6, 12, 18, 24)}, tracks={k: [(r["a"], r["b"]) for r in v] for k, v in C.tracks.items()}, props=[k for k in R.ob.keys() if k.startswith("puppet_pin")],
                                          prop_keys=V57.keys_of(R.ob, J["foot_L"])))
kn0 = knee(FR)
res = {}
for step in (1, 2, 4):
    setup(); t0 = time.perf_counter(); r = V57.bake_pins(C, 1, 24, step); res[step] = r
    s = slide(plant, FR); kn = knee(FR); kd = max(abs(kn[f][i] - kn[f - 1][i]) for f in FR[1:] for i in (0, 1)); kd0 = max(abs(kn0[f][i] - kn0[f - 1][i]) for f in FR[1:] for i in (0, 1))
    bf = r["frames"]; inb = [f for f in FR if f not in bf]
    case("bake step %d" % step, dict(frames_baked=len(bf), ms_per_frame=r["ms_per_frame"], ms_total=r["ms_total"], keys_channel_groups=r["keys_inserted"], fcurve_keys=r["fcurve_keys"], fcurves=r["fcurves_touched"], controls=len(r["controls"]), solve_pin_slip_mm=r["pin_slip_mm"],
          slide_all_max=max(s.values()), slide_on_baked_frames_max=max(s[f] for f in bf), slide_in_between_max=(max(s[f] for f in inb) if inb else None), knee_max_change_per_frame_deg=kd, knee_before_bake_max_change=kd0, knee_range_deg=[min(kn[f][0] for f in FR), max(kn[f][0] for f in FR)]))
    if step == 1:
        post = curves()
        # remove baked: exact?
        rm = V57.remove_baked(C); at(1); case("remove baked keys (step 1)", dict(removed=rm, **curves_equal(pre, curves())))
# re-bake replaces
setup(); V57.bake_pins(C, 1, 24, 1); k1 = curves(); r2 = V57.bake_pins(C, 1, 24, 1); case("re-bake replaces", dict(replaced=r2["replaced_old_bake"], same_key_count=(sum(len(v) for v in curves().values()) == sum(len(v) for v in k1.values())), max_value_diff=max((abs(a[1]-b[1]) for kk in k1 for a, b in zip(k1[kk], curves().get(kk, [])) ), default=0.0)))
V57.remove_baked(C)
# undo of a bake (operator, one undo step)
setup(); at(1); pre_u = curves(); bpy.ops.ed.undo_push(message="before bake"); ch_pre = r5.channels()
bpy.ops.puppet.bake(); post_u = curves(); bpy.ops.ed.undo(); R.rebind(); C.R.rebind()
case("undo of the bake operator", dict(keys_after_bake=sum(len(v) for v in post_u.values()), **curves_equal(pre_u, curves())))
# playback identity: bake, leave, remove everything puppet
setup(); V57.bake_pins(C, 1, 24, 1); bpy.context.scene.tool_settings.use_keyframe_insert_auto = False
ref = {}
for f in FR: at(f); ref[f] = all_bones()
mesh_ref = {}
for f in (1, 12, 24): at(f); mesh_ref[f] = r5.mesh_world()
PW.unregister()
ob = R.ob
for fc, ow in V57.all_fcurves(ob):
    if fc.data_path.startswith('["puppet_pin_'): ow.remove(fc)
for k in [k for k in ob.keys() if k.startswith("puppet_pin") or k.startswith("_puppet")]: del ob[k]
R.rebind(); worst = 0.0; worst_mesh = 0.0
for f in FR:
    at(f); worst = max(worst, float(np.abs(all_bones() - ref[f]).max()) * 1e3)
for f in (1, 12, 24): at(f); worst_mesh = max(worst_mesh, float(np.abs(r5.mesh_world() - mesh_ref[f]).max()) * 1e3)
case("playback identity (tool unregistered, puppet props and curves deleted)", dict(max_bone_diff_mm=worst, max_mesh_diff_mm=worst_mesh, handlers_left=[f.__name__ for lst in (bpy.app.handlers.frame_change_post, bpy.app.handlers.depsgraph_update_post) for f in lst if "puppet" in f.__module__ or f.__name__.startswith("_frame") or f.__name__.startswith("_depsg")]))
r5.dumpj("b_accept_%s.json" % KIND, out)
