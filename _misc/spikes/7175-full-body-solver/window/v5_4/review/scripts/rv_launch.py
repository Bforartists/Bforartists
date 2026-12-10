"""review test G: a launch.json of the generic launcher, headless, on a COPY of its blend: does the blend load, does the map load, does window_setup.prepare("custom", ...) build the Rig,
does one drag / pin / undo work. Paths in the launch file are resolved like launch_user_window.ps1 does (relative to the launch file).
bforartists -b --factory-startup <copy of the launch file's blend> --python rv_launch.py -- <code dir> <launch.json> <out dir> <name>"""
import sys, os, json, traceback
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import bpy

A = sys.argv[sys.argv.index("--") + 1:]
CODE, LJ, OUT, NAME = A[0], A[1], A[2], A[3]
sys.path.insert(0, CODE)
os.makedirs(OUT, exist_ok=True); TMP = os.environ.get("TEMP", OUT)
res = dict(name=NAME, launch=LJ, blend_open=bpy.data.filepath)
try:
    L = json.load(open(LJ, encoding="utf-8")); base = os.path.dirname(os.path.abspath(LJ))
    for k in ("blend", "map"):
        v = L.get(k)
        if v and v != "auto" and not os.path.isabs(v): L[k] = os.path.join(base, v)
    res["keys"] = sorted(L); res["map"] = L.get("map"); res["armature"] = L.get("armature"); res["fk_start"] = L.get("fk_start", False)
    notes = L.get("notes", "") or ""; res["notes_chars"] = len(notes)
    import puppet_window as PW
    wrapped = PW._wrap(notes, 110); full = []
    for para in notes.splitlines():
        line = ""
        for w in para.split():
            if line and len(line) + 1 + len(w) > 110: full.append(line); line = w
            else: line = (line + " " + w).strip()
        if line: full.append(line)
    res["notes_lines_total"] = len(full); res["notes_lines_shown"] = len(wrapped); res["notes_chars_shown"] = sum(len(x) + 1 for x in wrapped)
    res["notes_cut_after"] = (" ".join(wrapped))[-80:] if len(full) > len(wrapped) else None
    # what the copied blend needs from outside (relative paths break in the session copy)
    res["libraries"] = [(l.name, l.filepath) for l in bpy.data.libraries]
    res["images_relative"] = [(i.name, i.filepath) for i in bpy.data.images if i.filepath.startswith("//") and i.source == 'FILE']
    res["texts_registering"] = [t.name for t in bpy.data.texts if t.use_module]
    res["armatures"] = [o.name for o in bpy.data.objects if o.type == 'ARMATURE']
    m = json.load(open(L["map"])) if L.get("map") not in (None, "", "auto") else None
    if m is not None: res["map_format"] = m.get("format"); res["map_armature"] = m.get("armature"); res["map_pins_default"] = (m.get("pins") or {}).get("default")
    an = L.get("armature") or (m or {}).get("armature"); res["armature_found"] = (an in bpy.data.objects) if an else "auto (first armature)"
    import window_setup as WS
    try:
        info = WS.prepare("custom", TMP, mode="keep", map_path=L.get("map"), armature=L.get("armature") or None, label=L.get("label", ""), notes=notes, first_fk="fk" if L.get("fk_start") else False)
        res["prepare"] = "ok"; res["prepare_info"] = info
    except Exception:
        res["prepare"] = traceback.format_exc()[-600:]
        if not PW.CORE.ready: PW.register(L["map"], TMP)
    C = PW.CORE; R = C.R; S = R.S
    res["joints"] = int(S.N); res["pins_at_start"] = sorted(C.pins); res["mode"] = R.ob.mode
    # one drag of the joint farthest from the root, pin the root first, then undo
    P = R.joint_world()[0]; far = int(np.argmax(np.linalg.norm(P - P[0], axis=1)))
    C.toggle(S.names[0], "PIN_LOC"); bpy.ops.ed.undo_push(message="pin root")
    p0 = R.to_world(P[far]).copy(); d = C.begin_drag(far); t0 = R.to_world(d.pose0.P[far])
    for k in range(1, 13): d.move(t0 + R.up * 0.08 * k / 12)
    while d.pending: d.settle()
    fr = d.finish(False, bpy.context.scene.frame_current); C.end_drag(); bpy.ops.ed.undo_push(message="drag")
    R.rebind(); P1 = R.to_world(R.joint_world()[0])
    res["drag"] = dict(joint=S.names[far], moved_mm=float(np.linalg.norm(P1[far] - p0) * 1e3), root_pinned_moved_mm=float(np.linalg.norm(P1[0] - R.to_world(P[0])) * 1e3), unfollowed=fr.get("unfollowed"))
    bpy.ops.ed.undo(); R.rebind()
    P2 = R.to_world(R.joint_world()[0]); res["undo"] = dict(pose_back_mm=float(np.linalg.norm(P2 - R.to_world(P), axis=1).max() * 1e3), pins_after_undo=sorted(C.pins))
except Exception:
    res["error"] = traceback.format_exc()[-1500:]
json.dump(res, open(os.path.join(OUT, "launch_%s.json" % NAME), "w"), indent=1, default=str)
print(json.dumps(res, indent=1, default=str))
bpy.ops.wm.quit_blender()
