"""V58 acceptance on a launch file (variety rig): prepare, joint drag, skin drag (grab), Alt twist, undo, one ranged pin held (holder + end keys or bake, as the rig allows), removed. -- <code> <launch.json> <out> <name>"""
import sys, os, json, math, traceback
sys.path.insert(0, (__import__("os").environ.get("PUPPET_WORK", ".") + "/window/v5_9/tests/v57")); sys.path.insert(0, (__import__("os").environ.get("PUPPET_WORK", ".") + "/window/v5_9/tests/rv")); sys.path.insert(0, (__import__("os").environ.get("PUPPET_WORK", ".") + "/window/v5_9/tests/scripts"))
import numpy as np, bpy
A = sys.argv[sys.argv.index("--") + 1:]; CODE, LJ, OUT, NAME = A[:4]; sys.path.insert(0, CODE); os.makedirs(OUT, exist_ok=True); TMP = os.environ.get("TEMP", OUT)
import puppet as pp, puppet_window as PW, puppet_v57 as V57, automap
import r5, v57h as H
from r5 import G
L = json.load(open(LJ, encoding="utf-8")); res = dict(name=NAME, steps={})
def step(n, f):
    try: res["steps"][n] = f()
    except Exception: res["steps"][n] = dict(error=traceback.format_exc()[-900:])
    print(NAME, n, json.dumps(res["steps"][n], default=str)[:600], flush=True)
arm = bpy.data.objects[L["armature"]]
if L.get("map", "auto") in ("auto", "", None):
    meshes = [o.name for o in bpy.data.objects if o.type == 'MESH' and any(md.type == 'ARMATURE' and md.object == arm for md in o.modifiers)]; m = automap.auto_map(arm, meshes); MAP = os.path.join(TMP, "auto_map.json"); json.dump(m, open(MAP, "w"))
else: MAP = L["map"]
PW.register(MAP, TMP, mode="keep", solver="PUPPET", use_tool=False); C = PW.CORE; R = C.R; S = R.S
PW.puppet_tool_now = lambda: True; PW._push_later = lambda msg: bpy.ops.ed.undo_push(message=msg)
if L.get("fk_start"): R.reset_pose("fk"); R.vl.update()
if L.get("default_pins"): C.apply_default_pins()
C.init_snap = C.snap_all(); C.save_pins()
G.update(pp=pp, PW=PW, C=C, R=R, S=S, J={}, CT={}, KIND="custom", OUT=OUT, MAP=MAP, CODE=CODE, Mo=np.array(R.ob.matrix_world)[:3, :3], V57=V57)
lat = np.cross(R.up, R.fwd); vd = H.view_dir(); SC = lambda: bpy.context.scene
root = S.names[0]; far = max(range(1, S.N), key=lambda j: float(np.linalg.norm(r5.rigP_world()[j] - r5.rigP_world()[0])))
def reset():
    C.restore_all(C.init_snap); C.pins = {}; C.tracks = {}; C.holds = {}; C.mem = None; R.clear_animation(); R.rebind(); SC().frame_set(1); C.save_pins()
def s1():
    C.toggle(root, "PIN_LOC"); bpy.ops.ed.undo_push(message="before"); ch0 = r5.channels().copy(); o = r5.drag(S.names[far], lat * 0.15, n=10); P1 = o["P_after"]
    bpy.ops.ed.undo_push(message="drag"); bpy.ops.ed.undo(); R.rebind()
    return dict(joint=S.names[far], moved_mm=round(float(np.linalg.norm(P1[far] - o["P_before"][far])) * 1e3, 1), first_step_mm=round(float(o["first_step_mm"][far]), 2), root_slip_mm=round(float(np.linalg.norm(P1[0] - o["P_before"][0])) * 1e3, 2), channels_after_undo_diff=round(float(np.abs(r5.channels() - ch0).max()), 6) if r5.channels().shape == ch0.shape else None)
step("joint_drag_undo", s1)
def s2():
    reset(); C.toggle(root, "PIN_LOC"); out = {}
    kids = {j: [c for c in range(S.N) if S.parent[c] == j] for j in range(S.N)}; cand = [j for j in range(1, S.N) if len(kids[j]) >= 1 and V57.main_child(S, j) is not None]
    sk = C.skin; sk.refresh(force=True); cnt = np.zeros(S.N)
    for it in sk.items:
        if it.get("skip", True): continue
        am = it["Wj"].argmax(1); mx = it["Wj"].max(1); cnt += np.bincount(am[mx > 0.05], minlength=S.N)[:S.N]
    cand = sorted([j for j in cand if cnt[j] >= 15], key=lambda j: -cnt[j])[:3]
    for J in cand:
        pt = H.section_point(J, vd)
        if pt is None: out[S.names[J]] = "no skin point seen"; continue
        for mode in ("auto", "twist", "trackball"):
            reset(); C.toggle(root, "PIN_LOC"); P0 = r5.rigP_world(); o = H.surface_drag(pt, lat * 0.08, vd, mode=mode, n=12)
            if "error" in o: out["%s %s" % (S.names[J], mode)] = o["error"]; continue
            out["%s %s" % (S.names[J], mode)] = dict(kind=o["kind"], turned_deg=round(float(o["angles"][-1]), 1), pops=H.pops(o["frames"], list(range(S.N))), root_moved_mm=round(float(np.linalg.norm(o["P_after"][0] - P0[0])) * 1e3, 2), max_joint_moved_mm=round(float(np.linalg.norm(o["P_after"] - P0, axis=1).max()) * 1e3, 1))
        break
    # press without moving writes nothing
    return out
step("skin_drag_modes", s2)
def s3():
    reset(); pj = None
    for ln, lm in R.limbs.items():
        if len(lm["joints"]) >= 2: pj = lm["joints"][-1]; break
    if pj is None: pj = S.names[far]
    out = dict(pinned=pj); SC().tool_settings.use_keyframe_insert_auto = True
    SC().frame_set(1); o = r5.drag(root, lat * 0.004, n=3, autokey=True); SC().frame_set(24); o = r5.drag(root, lat * 0.25, n=8, autokey=True); SC().frame_set(1)
    C.mem = None; R.rebind(); a, b = 6, 16
    pre = {k: [(round(kp.co.x, 3), round(kp.co.y, 5)) for kp in fc.keyframe_points] for fc, _ in V57.rig_fcurves(C) for k in ["%s|%d" % (fc.data_path, fc.array_index)]}
    SC().frame_set(a); C.toggle(pj, "PIN_LOC"); SC().frame_set(b + 1); C.toggle(pj, "PIN_LOC"); SC().tool_settings.use_keyframe_insert_auto = False; SC().frame_set(1)
    if pj not in C.tracks: out["error"] = "no range"; return out
    pl = R.to_world(C.tracks[pj][0]["loc"]); j = S.idx[pj]; FRm = list(range(1, 31))
    def ser(): return {f: (SC().frame_set(f), r5.rigP_world())[1] for f in FRm}
    anim = ser(); out["slide_before_mm"] = round(max(float(np.linalg.norm(anim[f][j] - pl)) for f in range(a, b + 1)) * 1e3, 1)
    C.refresh_offers(); info = C.offers[pj]["info"]; out["offer"] = dict(kind=info["kind"], blocked=info["blocked"], word=info["word"], auto_held=C.holds.get(pj, {}).get("method"))
    if pj not in C.holds: C.holds[pj] = dict(method="HOLDER" if info["blocked"] is None else "BAKE", sig=None, blend=0)
    rep = V57.apply_all(C, 4, 1); out["method_used"] = rep["per"][pj][0] if pj in rep["per"] else None; out["message"] = rep["per"].get(pj, ("", ""))[1][:160]
    held = ser(); out["slide_after_mm"] = round(max(float(np.linalg.norm(held[f][j] - pl)) for f in range(a, b + 1)) * 1e3, 2)
    out["outside_range_pm4_change_mm"] = round(max(float(np.linalg.norm(held[f] - anim[f], axis=1).max()) for f in FRm if f < a - 4 or f > b + 4) * 1e3, 2)
    st = {f: float(np.linalg.norm(held[f][j] - held[f - 1][j])) * 1e3 for f in FRm[1:]}; an = {f: float(np.linalg.norm(anim[f][j] - anim[f - 1][j])) * 1e3 for f in FRm[1:]}
    out["end_steps_mm"] = [round(st[f], 1) for f in range(b, b + 7)]; out["anim_end_steps_mm"] = [round(an[f], 1) for f in range(b, b + 7)]
    rep2 = V57.apply_all(C, 4, 1) if False else None
    out['per_after_apply'] = {k: v for k, v in rep['per'].items()}; C.holds.pop(pj, None); V57.apply_all(C, 4, 1)
    post = {k: [(round(kp.co.x, 3), round(kp.co.y, 5)) for kp in fc.keyframe_points] for fc, _ in V57.rig_fcurves(C) for k in ["%s|%d" % (fc.data_path, fc.array_index)]}
    out["curves_differing_after_remove"] = sum(1 for k in set(pre) | set(post) if pre.get(k) != post.get(k)); out["differing"] = [(k, pre.get(k), post.get(k)) for k in sorted(set(pre) | set(post)) if pre.get(k) != post.get(k)][:3]; out["holder_objects_left"] = sum(1 for o_ in bpy.data.objects if o_.name.startswith("PuppetHold"))
    return out
step("ranged_pin_hold_remove", s3)
json.dump(res, open(os.path.join(OUT, "t8_launch_%s.json" % NAME), "w"), indent=1, default=str); print("DONE", NAME)
