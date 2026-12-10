"""v5.6 review: copy of the v5.5 review q5_launch.py, plus: a whole-object move (outside the tool) must re-plant the root pin at the next press; the overlay (ov.run, stand-ins) on this rig.
Q5: a variety launch.json, headless, on a COPY of its blend, the way launch_user.py calls window_setup.prepare (map, armature, label, notes, fk_start, default_pins):
blend + map load, prepare passes, default pins (also forced on, to test Core.apply_default_pins), notes in the sidebar box (all lines, 38 chars) and the overlay (first 6 + pointer),
one drag of the joint farthest from the root (root pinned), Ctrl+Z exact. Paths relative to the launch file are resolved like launch_user_window.ps1 does.
bforartists -b <copy of the blend> --python q5_launch.py -- <code dir> <launch.json> <out dir> <name>"""
import sys, os, json, traceback
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, bpy
A = sys.argv[sys.argv.index("--") + 1:]
CODE, LJ, OUT, NAME = A[0], A[1], A[2], A[3]
sys.path.insert(0, CODE); os.makedirs(OUT, exist_ok=True); TMP = os.environ.get("TEMP", OUT)
res = dict(name=NAME, launch=LJ, code=CODE)
try:
    L = json.load(open(LJ, encoding="utf-8")); base = os.path.dirname(os.path.abspath(LJ))
    for k in ("blend", "map"):
        v = L.get(k)
        if v and v != "auto" and not os.path.isabs(v): L[k] = os.path.join(base, v)
    res.update(keys=sorted(L), map=L.get("map"), armature=L.get("armature"), fk_start=L.get("fk_start", False), default_pins_key=L.get("default_pins", None))
    notes = L.get("notes", "") or ""; res["notes_chars"] = len(notes)
    import puppet_window as PW
    side = PW._wrap(notes, 38); over = PW._wrap(notes, 110)
    res["sidebar_lines"] = len(side); res["sidebar_chars_shown"] = sum(len(x) for x in side); res["sidebar_longest_line"] = max([len(x) for x in side] or [0]); res["sidebar_words_lost"] = len(notes.split()) - sum(len(x.split()) for x in side)
    res["overlay_lines_total"] = len(over); res["overlay_lines_shown"] = min(len(over), 6) + (1 if len(over) > 6 else 0)
    m = json.load(open(L["map"])) if L.get("map") not in (None, "", "auto") else None
    if m is not None: res["map_pins_default"] = (m.get("pins") or {}).get("default"); res["map_pins_parts"] = {k: v for k, v in ((m.get("pins") or {}).get("parts") or {}).items() if k in ((m.get("pins") or {}).get("default") or [])}
    res["armatures"] = [o.name for o in bpy.data.objects if o.type == 'ARMATURE']; res["libraries"] = [l.filepath for l in bpy.data.libraries]
    import window_setup as WS
    try:
        info = WS.prepare("custom", TMP, mode="keep", map_path=L.get("map"), armature=L.get("armature") or None, label=L.get("label", ""), notes=notes, first_fk="fk" if L.get("fk_start") else False, default_pins=bool(L.get("default_pins")))
        res["prepare"] = "ok (window_setup.prepare)"; res["prepare_info"] = info
    except Exception:
        res["prepare_tb"] = traceback.format_exc()[-700:]
        # headless has no 3D view: run the same steps prepare() runs except the view ones
        m2 = json.load(open(L["map"])); mp = L["map"]
        if L.get("armature") and m2.get("armature") != L["armature"]: m2["armature"] = L["armature"]; mp = os.path.join(TMP, "custom_map.json"); json.dump(m2, open(mp, "w"))
        arm = bpy.data.objects[m2["armature"]]; bpy.context.view_layer.objects.active = arm
        if arm.mode != 'POSE': bpy.ops.object.mode_set(mode='POSE')
        info = PW.register(mp, TMP, mode="keep", solver="PUPPET"); C = PW.CORE; C.label = L.get("label", ""); C.notes = notes
        if L.get("fk_start"): C.R.reset_pose("fk"); C.R.vl.update()
        C.init_snap = C.snap_all()
        if L.get("default_pins"): info["default_pins"] = C.apply_default_pins()
        bpy.ops.ed.undo_push(message="Puppet ready"); res["prepare"] = "ok (headless equivalent of prepare: no 3D view in -b)"; res["prepare_info"] = info
    C = PW.CORE; R = C.R; S = R.S
    res["joints"] = int(S.N); res["pins_at_start"] = sorted(C.pins); res["mode"] = R.ob.mode
    # default pins forced on (what "default_pins": true in the launch file gives)
    if not C.pins and (m or {}).get("pins", {}).get("default"):
        got = C.apply_default_pins(); res["default_pins_forced"] = got
        P = R.joint_world()[0]; res["default_pins_vs_rig_mm"] = max(float(np.linalg.norm(np.asarray(C.pins[jn]["loc"]) - P[S.idx[jn]]) / R.K * 1e3) for jn in got)
        C.pins = {}; C.save_pins()
    bpy.ops.ed.undo_push(message="ready")
    P = R.joint_world()[0]; far = int(np.argmax(np.linalg.norm(P - P[0], axis=1)))
    C.toggle(S.names[0], "PIN_LOC"); bpy.ops.ed.undo_push(message="pin root")
    p0 = R.to_world(P[far]).copy(); d = C.begin_drag(far); t0 = R.to_world(d.pose0.P[far]); dirv = R.up if abs(float(np.dot(R.up, (P[far] - P[0]) / max(np.linalg.norm(P[far] - P[0]), 1e-9)))) < 0.8 else R.fwd
    per = []
    for k in range(1, 13):
        d.move(t0 + dirv * 0.08 * k / 12); per.append(float(np.linalg.norm(R.to_world(R.joint_world()[0][far]) - p0) * 1e3))
    while d.pending: d.settle()
    fr = d.finish(False, bpy.context.scene.frame_current); C.end_drag(); bpy.ops.ed.undo_push(message="drag")
    R.rebind(); P1 = R.to_world(R.joint_world()[0])
    res["drag"] = dict(joint=S.names[far], direction="up" if dirv is R.up else "fwd", moved_mm=float(np.linalg.norm(P1[far] - p0) * 1e3), per_move_mm=[round(x, 1) for x in per], root_pinned_moved_mm=float(np.linalg.norm(P1[0] - R.to_world(P[0])) * 1e3), unfollowed=fr.get("unfollowed"))
    bpy.ops.ed.undo(); R.rebind(); P2 = R.to_world(R.joint_world()[0])
    res["undo"] = dict(pose_back_mm=float(np.linalg.norm(P2 - R.to_world(P), axis=1).max() * 1e3), pins_after_undo=sorted(C.pins))
    C.check_pins("after undo"); res["check_after_undo"] = dict(C.last_check)
    R.ob.location = tuple(np.array(R.ob.location) + np.array([0.1, 0.0, 0.0])); R.ob.update_tag(); R.vl.update(); bpy.ops.ed.undo_push(message="object moved")
    d = C.begin_drag(far); res["check_after_object_move"] = dict(C.last_check); R.rebind(); Pq = R.joint_world()[0]
    res["root_pin_vs_joint_after_press_mm"] = float(np.linalg.norm(np.asarray(C.pins[S.names[0]]["loc"]) - Pq[0]) / R.K * 1e3) if S.names[0] in C.pins else None
    Pb = R.to_world(R.joint_world()[0]); d.move(R.to_world(d.pose0.P[far]) + R.up * 0.02); R.rebind(); Pc = R.to_world(R.joint_world()[0])
    res["first_frame_root_mm"] = float(np.linalg.norm(Pc[0] - Pb[0]) * 1e3); d.cancel(); C.end_drag()
    import ov; res["overlay"] = ov.run(PW, R, NAME)
except Exception:
    res["error"] = traceback.format_exc()[-1500:]
json.dump(res, open(os.path.join(OUT, "launch_%s.json" % NAME), "w"), indent=1, default=str)
print(json.dumps(res, indent=1, default=str)[:4000])
bpy.ops.wm.quit_blender()
