"""v5.7 feature A acceptance (headless, emulated mouse rays). bforartists -b <rig> --python a_accept.py -- <code> <plain|rigify> <out dir> <tag>"""
import sys, os, json, math, time
sys.path.insert(0, (__import__("os").environ.get("PUPPET_WORK", ".") + "/window/v5_9/tests/v57"))
import numpy as np, bpy
import v57h as H
from r5 import G
import r5
A = sys.argv[sys.argv.index("--") + 1:]; KIND, OUT, TAG = A[1], A[2], A[3]
H.init(KIND, OUT, register=True)
C, R, S, J, CT, PW, V57 = G["C"], G["R"], G["S"], G["J"], G["CT"], G["PW"], G["V57"]
TOOL = [True]; PW.puppet_tool_now = lambda: TOOL[0]; PW._push_later = lambda msg: bpy.ops.ed.undo_push(message=msg)
vd = H.view_dir(); lat = np.cross(R.up, R.fwd); H_ = R.height_world
out = dict(kind=KIND, cases={})
def mm(a, b): return round(float(np.linalg.norm(np.asarray(a) - np.asarray(b)) * 1e3), 2)
def case(n, d): out["cases"][n] = d; print(TAG, n, json.dumps(r5.r2(d, 2), default=str), flush=True)
def fresh(pins=()):
    r5.reset("fk"); C.pins = {}; C.tracks = {}; C.mem = None
    for k in pins: C.toggle(J[k], "PIN_LOC")
    bpy.ops.ed.undo_push(message="fresh")
def idx(k): return S.idx[J[k]]
def chest_rel(P, D, k, ref="chest"): return D[idx(ref)].T @ (P[idx(k)] - P[idx(ref)])

# (1) picking: 40 random mesh points
rng = np.random.default_rng(7); sk = C.skin; sk.refresh(force=True); rows = []; ok = 0; nohit = 0; tot = 0
it = sk.items[0]; allv = [(k, v) for k, it_ in enumerate(sk.items) for v in range(len(it_["world"]))]
sel = rng.choice(len(allv), 400, replace=False); t_pick = []
for s_ in sel:
    if tot >= 40: break
    k, v = allv[s_]; it_ = sk.items[k]; p = it_["world"][v] + it_["nrm"][v] * 0.004
    if it_["nrm"][v] @ (-vd) < 0.2: continue                      # points the camera sees
    t0 = time.perf_counter(); h = H.pick_at(p, vd); t_pick.append((time.perf_counter() - t0) * 1e3)
    if h is None: nohit += 1; continue
    tot += 1
    ob = bpy.data.objects[it_["name"]]; me = ob.evaluated_get(bpy.context.evaluated_depsgraph_get()).data; vs = list(me.polygons[h["poly"]].vertices)
    truth = int(np.argmax(it_["Wj"][vs].mean(0)))                 # independent: plain mean of the polygon's vertex weights
    wmax = int(np.argmax(h["w"])); good = (h["joint"] == truth); ok += good
    rows.append(dict(vertex=int(v), picked=S.names[h["joint"]] if h["joint"] is not None else None, truth=S.names[truth], agree=bool(good), w_picked=round(float(h["w"][h["joint"]]) if h["joint"] is not None else 0, 3), w_truth=round(float(it_["Wj"][vs].mean(0)[truth]), 3)))
case("1 picking", dict(points=tot, agree=int(ok), no_hit=nohit, pick_ms_median=float(np.median(t_pick)), disagreements=[r for r in rows if not r["agree"]], rows=rows[:6]))

# (2) chest grab pulled sideways 150 mm, hips pinned (and with the feet pinned)
for label, pins in (("hips pinned", ["hips"]), ("feet pinned", ["foot_L", "foot_R"]), ("hips+feet pinned", ["hips", "foot_L", "foot_R"])):
    fresh(pins); pt = H.section_point(idx("chest"), vd)
    P0 = r5.rigP_world(); D0 = R.joint_world()[1].copy(); o = H.surface_drag(pt, lat * 0.15, vd, mode="auto", n=16)
    if "error" in o: case("2 chest %s" % label, o); continue
    P1, D1 = o["P_after"], o["D_after"]; ch = idx("chest")
    hr = {h: mm(chest_rel(P1, D1, h), chest_rel(P0, D0, h)) for h in ("hand_R", "hand_L")}
    held = {k: mm(P1[idx(k)], P0[idx(k)]) for k in pins}
    case("2 chest %s" % label, dict(kind=o["kind"], section=S.names[o["J"]], twist_deg_chest=round(H.twist_deg(ch, D0, D1), 1), rot_deg_chest=round(H.rot_deg(D0[ch], D1[ch]), 1),
          spine_twists=[round(H.twist_deg(idx(k), D0, D1), 1) for k in ("spine", "spine1", "chest")], hand_vs_chest_mm=hr, pinned_moved_mm=held, pops=H.pops(o["frames"], list(range(S.N))), step_ms_median=float(np.median(o["step_ms"])), step_ms_max=max(o["step_ms"]),
          target_angle_deg=o["angles"][-1]))

# (3) Ctrl twist
def twist_delta(J_, hit, deg, P, D):
    ax = D[J_] @ S.Q[J_][:, 1]; ax /= np.linalg.norm(ax); a = np.asarray(hit) - P[J_]; ap = a - (a @ ax) * ax; rho = max(np.linalg.norm(ap), V57.TWIST_RHO_MIN * H_)
    t = np.cross(ax, ap); t /= np.linalg.norm(t); p = t - (t @ vd) * vd; p /= np.linalg.norm(p); return p * (math.radians(deg) * rho / (p @ t))
def twist_case(name, k, deg_list, pins):
    for deg in deg_list:
        fresh(pins); j = idx(k); pt = H.section_point(j, vd, t_along=0.5)
        if pt is None: case("3 %s %+d" % (name, deg), dict(error="no skin point")); continue
        P0 = r5.rigP_world(); D0 = R.joint_world()[1].copy(); dl = twist_delta(j, pt, deg, P0, D0)
        o = H.surface_drag(pt, dl, vd, mode="twist", n=16)
        if "error" in o: case("3 %s %+d" % (name, deg), o); continue
        P1, D1 = o["P_after"], o["D_after"]
        case("3 %s %+d" % (name, deg), dict(section=S.names[o["J"]], asked_deg=deg, reached_twist_deg=round(H.twist_deg(j, D0, D1), 1), total_rot_deg=round(H.rot_deg(D0[j], D1[j]), 1),
              pin_slip_mm={p_: mm(P1[idx(p_)], P0[idx(p_)]) for p_ in pins}, pops=H.pops(o["frames"], list(range(S.N))), kind=o["kind"]))
twist_case("chest", "chest", (40, -40), ["hips"])
side = "L"
twist_case("forearm", "elbow_" + side, (60, -60), ["elbow_" + side, "hand_" + side])
twist_case("head", "head", (40, -40), ["hips"])

# (4) upper arm grab pulled down 200 mm vs the old child joint drag
for sd in ("R",):
    uj = idx("uarm_" + sd); ej = idx("elbow_" + sd); down = -R.up * 0.20
    fresh(["hips"]); P0 = r5.rigP_world(); D0 = R.joint_world()[1].copy(); pt = H.section_point(uj, vd, t_along=0.5)
    o = H.surface_drag(pt, down, vd, mode="auto", n=16); P1, D1 = o["P_after"], o["D_after"]
    new = dict(kind=o["kind"], shoulder_rot_deg=round(H.rot_deg(D0[uj], D1[uj]), 1), elbow_moved_mm=mm(P1[ej], P0[ej]), elbow_target_down_mm=200, hand_moved_mm=mm(P1[idx("hand_" + sd)], P0[idx("hand_" + sd)]), pops=H.pops(o["frames"], list(range(S.N))), step_ms_median=float(np.median(o["step_ms"])))
    fresh(["hips"]); P0 = r5.rigP_world(); D0 = R.joint_world()[1].copy(); o2 = r5.drag(J["elbow_" + sd], down, n=16); P1, D1 = o2["P_after"], R.joint_world()[1].copy()
    old = dict(shoulder_rot_deg=round(H.rot_deg(D0[uj], D1[uj]), 1), elbow_moved_mm=mm(P1[ej], P0[ej]), hand_moved_mm=mm(P1[idx("hand_" + sd)], P0[idx("hand_" + sd)]), step_ms_median=float(np.median(o2["step_ms"])))
    case("4 upper arm %s" % sd, dict(skin_drag=new, old_child_joint_drag=old))

# (5) do no harm
sc = bpy.context.scene; sc.tool_settings.use_keyframe_insert_auto = True
fresh(["hips"]); pt = H.section_point(idx("chest"), vd); ch0 = r5.channels(); k0 = R.count_keys(); P0 = r5.rigP_world()
o = H.surface_drag(pt, np.zeros(3), vd, mode="auto", n=3, autokey=True)
case("5a press without moving", dict(channels_changed_max=float(np.abs(r5.channels() - ch0).max()), keys_added=R.count_keys() - k0, joints_moved_mm=float(np.linalg.norm(r5.rigP_world() - P0, axis=1).max() * 1e3)))
for mode in ("auto", "twist", "trackball"):
    fresh(["hips"]); ch0 = r5.channels(); P0 = r5.rigP_world(); pins0 = r5.pins_snapshot()
    o = H.surface_drag(pt, lat * 0.12, vd, mode=mode, n=10, cancel=True); R.rebind()
    case("5b Esc %s" % mode, dict(channels_diff_max=float(np.abs(r5.channels() - ch0).max()), joints_moved_mm=float(np.linalg.norm(r5.rigP_world() - P0, axis=1).max() * 1e3), pins_ok=r5.pins_diff(pins0, r5.pins_snapshot())))
sc.tool_settings.use_keyframe_insert_auto = False
fresh(["hips"]); bpy.ops.ed.undo_push(message="before"); ch0 = r5.channels(); pins0 = r5.pins_snapshot()
o = H.surface_drag(pt, lat * 0.12, vd, mode="auto", n=10); bpy.ops.ed.undo_push(message="skin drag"); ch1 = r5.channels()
bpy.ops.ed.undo(); R.rebind(); C.R.rebind()
case("5c undo", dict(changed_by_drag=float(np.abs(ch1 - ch0).max()), channels_diff_after_undo=float(np.abs(r5.channels() - ch0).max()), pins_ok=r5.pins_diff(pins0, r5.pins_snapshot())))
r5.dumpj("a_accept_%s.json" % KIND, out)
