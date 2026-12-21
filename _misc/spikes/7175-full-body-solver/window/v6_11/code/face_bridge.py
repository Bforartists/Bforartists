"""face_bridge.py - v6.8: starts Face Grab inside the Puppet Pose window and tells it what it may touch.
Invariants: the face never writes a control the body map names; the body never sees an event the face took; with no face found the window works exactly as v6.7."""
import bpy, json, os
import face_grab as fg, hand_bend as hb, puppet_window as PW
import look   # V611 (B): shared drawing code of slice B
import numpy as np
from mathutils import Vector

def start(core, pw, map_path):
    os.environ["FG_FILE"] = "1"   # measure from the head bone up
    sc_ = bpy.context.scene; KEEP = dict(scene=sc_.name, simplify=sc_.render.use_simplify, sub=sc_.render.simplify_subdivision, gpu_sub=bpy.context.preferences.system.use_gpu_subdivision)   # V611 (R-S13): what the user had, put back when the tool ends
    import safe_exit; safe_exit.record_scene(sc_, KEEP["simplify"], KEEP["sub"])   # V611 (R2-S2): the user's Simplify values are also written ON THE SCENE (survives autosave / crash / undo, see safe_exit.py)
    sc_.render.use_simplify = True; sc_.render.simplify_subdivision = 0   # V611 (R2-S2): the use_gpu_subdivision PREFERENCE is no longer written (it marked the user's preferences dirty; Auto-Save Preferences would store it for good). Cost: none found, see the report: the Simplify limit 0 alone gives the point reader the unsubdivided mesh. v6.10: the tool reads the skin point by point: with Subdivision on, a realistic body took 110 s to measure and Bend found no weights. Prototype limit: the view shows the unsubdivided mesh
    names = {b.name for b in core.R.arm.pose.bones} if hasattr(core.R, "arm") else {b.name for b in bpy.context.object.pose.bones}
    found = set()
    def walk(x):
        if isinstance(x, dict):
            for k, v in x.items(): walk(k); walk(v)
        elif isinstance(x, (list, tuple)):
            for v in x: walk(v)
        elif isinstance(x, str) and x in names: found.add(x)
    walk(json.load(open(map_path)))
    found -= set(json.load(open(map_path)).get("_finger_controls", ()))   # V611 (A3): the finger controls named only by the added finger joints stay scannable: with puppet_hands = CONTROLS the direct grab still moves them (with PUPPET, face_grab.candidates_at leaves them to the solver)
    def clear_hover():
        if core.hover or core.hover_sec is not None: core.hover = None; core.hover_sec = None
    def mode(m): bpy.context.window_manager.puppet_w5.rotate_section = m == 'ROTATE'   # one Rotate button for face and body
    def joint_here(): return core.hover or (core.R.S.names[core.hover_sec] if core.hover_sec is not None else None)
    def joint_at(context, event):   # with Alt or Ctrl held the body tool does not follow the mouse: ask the skin directly
        jn = joint_here()
        if jn: return jn
        try: hit = core.skin_hit(context.region, context.region_data, event.mouse_region_x, event.mouse_region_y)
        except Exception: hit = None
        return core.R.S.names[hit["joint"]] if hit and hit.get("joint") is not None else None
    def after(dr, commit):
        if getattr(dr, "body", False): core.mem = None; core.dirty = True; core.recapture_pins(); (core.say(dr.note) if getattr(dr, 'note', '') else None)   # V611 (SC-4): the note stays as the status text after the release   # the limb changed length: the body tool reads the rig again
    def orphans(op):
        """Skin the body map gives to no joint, by the joint it hangs on: {'head': mask, 'hand_L': mask, ...}. From the measured influence, no names for the face."""
        S = op.S; sc = op.sc; N = len(op.P); out = {}; fin = np.array([bool(hb.FINGER.search(n)) for n in sc.names], dtype=bool); J = core.R.map["joints"]; rig = bpy.data.objects[S["rig"]]
        if len(sc.names) and (~fin).any() and "head" in J: wh = sc.W[~fin].max(axis=0); out["head"] = np.where(wh >= fg.PICK_MIN_BROAD, wh, 0.0).astype(np.float32)   # V611 (B3): smooth weights, not a yes / no mask (same reach: below PICK_MIN_BROAD nothing)
        hands = [j for j in J if j.startswith("hand_") and "end" not in j and J[j].get("bone") in rig.pose.bones]
        if fin.any() and hands:
            wf = sc.W[fin].max(axis=0); wf = np.where(wf >= fg.PICK_MIN_BROAD, wf, 0.0); M = np.array(rig.matrix_world); hp = np.array([M[:3, :3] @ np.array(rig.pose.bones[J[j]["bone"]].matrix.translation) + M[:3, 3] for j in hands])
            near = np.argmin(np.linalg.norm(op.P[:, None, :] - hp[None], axis=2), axis=1)
            for i, j in enumerate(hands): out[j] = np.maximum(np.where(near == i, wf, 0.0), look.hand_weights(op, rig, J[j]["bone"], hp, i, hb.FINGER)).astype(np.float32)   # V611 (B3): the finger controls' reach joined with the skin weights of the hand bone and everything below it: the whole hand and all fingers are one smooth patch (it was patchy where no finger control reaches)
        return out
    extra = {n for n in names if hb.FINGER.search(n) and n not in found}   # finger and palm controls, measured together with the face
    wm = bpy.context.window_manager
    def multi(op, context, event):
        S = op.S; mode = context.window_manager.facegrab_mode
        if mode == 'BEND': bt = S.get("bend"); return (lambda n: hb.bend_drag(op, bt, n)) if bt else None
        if mode == 'SCALE' and (S.get("choice") is None or context.window_manager.facegrab_body):   # on the body: the limb's own control
            jn = joint_at(context, event); ctl = core.R.map["fk"].get(jn, {}).get("control") if jn else None
            return (lambda n: hb.ScaleDrag(op, n, ctl, jn)) if ctl and ctl in bpy.data.objects[S["rig"]].pose.bones else None
        if mode != 'MOVE' or op.v is None or S.get("choice") is None or S.get("level") is not None: return None   # a held level = exactly that one finger control
        return (lambda n: hb.finger_drag(op, n)) if hb.FINGER.search(op.sc.names[S["choice"]]) else None
    def first(op, context, event):
        S = op.S; wm = context.window_manager; face = S["cands"] and S["cands"][S.get("ci_pos", 0)] != fg.BODY and not wm.facegrab_body
        import v611_gestures as G_   # V611 (H1, H2): the gesture table; a gesture the active keymap uses for navigation is not the tool's (navigation wins): the event goes on
        g_ = G_.gesture_of_event(event) if event.type in {'LEFTMOUSE', 'RIGHTMOUSE'} and event.value == 'PRESS' else None
        if g_ in {"rotate", "twist", "scale", "bend", "smooth"} and not G_.is_live(g_): return {'PASS_THROUGH'}
        if event.type == 'RIGHTMOUSE' and event.value == 'PRESS' and event.alt != event.ctrl and not event.shift:   # V611 (H1): Ctrl + right button = scale, Alt + right button = bend (was the other way round), for this drag only
            base = S.get("held") or S.get("held_t") or wm.facegrab_mode; S["held"] = None; S["held_t"] = None; wm.facegrab_mode = 'SCALE' if event.ctrl else 'BEND'
            if S.get("stale"): bpy.context.view_layer.update(); op.P = op.world.read(); S["stale"] = False
            op.v = op.pick_vertex(context, (event.mouse_region_x, event.mouse_region_y))
            if event.alt: S["bend"] = hb.bend_target(op, op.v) if op.v is not None else None
            op.start_drag(context, event)
            if op.dr: S["rmb"] = base
            else: wm.facegrab_mode = base; core.say("nothing to %s here" % ("scale" if event.ctrl else "bend"))
            op.redraw_headers(); return {'RUNNING_MODAL'}
        if event.type == 'LEFTMOUSE' and event.value == 'PRESS' and ((event.shift and not event.ctrl and not event.alt) or wm.facegrab_mode == 'SMOOTH'):   # V611 (C3): Shift held BEFORE the press (or the Smooth mode button) = the Smooth brush; Shift pressed during a drag stays Fine
            import c_input; return c_input.smooth_start(op, context, event, core)
        if event.type == 'BACK_SPACE' and event.value == 'PRESS' and not face:   # V611 (C2): Backspace over a bent bendy bone straightens it in ANY mode, with a plain hover (it needed Bend mode before); a straight one falls through to the joint reset below
            if hb.reset_bend_at(op, context, event, core): return {'RUNNING_MODAL'}   # V611 (BB5/F1): straighten the whole bent chain (curve props and tweak / handle controls Bend wrote), one undo step; False = nothing bent here, the joint reset below follows
        if wm.facegrab_mode == 'SCALE' and not face and event.type == 'LEFTMOUSE' and event.value == 'PRESS':   # Scale mode on the body scales the limb, it does not pull
            op.start_drag(context, event)
            if not op.dr: core.say("this part cannot be scaled (no control, or the rig locks its scale)"); context.area.tag_redraw()
            return {'RUNNING_MODAL'}   # never a pull in Scale mode
        if event.type == 'BACK_SPACE' and event.value == 'PRESS' and wm.facegrab_mode == 'BEND' and S.get("bend"): reset_bend(op, context); return {'RUNNING_MODAL'}
        if event.type == 'BACK_SPACE' and event.value == 'PRESS' and not face: reset_joint(op, context); return {'RUNNING_MODAL'}
        if wm.facegrab_body:   # Full Body button: the body tool gets everything, from any skin
            if event.type in {'PAGE_DOWN', 'HOME'} and event.value == 'PRESS':   # V611 (R-B1): the keyboard way out: Page Down = one level below the top, Home = the automatic level
                if event.type == 'PAGE_DOWN': op.leave_full_body(context, event)
                else: wm.facegrab_body = False; op.show_slider()
                return {'RUNNING_MODAL'}
            if event.type in {'WHEELUPMOUSE', 'WHEELDOWNMOUSE'} and event.ctrl and not event.alt:   # V611 (P1): Ctrl + wheel down leaves Full Body (one level below the top); up stays (already at the top). It was passed through before, so the wheel could never leave it
                if event.type == 'WHEELDOWNMOUSE': op.leave_full_body(context, event)
                return {'RUNNING_MODAL'}
            if S["cands"]: S["cands"] = []; op.v = None; op.set_choice(context, 0); context.area.tag_redraw()
            if event.type == 'MOUSEMOVE':   # face and fingers light up as the joint they hang on, so they can be pulled and pinned like any other part
                if S.get("stale"): bpy.context.view_layer.update(); op.P = op.world.read(); S["stale"] = False; S["orph"] = None
                if S.get("orph") is None: S["orph"] = orphans(op)
                v = op.pick_vertex(context, (event.mouse_region_x, event.mouse_region_y)); who = next((j for j, m in S["orph"].items() if v is not None and m[v] > (0.5 if j.startswith("hand_") else 0.0)), None)   # V611 (R-S15): the hand patch is DRAWN with its smooth weight but only CLAIMS skin where the hand weighs more than half (a trace of hand weight on the forearm no longer grabs the hand)
                if who != S.get("orphan"):
                    S["orphan"] = who; op.ov.label = ""; op.ov.set_area(op.P, op.world.tris, S["orph"][who] * 0.85 if who else None, tuple(fg.C_HIGH), key=("orphan", who)); context.area.tag_redraw()
                return {'PASS_THROUGH'}
            if event.type in {'LEFTMOUSE', 'RIGHTMOUSE'} and event.value == 'PRESS': S["press_orphan"] = S.get("orphan") if not S.get("stale") else None; op.ov.set_area(op.P, op.world.tris, None); S["orphan"] = None; S["stale"] = True   # V611 (R2-B2): the press cleared the hover's orphan BEFORE the drag operator asked core.pick, so a press on lip or chin skin fell through to the nearest dot (neck, collarbone). The orphan the hover showed (the head patch the user sees) is kept for this one press in S["press_orphan"] and used by the pick wrapper below; it is dropped at the release
            elif event.type != 'TIMER': S["stale"] = S.get("stale") or event.value == 'RELEASE'; S["press_orphan"] = None if event.value == 'RELEASE' else S.get("press_orphan")   # V611 (R2-B2): the press is over
            return {'PASS_THROUGH'}
        if S.get("orphan"): S["orphan"] = None
        S["press_orphan"] = None   # V611 (R2-B2): not Full Body any more: no press keeps a patch from it
        if wm.facegrab_mode != 'BEND':
            if S.get("bend"): S["bend"] = None; op.v = None
            return None
        if event.type == 'MOUSEMOVE':
            if S.get("stale"): bpy.context.view_layer.update(); op.P = op.world.read(); S["stale"] = False
            v = op.pick_vertex(context, (event.mouse_region_x, event.mouse_region_y)); clear_hover()
            if v != op.v or not S.get("bend"):
                op.v = v; bt = hb.bend_target(op, v) if v is not None else None; S["bend"] = bt; S["cands"] = []; S["choice"] = None; op.ov.shape = None
                op.ov.label = (getattr(bt, "label", None) or "%s   %s" % (bt[0], "start" if bt[1] < 0.35 else "end" if bt[1] > 0.65 else "middle")) if bt else ""; # V611 (BB6/F1): the label names the chain and its part, an elbow grab reads "elbow"
                op.ov.label_col = (1.0, 0.8, 0.45)
                look.bend_look(op, bt, key=(bt[0], op.ov.label) if bt else None)   # V611 (B4): whole bone orange, the part a drag changes blue on top
            op.ov.label_xy = (event.mouse_region_x, event.mouse_region_y); context.area.tag_redraw(); return {'RUNNING_MODAL'}
        if event.type == 'LEFTMOUSE' and event.value == 'PRESS': return None if S.get("bend") and op.start_drag(context, event) is False else {'RUNNING_MODAL'}
        S["stale"] = True if event.type not in {'TIMER', 'LEFTMOUSE'} else S.get("stale"); return {'PASS_THROUGH'}
    def keyed(context, pb, paths):
        if context.scene.tool_settings.use_keyframe_insert_auto:
            for p in paths: pb.keyframe_insert(p, frame=context.scene.frame_current, group=pb.name)
    def reset_bend(op, context):
        pb = bpy.data.objects[op.S["rig"]].pose.bones[op.S["bend"][0]]
        pre_ = {p: getattr(pb, p) for p in hb.BB}   # V611 (K1): the values before the reset, held from the first frame when the property was never keyed
        for p in hb.BB: setattr(pb, p, 0.0)
        if context.scene.tool_settings.use_keyframe_insert_auto:
            import v611_keys as VK; kb_ = VK.KeyBatch(pb.id_data)
            for p in hb.BB: kb_.key(pb, p, context.scene.frame_current, pre_[p], group=pb.name)
            kb_.done()
        bpy.context.view_layer.update(); bpy.ops.ed.undo_push(message="Puppet: straighten " + pb.name); op.P = op.world.read(); op.S["bend"] = None; context.area.tag_redraw()   # V611 (S3): the tail ran only with Auto key on (it was moved inside the if): with Auto key off the curve values changed with no undo step and a stale op.P / S["bend"]
    def reset_joint(op, context):
        """Backspace over a body joint: its control back to the rest turn. Pins that are on stay pins, at the new place."""
        jn = core.hover or (core.R.S.names[core.hover_sec] if core.hover_sec is not None else None); ctl = core.R.map["fk"].get(jn, {}).get("control") if jn else None
        if not ctl: core.say("Backspace: hover a joint to reset it"); context.area.tag_redraw(); return
        pb = bpy.data.objects[op.S["rig"]].pose.bones[ctl]; q = pb.rotation_mode == 'QUATERNION'
        if q: pb.rotation_quaternion = (1, 0, 0, 0)
        else: pb.rotation_euler = [x if pb.lock_rotation[i] else 0.0 for i, x in enumerate(pb.rotation_euler)]
        sc_ = [pb] + [bpy.data.objects[op.S["rig"]].pose.bones[c_] for c_ in (core.R.map["fk"].get(core.R.S.names[i_], {}).get("control") for i_ in range(core.R.S.N) if int(core.R.S.parent[i_]) == core.R.S.idx[jn] and i_ != core.R.S.idx[jn]) if c_ and c_ in bpy.data.objects[op.S["rig"]].pose.bones]   # V611 (SC-5): Backspace also takes the Scale gesture back: this joint's control and its direct children's (the Scale rule scales those to keep their size) go back to 1. It left the scale behind and the only way out was Ctrl+Z
        for b_ in sc_:
            if any(abs(x - 1.0) > 1e-6 for x in b_.scale): b_.scale = [x if b_.lock_scale[i] else 1.0 for i, x in enumerate(b_.scale)]; keyed(context, b_, ["scale"])
        keyed(context, pb, ["rotation_quaternion" if q else "rotation_euler"]); bpy.context.view_layer.update(); core.mem = None; core.dirty = True; core.recapture_pins()
        bpy.ops.ed.undo_push(message="Puppet: reset " + jn); core.say(jn + " is back to its rest turn"); op.S["stale"] = True; context.area.tag_redraw()
    pick0 = core.pick
    def pick(*a, **k):   # full body grabbed from the face: always the head joint: the body map has no section for jaw and lip skin, and the nearest dot may be a collarbone behind it
        S = fg.FACEGRAB_OT_run.S; sk_ = k.get("skip", a[6] if len(a) > 6 else None); sc_ = max(0.8, bpy.context.preferences.system.ui_scale)
        if S.get("ready") and S.get("press_orphan") and bpy.context.window_manager.facegrab_body and sk_ is None and len(a) >= 5:   # V611 (R2-B2): the PRESS in Full Body over the face or the fingers: the joint the hover showed (the head), unless the pointer is directly ON another joint dot (the dot's drawn size, PW.DOT_PX at UI scale 1); it used to fall through to the nearest dot within 90 px (or the skin section) because the hover state was already cleared
            j = pick0(*(a[:4] + (min(a[4], PW.DOT_PX * sc_),) + a[5:]), **k); return j if j is not None else core.R.S.names.index(S["press_orphan"])
        if S.get("ready") and S.get("orphan") and bpy.context.window_manager.facegrab_body and not S.get("stale"):   # Full Body over the face or the fingers: their joint, unless a dot is nearer
            j = pick0(*a, **k); return j if j is not None else core.R.S.names.index(S["orphan"])
        if S.get("ready") and S["cands"] and not S.get("stale") and S["cands"][S.get("ci_pos", 0)] == fg.BODY:
            if a[2:4] and S["cands"] and not hb.FINGER.search(fg.FACEGRAB_OT_run.S["scan"].names[S["cands"][0]]):   # V611 (R2-B2, review N10): face skin with BODY chosen gives the head, but not when the pointer is directly ON another dot (9 px, as prefer_body): the neck dot gave the head before; a[2:4] was always true
                jd_ = pick0(*(a[:4] + (min(a[4], 9.0 * sc_),) + a[5:]), **k); return jd_ if jd_ is not None else core.R.S.names.index("head")
            return pick0(*a, **k)   # fingers: the nearest joint is the hand
        return pick0(*a, **k)
    core.pick = pick
    def prefer_body(op, context, mx, my, cands):
        """V611 (I2): True = the body tool takes this point by default. Only in Puppet hands mode, with no level held (a held level is the animator asking for a face / palm / master control), and only when the point is within the puppet's own pick radius of a solver joint dot (the same radius the body tool uses for hover) or when every control on offer here is a hand control (palm, finger master): the body already pulls those fingers by their solver joints."""
        wm = context.window_manager
        if wm.puppet_hands != 'PUPPET' or op.S.get("level") is not None or not cands or cands[-1] != fg.BODY: return False
        import v611a_hands as H_
        if H_.solver_has_fingers(core) and all(hb.FINGER.search(op.sc.names[c]) for c in cands[:-1]): return True   # nothing but palm / finger controls here
        sc_ = max(0.8, context.preferences.system.ui_scale); Pw = wm.puppet_w5
        if any(not hb.FINGER.search(op.sc.names[c]) for c in cands[:-1]):   # V611 (G3): FACE skin (a face control is on offer): the face controls keep it, also right next to the head joint dot; only a pointer directly ON the dot (its drawn size, 9 px at UI scale 1) takes the head joint. Full Body (the head for any face press) is the top level and never gets here
            return pick0(context.region, context.region_data, mx, my, 9.0 * sc_) is not None
        return pick0(context.region, context.region_data, mx, my, PW.DOT_PX * sc_ if Pw.surface_drag else PW.HOVER_PX) is not None
    @bpy.app.handlers.persistent
    def keep_after_undo(*a):
        """V611 (F5): Ctrl+Z / Ctrl+Shift+Z walks back to states that were saved BEFORE the tool switched Simplify and the GPU subdivision off (the first undo step is the file as it was loaded): the scene came back with the user's Subdivision on, the point reader (World.read) saw the CPU-subdivided mesh (677 442 points instead of 10 582 on body_female_real) and the grab died with a broadcast error. After every undo / redo the tool's own settings are put back; the next read is stale (read again after the depsgraph update)."""
        if not fg.FACEGRAB_OT_run.S.get("running"): return
        try:
            sc2 = bpy.data.scenes.get(KEEP["scene"]) or bpy.context.scene
            if not sc2.render.use_simplify or sc2.render.simplify_subdivision != 0:
                sc2.render.use_simplify = True; sc2.render.simplify_subdivision = 0
                bpy.context.view_layer.update()   # V611 (F5): evaluate NOW with the tool's settings: any reader of the evaluated mesh that runs before the tool's own next update (a ray cast, World.read) must not see the CPU-subdivided mesh (the realistic rigs failed with 677 442 points in the older checks)
            fg.FACEGRAB_OT_run.S["stale"] = True
        except Exception as e_: print("puppet keep settings after undo:", repr(e_))
    for lst_ in (bpy.app.handlers.undo_post, bpy.app.handlers.redo_post):
        if keep_after_undo not in lst_: lst_.append(keep_after_undo)   # V611 (F5): registered with the tool, removed in on_finish, back in on_start
    def on_finish():   # V611 (R-S13, R-N4): the tool ends (Esc, an error, quit): scene Simplify, the subdivision preference and the header's Pose Options come back
        try:
            sc2 = bpy.data.scenes.get(KEEP["scene"])
            if sc2 is not None: sc2.render.use_simplify = KEEP["simplify"]; sc2.render.simplify_subdivision = KEEP["sub"]
            import safe_exit; safe_exit.restore_scene(sc2, KEEP) if sc2 is not None else None   # V611 (R2-S2): also removes the record on the scene (the preference is not ours any more)
        except Exception as e_: print("puppet restore:", repr(e_))
        try: import v611a_plain; arm_ = bpy.data.objects[core.R.map["armature"]]; KEEP["muted"] = KEEP.get("muted", False) or v611a_plain.PROP in arm_; v611a_plain.restore_deform_constraints(arm_)   # V611 (R2-S3): "or": a second finish must not overwrite True with False, or a Restart would not mute again;   # V611 (I1a): the control-rig constraints muted at start (mixamo rigs) come back when the tool ends, not only on save; KEEP["muted"] remembers that this rig had them, so a Restart mutes them again
        except Exception as e_: print("puppet restore constraints:", repr(e_))
        import c_panels; c_panels.unwrap_mode_settings()
        for lst_ in (bpy.app.handlers.undo_post, bpy.app.handlers.redo_post):   # V611 (F5): the tool is over, undo is the user's again
            if keep_after_undo in lst_: lst_.remove(keep_after_undo)
    def on_start():   # V611 (R-N4): a Restart puts the wrap back; the Simplify setting is made again (and said once on the HUD)
        sc3 = bpy.context.scene
        for lst_ in (bpy.app.handlers.undo_post, bpy.app.handlers.redo_post):   # V611 (F5): a Restart: the undo guard is back
            if keep_after_undo not in lst_: lst_.append(keep_after_undo)
        if not sc3.render.use_simplify or sc3.render.simplify_subdivision != 0: KEEP.update(scene=sc3.name, simplify=sc3.render.use_simplify, sub=sc3.render.simplify_subdivision, gpu_sub=bpy.context.preferences.system.use_gpu_subdivision); import safe_exit; safe_exit.record_scene(sc3, KEEP["simplify"], KEEP["sub"]); sc3.render.use_simplify = True; sc3.render.simplify_subdivision = 0   # V611 (R2-S2): no preference write; the user's values are recorded on the scene
        if KEEP.pop("muted", False):   # V611 (I1a): Restart after the tool ended: the same control-rig duplicates are muted again (only on rigs that had them; a Rigify rig is never touched)
            try: import v611a_plain; v611a_plain.mute_deform_constraints(bpy.data.objects[core.R.map["armature"]]); bpy.context.view_layer.update()
            except Exception as e_: print("puppet re-mute:", repr(e_))
        import c_panels; c_panels.wrap_mode_settings(); core.say("Subdivision is off while the Puppet tool runs (scene Simplify is on; both come back when the tool ends)")
    import v611a_plain as VP_; arm0_ = bpy.data.objects.get(core.R.map["armature"]); safe_exit.install(KEEP, arm0_.name if arm0_ is not None and VP_.PROP in arm0_ else None)   # V611 (R2-S1, R2-S2): persistent undo / save / load handlers (safe_exit.py): the mute and Simplify survive undo in both directions, a save, an autosave recovery and File > Open
    import v611_gestures as G_; G_.lost(refresh=True)   # V611 (H2): which gestures the active keymap / Emulate 3 Button Mouse takes for navigation, read at the start of the tool
    import re_cache; re_cache.install()   # V611 (RE-2): the re-entry cache is dropped when another file is loaded
    fg.BRIDGE = dict(keep=KEEP, prefer_body=prefer_body, on_finish=on_finish, on_start=on_start, tool=pw.tool_active, after=after, extra=extra, multi=multi, first=first, skip=found, clear_hover=clear_hover, busy=lambda: core.drag is not None, mode=mode); fg.register()
    import c_panels; c_panels.register()   # V611 (C4): Elastic and Options popovers of the header
    bpy.types.VIEW3D_HT_tool_header.prepend(draw_header); pw.VIEW3D_PT_puppet_overlay.append(draw_overlay)
    def launch(prefer=None):
        for w in bpy.context.window_manager.windows:
            for a in w.screen.areas:
                if a.type == 'VIEW_3D' and (prefer is None or a == prefer or not any(prefer in list(w2.screen.areas) for w2 in bpy.context.window_manager.windows)):   # V611 (R2-S7): a restart goes to the 3D view where the user chose the tool (prefer), not to the first one of the first window; a view that is gone falls back to the first
                    reg = next(x for x in a.regions if x.type == 'WINDOW')
                    with bpy.context.temp_override(window=w, area=a, region=reg): return bpy.ops.facegrab.run('INVOKE_DEFAULT', rig_name=bpy.context.object.name)
    # V611 (G2): another toolbar tool, Object Mode or another active object END the Puppet tool with the normal clean-up (Simplify / GPU subdivision back, muted constraints back, icon textures and draw handlers released); choosing the Puppet tool again starts it again. A slow timer watches the tool (a tool change makes no event the modal could see), File > Open / Revert ends it before the data go (load_pre)
    G2 = dict(ended=False)
    def end_tool(why):
        if os.environ.get("R2_DIAG"): print("R2DIAG end_tool", why, flush=True)
        S2 = fg.FACEGRAB_OT_run.S; op = S2.get("ops")
        if op is None or not S2.get("running"): return
        win_ = next((w_ for w_ in bpy.context.window_manager.windows if S2["area"] in list(w_.screen.areas)), bpy.context.window_manager.windows[0])   # V611 (R2-S7): the window that holds the tool's 3D view (the override failed when it was in another window, and the watch then retried every 0.3 s for ever)
        with bpy.context.temp_override(window=win_, area=S2["area"], region=op.region): op.finish_safe(bpy.context)
        G2["area"] = S2["area"] if why == "tool" else None
        op.gone = True   # the old modal operator is still registered: it must leave at its next event and never write the shared state again
        G2["ended"] = why == "tool"   # only a tool / mode switch comes back by itself; a file load or an error does not
    def watch():
        S2 = fg.FACEGRAB_OT_run.S
        try:
            if S2.get("running"): G_.poll()   # V611 (S1): the keymap is looked at again while the tool runs (Preferences edits, add-on keymaps); poll() rescans at most once a second and the hint / legend redraw follows the change
        except Exception as e_: print("puppet keymap poll:", repr(e_))
        try:
            if S2.get("running") and S2.get("ready") and not S2.get("dead") and not core.drag and not PW.puppet_tool_now(): end_tool("tool")
            elif G2["ended"] and not S2.get("running") and PW.puppet_tool_now(): G2["ended"] = False; print("R2DIAG launch", flush=True) if os.environ.get("R2_DIAG") else None; launch(G2.get("area"))
        except Exception as e_: print("puppet tool watch:", repr(e_))
        return 0.1 if G2["ended"] and not S2.get("running") else 0.3   # V611 (RE-4): after a tool switch the watch looks 3 times faster, so choosing the Puppet tool again starts it within 0.1 s (it waited up to 0.3 s); an idle tool is still looked at only 3 times a second
    @bpy.app.handlers.persistent
    def end_on_load(*a_):
        G2["ended"] = False; G2["area"] = None   # V611 (R2-S7): end_tool returns early when no tool runs, so a True from an earlier tool switch survived the file load and the watch relaunched the tool on the NEW file with the old closures
        try: end_tool("load")
        except Exception as e_: print("puppet end on load:", repr(e_))
    if bpy.app.timers.is_registered(fg.BRIDGE_WATCH[0]) if getattr(fg, "BRIDGE_WATCH", None) else False: bpy.app.timers.unregister(fg.BRIDGE_WATCH[0])
    fg.BRIDGE_WATCH = [watch]; bpy.app.timers.register(watch, first_interval=1.0, persistent=True)
    bpy.app.handlers.load_pre[:] = [h for h in bpy.app.handlers.load_pre if getattr(h, "__name__", "") != "end_on_load"] + [end_on_load]
    return launch()

def draw_header(self, context):
    S = fg.FACEGRAB_OT_run.S; wm = context.window_manager
    if S.get("error") and not S.get("running") and PW.tool_active(context): self.layout.operator("facegrab.restart", text="Restart Puppet", icon='FILE_REFRESH'); return   # V611 (R-S1): the grab stopped after an error (console): one button starts it again
    if not S.get("running") or context.area != S.get("area") or not PW.tool_active(context): return   # only with the Puppet tool
    l = self.layout; r = l.row(align=True)
    for md_ in ('MOVE', 'ROTATE', 'SCALE'): r.prop_enum(wm, "facegrab_mode", md_, text="")   # V611 (M14): the transform modes are icon-only (well known icons), Bend, Twist and Smooth keep their text for discoverability
    for md_ in ('BEND', 'TWIST', 'SMOOTH'): r.prop_enum(wm, "facegrab_mode", md_)
    l.prop(wm, "facegrab_fine", toggle=True, icon='TRACKING_REFINE_FORWARDS')
    r = l.row(align=True); r.ui_units_x = 10; r.prop(wm, "facegrab_level", slider=True); r.operator("facegrab.auto", text="", icon='AUTO'); r.prop(wm, "facegrab_body", text="", icon='ARMATURE_DATA', toggle=True)   # V611 (M14): Level, Auto and Full Body in one aligned row; Full Body is the top of the level (the two always agree, see face_grab.sync_body)
    l.operator("facegrab.reset", text="", icon='LOOP_BACK')   # V611 (C4): Show Control left the header (it is an overlay: Overlays > Puppet); this Reset resets the whole character (C2)
    r = l.row(); r.ui_units_x = 7; r.prop(wm, "puppet_elastic", slider=True)   # V611 (M16): ONE Elastic slider (finger follow and body share), no popover   # V611 (C4): the elastic settings in one small dropdown, like the brush settings groups of sculpting (the slider that sat here is inside)
    # V611 (M12): the Puppet Options popover now sits at the far right in place of Blender's Pose Options (c_panels.wrap_mode_settings), so it is no longer drawn here

def draw_overlay(self, context):
    """Overlays > Puppet: how the grab highlight looks."""
    wm = context.window_manager
    if not context.window_manager.puppet_w5.show_overlay: return
    col = self.layout.column()
    for nm in ("facegrab_style", "facegrab_tight", "facegrab_opacity", "facegrab_show_control"):   # V611 (B1): Tightness belongs to the Crisp style
        row = col.row(); row.separator(); row.active = nm != "facegrab_tight" or wm.facegrab_style == 'CRISP'; row.prop(wm, nm, **({"slider": True} if nm in ("facegrab_opacity", "facegrab_tight") else {}))
    col.prop(wm, "puppet_bone_colors")   # V611 (P8): Bone Colors (checkbox left of its label by the house habit)
    for nm in ("facegrab_nearby", "facegrab_near_radius"):   # children of Show Control: indented, greyed while it is off
        row = col.row(); row.separator(); row.separator(); row.active = wm.facegrab_show_control and (nm == "facegrab_nearby" or wm.facegrab_nearby); row.prop(wm, nm, **({"slider": True} if nm.endswith("radius") else {}))
