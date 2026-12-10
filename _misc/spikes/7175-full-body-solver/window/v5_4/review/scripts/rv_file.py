"""review test F: what the tool leaves in the file and in the session.
 stage "save": tool active (bones overlay off, other armatures hidden), pins placed, file saved as a copy -> out/saved_with_tool.blend
 stage "load": that copy opened in a fresh session without the tool: hidden state, the pins property; then with the tool (launcher flow), undo back to the loaded state: stale pins?
 stage "undo_hide": tool active, drag, tool left, Ctrl+Z: are the other armatures hidden again (and stay hidden)?
 stage "revert": File > Revert / open file: are the undo handler and the 0.2 s watcher still there; register twice
bforartists -b --factory-startup <copy.blend> --python rv_file.py -- <code dir> <rigify|plain> <out dir> <stage>"""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import bpy
import rv_common as RC

A = sys.argv[sys.argv.index("--") + 1:]
CODE, KIND, OUT, STAGE = A[0], A[1], A[2], A[3]
sys.path.insert(0, CODE)
import puppet_window as PW
os.makedirs(OUT, exist_ok=True); res = dict(stage=STAGE, kind=KIND)
TMP = os.environ.get("TEMP", OUT)


def spaces_info():
    out = []
    for w in bpy.context.window_manager.windows:
        for a in w.screen.areas:
            if a.type == 'VIEW_3D':
                for sp in a.spaces:
                    if sp.type == 'VIEW_3D': out.append(dict(screen=w.screen.name, show_bones=bool(sp.overlay.show_bones)))
    return out


def arm_hidden(): return {o.name: bool(o.hide_get()) for o in bpy.context.view_layer.objects if o.type == 'ARMATURE'}


res["windows_in_background"] = len(bpy.context.window_manager.windows); res["spaces_at_load"] = spaces_info(); res["armatures_hidden_at_load"] = arm_hidden()
mapname = "rigify__biped_light" if KIND == "rigify" else None

if STAGE in ("save", "undo_hide", "revert"):
    G = RC.init(CODE, KIND, OUT); C = G["C"]
    info = PW.register(G["MAP"], TMP, mode="keep", solver="PUPPET"); R = C.R; S = R.S; G["R"] = R; G["S"] = S; J = G["J"]
    if KIND == "rigify": R.reset_pose("fk"); R.vl.update()
    C.init_snap = C.snap_all(); C.save_pins(); bpy.ops.ed.undo_push(message="Puppet ready")
    TOOL = [True]; PW.puppet_tool_now = lambda: TOOL[0]
    res["register_info"] = info
    if STAGE == "save":
        PW.tool_sync(); res["after_tool_sync"] = dict(bones_hidden=C.bones_hidden, spaces=spaces_info(), armatures_hidden=arm_hidden(), objs_hidden=list(C.objs_hidden))
        C.toggle(J["foot_L"], "PIN_LOC"); C.toggle(J["foot_R"], "PIN_LOC"); C.toggle(J["hips"], "PIN_ROT"); C.toggle(J["neck"], "LOCK_JOINT")
        RC.drag(J["hand_R"], RC.vec("up", 0.15), n=8); bpy.ops.ed.undo_push(message="drag")
        prop = R.ob.get(PW.PINS_KEY); res["prop_name"] = PW.PINS_KEY; res["prop_type"] = type(prop).__name__; res["prop_bytes"] = len(prop or "")
        res["prop_in_object_custom_props"] = PW.PINS_KEY in R.ob.keys()
        fp = os.path.join(OUT, "saved_with_tool_%s.blend" % KIND); bpy.ops.wm.save_as_mainfile(filepath=fp, copy=True); res["saved"] = fp
        # 20 pins (a busy session): size of the property
        for jn in list(S.idx)[:20]:
            if jn not in C.pins: C.toggle(jn, "PIN_LOC")
        for jn in list(S.idx)[:20]:
            if not S.is_end[S.idx[jn]] and C.pins.get(jn, {}).get("rot") is None: C.toggle(jn, "PIN_ROT")
        res["prop_bytes_20_joints_loc_rot"] = len(R.ob.get(PW.PINS_KEY) or "")
    elif STAGE == "undo_hide":
        PW.tool_sync(); h1 = arm_hidden()
        RC.drag(J["hand_R"], RC.vec("up", 0.15), n=8); bpy.ops.ed.undo_push(message="drag A")
        RC.drag(J["hand_L"], RC.vec("up", 0.15), n=8); bpy.ops.ed.undo_push(message="drag B")
        TOOL[0] = False; PW.tool_sync(); h2 = arm_hidden(); sp2 = spaces_info()
        bpy.ops.ed.undo(); PW.tool_sync(); h3 = arm_hidden(); sp3 = spaces_info()
        TOOL[0] = True; PW.tool_sync(); TOOL[0] = False; PW.tool_sync(); h4 = arm_hidden()
        res.update(tool_active_hidden=h1, after_leaving_tool=h2, spaces_after_leaving=sp2, after_ctrl_z_with_move_tool=h3, spaces_after_ctrl_z=sp3, after_enter_and_leave_again=h4, core_bones_hidden_after_ctrl_z=C.bones_hidden)
    elif STAGE == "revert":
        res["before"] = dict(undo_handler=PW._after_undo in bpy.app.handlers.undo_post, redo_handler=PW._after_undo in bpy.app.handlers.redo_post, timer=bpy.app.timers.is_registered(PW._watch), core_ready=C.ready)
        C.toggle(J["foot_L"], "PIN_LOC"); bpy.ops.ed.undo_push(message="pin")
        bpy.ops.wm.revert_mainfile()
        res["after_revert"] = dict(undo_handler=PW._after_undo in bpy.app.handlers.undo_post, redo_handler=PW._after_undo in bpy.app.handlers.redo_post, depsgraph_handler=PW._depsgraph in bpy.app.handlers.depsgraph_update_post,
                                   timer=bpy.app.timers.is_registered(PW._watch), core_ready=C.ready, core_pins=list(C.pins), prop_on_object=bpy.data.objects[R.map["armature"]].get(PW.PINS_KEY))
        # the user keeps working after the revert: pin, drag, Ctrl+Z
        R.rebind()
        if KIND == "rigify": R.reset_pose("fk"); R.vl.update()
        C.pins = {}; C.save_pins(); bpy.ops.ed.undo_push(message="after revert")
        C.toggle(J["foot_L"], "PIN_LOC"); bpy.ops.ed.undo_push(message="pin")
        RC.drag(J["foot_L"], RC.vec("fwd", 0.15), n=8); bpy.ops.ed.undo_push(message="drag foot")
        pin_after_drag = R.to_world(C.pins[J["foot_L"]]["loc"]).copy()
        bpy.ops.ed.undo(); R.rebind(); P = RC.rigP_world()
        res["after_revert_then_drag_undo"] = dict(pin_vs_rig_mm=float(np.linalg.norm(R.to_world(C.pins[J["foot_L"]]["loc"]) - P[S.idx[J["foot_L"]]]) * 1e3) if J["foot_L"] in C.pins else None)
        o = RC.drag(J["hand_R"], RC.vec("up", 0.1), n=8)
        res["after_revert_then_drag_undo"]["foot_jump_next_drag_mm"] = float(np.linalg.norm(o["P_after"][S.idx[J["foot_L"]]] - o["P_before"][S.idx[J["foot_L"]]]) * 1e3)
        # register again (the user runs the launch script / the add-on again in the same session)
        try: PW.register(G["MAP"], TMP); res["register_again"] = "ok"
        except Exception as e: res["register_again"] = repr(e)
        res["handlers_after_register_again"] = dict(undo=sum(1 for f in bpy.app.handlers.undo_post if getattr(f, "__name__", "") == "_after_undo"), depsgraph=sum(1 for f in bpy.app.handlers.depsgraph_update_post if getattr(f, "__name__", "") == "_depsgraph"))
        try: PW.unregister(); res["unregister"] = "ok"
        except Exception as e: res["unregister"] = repr(e)
        res["after_unregister"] = dict(timer_still_registered=bpy.app.timers.is_registered(PW._watch), core_ready=C.ready)

elif STAGE == "load2":
    # in a window the first undo step is the file as loaded ("Original"); headless there is none, so push one by hand before the launcher flow (the same memfile content)
    bpy.ops.ed.undo_push(message="Original (as loaded)")
    G = RC.init(CODE, KIND, OUT); C = G["C"]
    PW.register(G["MAP"], TMP, mode="keep", solver="PUPPET"); R = C.R; S = R.S; G["R"] = R; G["S"] = S; J = G["J"]
    C.init_snap = C.snap_all(); bpy.ops.ed.undo_push(message="Puppet ready")
    res["pins_after_setup"] = list(C.pins)
    RC.drag(J["hand_L"], RC.vec("up", 0.1), n=8); bpy.ops.ed.undo_push(message="drag")
    steps = []
    for k in range(2):
        try: bpy.ops.ed.undo(); R.rebind()
        except Exception as e: steps.append(repr(e)); break
        P = RC.rigP_world()
        steps.append(dict(pins=sorted(C.pins), pin_vs_rig_mm={jn: round(float(np.linalg.norm(R.to_world(st["loc"]) - P[S.idx[jn]]) * 1e3), 2) for jn, st in C.pins.items() if st["loc"] is not None}))
    res["undo_steps"] = steps
    if C.pins:
        o = RC.drag(J["hand_R"], RC.vec("up", 0.1), n=8)
        res["next_drag_pinned_moved_mm"] = {jn: float(np.linalg.norm(o["P_after"][S.idx[jn]] - o["P_before"][S.idx[jn]]) * 1e3) for jn, st in C.pins.items() if st["loc"] is not None}

elif STAGE == "load":
    ob_name = "RIG BIPED Light" if KIND == "rigify" else [o.name for o in bpy.data.objects if o.type == 'ARMATURE'][0]
    ob = [o for o in bpy.data.objects if o.get(PW.PINS_KEY) is not None]
    res["objects_with_pins_property"] = [(o.name, len(o[PW.PINS_KEY])) for o in ob]
    res["pins_property_content"] = json.loads(ob[0][PW.PINS_KEY]) if ob else None
    res["mode_at_load"] = bpy.context.object.mode if bpy.context.object else None
    # the launcher flow on this file: register (setup starts with no pins), "Puppet ready" step, a drag, then Ctrl+Z all the way back
    G = RC.init(CODE, KIND, OUT); C = G["C"]
    PW.register(G["MAP"], TMP, mode="keep", solver="PUPPET"); R = C.R; S = R.S; G["R"] = R; G["S"] = S; J = G["J"]
    C.init_snap = C.snap_all(); bpy.ops.ed.undo_push(message="Puppet ready")
    res["pins_after_setup"] = list(C.pins)
    RC.drag(J["hand_L"], RC.vec("up", 0.1), n=8); bpy.ops.ed.undo_push(message="drag")
    steps = []
    for k in range(4):
        try: bpy.ops.ed.undo(); R.rebind()
        except Exception as e: steps.append(repr(e)); break
        P = RC.rigP_world()
        steps.append(dict(pins=sorted(C.pins), pin_vs_rig_mm={jn: round(float(np.linalg.norm(R.to_world(st["loc"]) - P[S.idx[jn]]) * 1e3), 2) for jn, st in C.pins.items() if st["loc"] is not None}))
    res["undo_steps"] = steps
    if C.pins:
        o = RC.drag(J["hand_R"], RC.vec("up", 0.1), n=8)
        res["next_drag_pinned_moved_mm"] = {jn: float(np.linalg.norm(o["P_after"][S.idx[jn]] - o["P_before"][S.idx[jn]]) * 1e3) for jn, st in C.pins.items() if st["loc"] is not None}
RC.dumpj("file_%s_%s.json" % (KIND, STAGE), res)
print(json.dumps(res, indent=1, default=str)[:5000])
bpy.ops.wm.quit_blender()
