"""v5.7 feature B3: the three ways to hold animated pins side by side. bforartists -b <rig> --python b_methods.py -- <code> <plain|rigify_fk|rigify_ik|tube> <out dir> <tag>"""
import sys, os, json, math, time
sys.path.insert(0, (__import__("os").environ.get("PUPPET_WORK", ".") + "/window/v5_7/tests/v57")); sys.path.insert(0, (__import__("os").environ.get("PUPPET_WORK", ".") + "/window/v5_7/tests/rv"))
import numpy as np, bpy
import r5
from r5 import G
A = sys.argv[sys.argv.index("--") + 1:]; CODE, OUT, TAG = A[0], A[2], A[3]; SCEN = A[4] if len(A) > 4 else A[1]
if SCEN == "tube":
    sys.path.insert(0, CODE); import puppet as pp, puppet_window as PW, puppet_v57 as V57
    MAP = (__import__("os").environ.get("PUPPET_WORK", ".") + "/variety/tube/review/maps/T12__tilt30.json")
    C = PW.CORE; PW.register(MAP, os.environ.get("TEMP", OUT), mode="keep", solver="PUPPET"); R = C.R; S = R.S; C.init_snap = C.snap_all()
    G.update(C=C, R=R, S=S, PW=PW, KIND="tube", OUT=OUT, V57=V57, CODE=CODE, Mo=np.array(R.ob.matrix_world)[:3, :3]); J = {}; CT = {"body": "t01"}
    pinj = ["t12.tip"]
else:
    kind = "plain" if SCEN == "plain" else "rigify"
    import v57h as H
    H.init(kind, OUT, register=True); C, R, S, J, CT, PW, V57 = G["C"], G["R"], G["S"], G["J"], G["CT"], G["PW"], G["V57"]
    pinj = [J["foot_L"], J["foot_R"]]
TOOL = [True]; PW.puppet_tool_now = lambda: TOOL[0]; PW._push_later = lambda msg: bpy.ops.ed.undo_push(message=msg)
INIT = C.init_snap; lat = np.cross(R.up, R.fwd); out = dict(scenario=SCEN, cases={}); SC = lambda: bpy.context.scene
def case(n, d): out["cases"][n] = d; print(TAG, n, json.dumps(r5.r2(d, 2), default=str), flush=True)
def at(f): SC().frame_set(f); R.rebind(); R.vl.update()
def P_(): return r5.rigP_world()
def keyctrl(c, f):
    for dp in ("location", "rotation_quaternion", "rotation_euler"): R.pb[c].keyframe_insert(data_path=dp, frame=f)
def curves():
    d = {}
    for fc, _ in V57.rig_fcurves(C): d["%s|%d" % (fc.data_path, fc.array_index)] = [(round(float(k.co.x), 4), round(float(k.co.y), 6), k.interpolation, k.type) for k in fc.keyframe_points]
    return d
def nkeys(): return sum(len(v) for v in curves().values()) + sum(len(fc.keyframe_points) for o in bpy.data.objects if o.name.startswith("PuppetHold") for fc, _ in V57.all_fcurves(o))
def setup():
    for o in [o for o in bpy.data.objects if o.name.startswith("PuppetHold")]: bpy.data.objects.remove(o)
    C.pins = {}; C.tracks = {}; SC().tool_settings.use_keyframe_insert_auto = True
    if SCEN == "tube": C.restore_all(C.init_snap); R.clear_animation()
    else: r5.reset("ik" if SCEN == "rigify_ik" else "fk")
    C.tracks = {}; C.pins = {}; at(1)
    if SCEN == "rigify_ik":
        c = CT["footik_L"]; keyctrl(c, 1); at(24); r5.move(c, lat * 0.15); keyctrl(c, 24); at(1)       # the IK foot slides 150 mm sideways under the animation
    else:
        c = CT["body"]; keyctrl(c, 1); at(24); r5.move(c, lat * 0.30 - R.up * 0.15) if SCEN != "tube" else r5.move(c, lat * 0.25); keyctrl(c, 24); at(1)
    for jn in pinj: C.toggle(jn, "PIN_LOC")
    for jn in list(C.tracks): C.tracks[jn][0]["b"] = 20
    V57.write_keys(C); C.save_pins()
    if SCEN == "rigify_ik": C.tracks = {J["foot_L"]: C.tracks[J["foot_L"]]}; C.pins = {k: v for k, v in C.pins.items() if k in C.tracks}; V57.write_keys(C)
    return {jn: np.array(C.tracks[jn][0]["loc"]) for jn in C.tracks}
def measure(plant, fr):
    s = {}; pos = {}
    for f in fr:
        at(f); P = P_(); pos[f] = P.copy(); s[f] = max(float(np.linalg.norm(P[S.idx[jn]] - R.to_world(plant[jn])) * 1e3) for jn in plant)
    return s, pos
FR = list(range(1, 31)); RNG = list(range(1, 21))
plant = setup(); pre = curves(); n0 = nkeys(); s0, pos0 = measure(plant, FR)
case("before: animation alone", dict(slide_max_in_range=max(s0[f] for f in RNG), pinned=sorted(plant)))
# reference: the puppet's own solve (bake, every frame)
V57.bake_pins(C, 1, 20, 1); sref, posref = measure(plant, FR); V57.remove_baked(C)
mid = [S.idx[J[k]] for k in ("knee_L", "knee_R") if k in J] or [S.idx["t06"]]
for method, ramp in (("IK", 0), ("HOLDERS", 0), ("HOLDERS", 4), ("BAKE", 0), ("AUTO", 0)):
    plant = setup(); pre = curves(); n0 = nkeys(); t0 = time.perf_counter()
    res = V57.hold_pins(C, method, 1, 20, 1, ramp=ramp)
    ms = (time.perf_counter() - t0) * 1e3; s, pos = measure(plant, FR); n1 = nkeys()
    used = sorted(set(m for m, _ in res["per_joint"].values()))
    if used == ["none"]: case("%s%s" % (method, "" if not ramp else " ramp %d" % ramp), dict(not_possible=[m for _, m in res["per_joint"].values()])); V57.remove_baked(C); V57.remove_holders(C); continue
    dall = max(float(np.linalg.norm(pos[f] - posref[f], axis=1).max()) * 1e3 for f in RNG); dmid = max(float(np.linalg.norm(pos[f][mid] - posref[f][mid], axis=1).max()) * 1e3 for f in RNG)
    j0 = S.idx[sorted(plant)[0]]
    jump_end = float(np.linalg.norm(pos[21][j0] - pos[20][j0]) * 1e3); jump_before = float(np.linalg.norm(pos[20][j0] - pos[19][j0]) * 1e3); jump_anim = float(np.linalg.norm(pos0[21][j0] - pos0[20][j0]) * 1e3)
    jump_start = float(np.linalg.norm(pos[2][j0] - pos[1][j0]) * 1e3)
    # playback identity with the tool removed (holders stay: they are plain Blender data)
    ref = {f: pos[f].copy() for f in FR}; PW.unregister(); ob = R.ob
    for fc, ow in V57.all_fcurves(ob):
        if fc.data_path.startswith('["puppet_pin_'): ow.remove(fc)
    for k in [k for k in ob.keys() if k.startswith("puppet_pin") or k.startswith("_puppet_pins")]: del ob[k]
    R.rebind(); worst = 0.0
    for f in FR: at(f); worst = max(worst, float(np.abs(P_() - ref[f]).max()) * 1e3)
    PW.register(MAP if SCEN == "tube" else G["MAP"], os.environ.get("TEMP", OUT), mode="keep", solver="PUPPET"); C = PW.CORE; R = C.R; S = R.S; C.init_snap = INIT; G.update(C=C, R=R, S=S); R.rebind()
    C.load_pins(); rm_b = V57.remove_baked(C); rm_h = V57.remove_holders(C); at(1)
    c1 = curves(); extra = [k for k in set(c1) | set(pre) if c1.get(k) != pre.get(k)]
    case("%s%s" % (method, "" if not ramp else " ramp %d" % ramp), dict(used={jn: m for jn, (m, _) in res["per_joint"].items()}, messages=[m for _, m in res["per_joint"].values()], keys_written=n1 - n0, ms_total=ms, slide_in_range_max_mm=max(s[f] for f in RNG), slide_in_range_mean_mm=float(np.mean([s[f] for f in RNG])),
        in_between_max_diff_to_puppet_solve_all_joints_mm=dall, in_between_max_diff_mid_joints_mm=dmid, jump_at_range_end_mm=jump_end, jump_one_frame_before_end_mm=jump_before, jump_at_range_end_in_animation_alone_mm=jump_anim, jump_first_frame_of_range_mm=jump_start,
        playback_identity_max_diff_mm=worst, removed_keys=rm_b, removed_holders=rm_h, curves_differing_after_removal=len(extra), holder_objects_left=[o.name for o in bpy.data.objects if o.name.startswith("PuppetHold")]))
r5.dumpj("b_methods_%s.json" % SCEN, out)
