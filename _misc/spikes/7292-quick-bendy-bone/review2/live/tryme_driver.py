"""Review 2: TRY_ME.md followed step by step in ONE self-quitting window (simulated events), tentacle file.
Started only by run_win.ps1 (own PID, watchdog, private settings). Args after "--": <tag> <folder holding bfa_quick_bendy>.
Real events where Python can make them: menu accelerator keys, clicks in the redo panel, typing into a number field, Ctrl+Z /
Ctrl+Shift+Z, a click on a control ring, W / E (tool keys), Ctrl+W / Ctrl+E (modal move / rotate) with mouse moves and a click to
confirm, I (insert key), Tab, A. Where a step needs a click on a menu item or sidebar button whose position Python cannot know, the
operator is called the way that entry calls it (INVOKE_DEFAULT, undo push, the entry's properties) and the log says so.
Every step is logged and flushed before it runs. Writes results/live_<tag>.json, screens/live_<tag>_*.png, logs/live_<tag>.log,
and at the end the window's report list (ui.reports_to_textblock) into the json."""
import sys, os, json, time, traceback, math
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__)); R2 = os.path.dirname(HERE)
import bpy
import numpy as np
argv = sys.argv[sys.argv.index("--") + 1:]
TAG, ADDON_DIR = argv[0], argv[1]
sys.path.insert(0, ADDON_DIR)
import bfa_quick_bendy as qb
LOG = open(os.path.join(R2, "logs", "live_%s.log" % TAG), "w")
OUT = dict(tag=TAG, addon=os.path.basename(os.path.dirname(os.path.abspath(qb.__file__))), addon_file=os.path.abspath(qb.__file__).replace(R2, "review2"),
           steps=[], checks=[], notes=[], blender=bpy.app.version_string, build=bpy.app.build_hash.decode())
perf = time.perf_counter
T0 = perf()


def log(*a):
    s = "%7.2f " % (perf() - T0) + " ".join(str(x) for x in a)
    LOG.write(s + "\n"); LOG.flush(); print(s, flush=True)


def check(name, ok, **kw):
    OUT["checks"].append(dict(name=name, ok=bool(ok), **kw))
    log("CHECK", "PASS" if ok else "FAIL", name, json.dumps(kw, default=str)[:400])


def note(s):
    OUT["notes"].append(s); log("NOTE", s)


def step(name):
    OUT["steps"].append(name); log("STEP", name)


def sleep(s):
    return ("sleep", s)


def win():
    return bpy.context.window_manager.windows[0]


def area3d():
    return [a for a in win().screen.areas if a.type == 'VIEW_3D'][0]


def wregion(a=None):
    return [r for r in (a or area3d()).regions if r.type == 'WINDOW'][0]


def hud():
    h = [r for r in area3d().regions if r.type == 'HUD']
    return h[0] if h else None


def override():
    a = area3d()
    return bpy.context.temp_override(window=win(), area=a, region=wregion(a), screen=win().screen)


def centre():
    r = wregion()
    return r.x + r.width // 2, r.y + r.height // 2


def move(x, y):
    win().event_simulate(type='MOUSEMOVE', value='NOTHING', x=int(x), y=int(y))


def key(k, ctrl=False, shift=False, at=None, unicode=None):
    x, y = at or centre()
    move(x, y)
    if unicode:
        win().event_simulate(type=k, value='PRESS', x=x, y=y, ctrl=ctrl, shift=shift, unicode=unicode)
    else:
        win().event_simulate(type=k, value='PRESS', x=x, y=y, ctrl=ctrl, shift=shift)
    win().event_simulate(type=k, value='RELEASE', x=x, y=y, ctrl=ctrl, shift=shift)


def click(x, y):
    move(x, y)
    win().event_simulate(type='LEFTMOUSE', value='PRESS', x=int(x), y=int(y))
    win().event_simulate(type='LEFTMOUSE', value='RELEASE', x=int(x), y=int(y))


def rig():
    return bpy.data.objects["Rig"]


def mesh():
    return bpy.data.objects["Mesh"]


def state():
    ob = rig()
    names = sorted(eb.name for eb in ob.data.edit_bones) if ob.mode == 'EDIT' else sorted(b.name for b in ob.data.bones)
    bones = ob.data.edit_bones if ob.mode == 'EDIT' else ob.data.bones
    bendy = sorted(b.name for b in bones if b.bbone_segments > 1)
    ctrls = sorted(n for n in names if ".ctrl" in n)
    cons = sum(len(pb.constraints) for pb in ob.pose.bones) if ob.pose else -1
    dg = bpy.context.evaluated_depsgraph_get()
    m = mesh()
    me = m.evaluated_get(dg).data
    V = np.empty(len(me.vertices) * 3); me.vertices.foreach_get('co', V)
    V0 = np.empty(len(m.data.vertices) * 3); m.data.vertices.foreach_get('co', V0)
    return dict(mode=ob.mode, nbones=len(names), bendy=len(bendy), ctrls=len(ctrls), cons=cons, groups=sorted(g.name for g in m.vertex_groups),
                names=names, mesh_move=round(float(np.abs(V - V0).max()), 5) if len(V) == len(V0) else -1, frame=bpy.context.scene.frame_current)


def short(s):
    return {k: v for k, v in s.items() if k not in ("names", "groups")} | dict(ngroups=len(s["groups"]))


def lastop():
    wm = bpy.context.window_manager
    return wm.operators[-1] if len(wm.operators) else None


def shot(name):
    p = os.path.join(R2, "screens", "live_%s_%s.png" % (TAG, name))
    with override():
        bpy.ops.wm.redraw_timer(type='DRAW_WIN_SWAP', iterations=1)
        bpy.ops.screen.screenshot(filepath=p)
    log("screenshot", os.path.basename(p))


def to_screen(p_world):
    from bpy_extras import view3d_utils
    a = area3d(); r = wregion(a)
    p2 = view3d_utils.location_3d_to_region_2d(r, a.spaces.active.region_3d, p_world)
    return (int(r.x + p2.x), int(r.y + p2.y)) if p2 is not None else None


def redo_row(k, extra=0):
    """event y of redo-panel row k (0 = first row under the header), measured on the builder's pictures at factory UI scale"""
    r = hud()
    return r.y + r.height - 43 - 22 * k - extra


def row_y(name):
    """event y of the redo-panel row that shows property `name`, from the rows the panel draws for the current values"""
    p = lastop().properties
    rows = ["units"] + (["unit_count"] if p.units == 'COUNT' else []) + ["segments_mode"] + (["segments"] if p.segments_mode == 'FIXED' else ["segment_length"]) \
        + ["handle_type", "ease_in", "ease_out", "fit_curve", "controls", "control_length", "stretch", "keep_volume", "keep_weights"]
    k = rows.index(name)
    return redo_row(k, 8 if k > rows.index("fit_curve") else 0)


UNITS = {'O': 'ALL', 'P': 'PER_BONE', 'N': 'COUNT'}


def hclick(x, y, settle=0.35):
    """hover first (a button reacts to a click only once the mouse has hovered it after a redraw), then click"""
    move(x, y); yield sleep(settle)
    move(x + 1, y); yield sleep(0.1)
    win().event_simulate(type='LEFTMOUSE', value='PRESS', x=int(x + 1), y=int(y))
    win().event_simulate(type='LEFTMOUSE', value='RELEASE', x=int(x + 1), y=int(y))


def pick_units(letter):
    """real click on the Units drop-down, then the item's underlined letter (O One, P Per Bone, N Number); one retry with a
    picture of the open drop-down when the value did not change"""
    for attempt in range(2):
        r = hud()
        x, y = r.x + 195, row_y("units")
        yield from hclick(x, y)
        yield sleep(0.8)
        if attempt:
            shot("dropdown_open_retry_" + letter)
        key(letter, at=(x, y - 30))
        yield sleep(1.5)
        if lastop().properties.units == UNITS[letter]:
            return
        log("units drop-down: letter", letter, "did not set the value (attempt %d)" % attempt)


def type_number(name, digit_key, ch):
    r = hud(); x, y = r.x + 195, row_y(name)
    yield from hclick(x, y); yield sleep(0.5)
    key('A', ctrl=True, at=(x, y)); yield sleep(0.2)
    key(digit_key, at=(x, y), unicode=ch); yield sleep(0.2)
    key('RET', at=(x, y)); yield sleep(1.5)


def tick_box(name):
    r = hud()
    yield from hclick(r.x + 15, row_y(name)); yield sleep(1.2)


def modal_names():
    try:
        return [o.bl_idname for o in win().modal_operators]
    except Exception:
        return ["n/a"]


def active_tool():
    try:
        return bpy.context.workspace.tools.from_space_view3d_mode(rig().mode, create=False).idname
    except Exception as e:
        return "n/a " + str(e)


def keymap_info():
    kc = bpy.context.window_manager.keyconfigs.active
    out = {"keyconfig": kc.name}
    for kmn in ("Pose", "3D View", "Armature"):
        km = kc.keymaps.get(kmn)
        if not km:
            continue
        for kmi in km.keymap_items:
            if kmi.type in ('W', 'E', 'G', 'I') and kmi.value == 'PRESS' and not kmi.alt and not kmi.shift and kmi.active:
                prop = ""
                try:
                    prop = kmi.properties.name
                except Exception:
                    pass
                out.setdefault(kmn, []).append(("Ctrl+" if kmi.ctrl else "") + kmi.type + " " + kmi.idname + (" " + prop if prop else ""))
    return out


def test():
    yield sleep(0.5)
    qb.register()
    a = area3d()
    a.spaces.active.shading.type = 'SOLID'
    a.spaces.active.show_region_ui = True
    for r in a.regions:
        if r.type == 'UI':
            r.active_panel_category = "Item"
    ob = rig()
    ob.show_in_front = True
    for o in bpy.context.view_layer.objects:
        o.select_set(False)
    bpy.context.view_layer.objects.active = ob; ob.select_set(True)
    OUT["keymap"] = keymap_info(); log("keymap", OUT["keymap"])
    step("start state as the launcher leaves it: Edit Mode, whole chain selected, framed")
    with override():
        bpy.ops.ed.undo_push(message="r2: init")
        bpy.ops.object.mode_set('EXEC_DEFAULT', True, mode='EDIT')
        bpy.ops.armature.select_all('EXEC_DEFAULT', True, action='SELECT')
        bpy.ops.view3d.view_axis(type='FRONT')
        bpy.ops.view3d.view_selected()
        a.spaces.active.region_3d.view_distance *= 1.15
        ob.data.edit_bones.active = ob.data.edit_bones[0]
        bpy.ops.ed.undo_push(message="r2: select chain")
    yield sleep(0.8)
    s0 = state(); log("S0", short(s0))

    # ---------------- TRY_ME 1
    step("TRY_ME 1: Armature menu > Quick Bendy Bone (menu opened, entry picked with its accelerator key Q)")
    with override():
        bpy.ops.wm.call_menu(name='VIEW3D_MT_edit_armature')
    yield sleep(0.8)
    shot("01_armature_menu")
    key('Q'); yield sleep(1.5)
    s1 = state(); log("S1", short(s1))
    check("1: whole chain became ONE bendy bone with a control at each end, Pose Mode", s1["bendy"] == 1 and s1["ctrls"] == 2 and s1["mode"] == 'POSE', s1=short(s1))
    shot("02_after_convert")

    # ---------------- TRY_ME 2
    step("TRY_ME 2: open the redo panel (click its header)")
    r = hud()
    log("HUD", (r.x, r.y, r.width, r.height) if r else None)
    if r is None or r.width < 3:
        note("2: no redo panel after the menu call")
    else:
        click(r.x + 60, r.y + r.height - 10); yield sleep(0.8)
        move(*centre()); yield sleep(0.4)
    shot("03_redo_panel_open")
    r = hud(); log("HUD open", (r.x, r.y, r.width, r.height))
    op = lastop()
    OUT["redo_panel_rows_shown_after_convert"] = "grow" if (op and op.properties.done_action == 'GROW') else "convert"
    step("2: Units > Per Bone (drop-down click, then its letter P)")
    yield from pick_units('P')
    s2 = state(); log("S2", short(s2))
    check("2: Units Per Bone by real events: 6 bendy bones", s2["bendy"] == 6, s2=short(s2))
    step("2: Units > Number (drop-down click, letter N), then Unit Count typed: 4")
    yield from pick_units('N')
    shot("04_redo_units_number")
    op = lastop(); log("units now", op.properties.units, "count", op.properties.unit_count)
    check("2: Units Number by real events", op.properties.units == 'COUNT', units=op.properties.units)
    yield from type_number("unit_count", 'FOUR', '4')
    s3 = state(); op = lastop(); log("S3", short(s3), "units", op.properties.units, op.properties.unit_count)
    check("2: Unit Count typed into the field: 4 bendy bones", s3["bendy"] == 4 and op.properties.unit_count == 4, s3=short(s3))
    shot("05_redo_unit_count_4")
    step("2: Follow Chain Curve off and on again (checkbox clicks), Keep Weights off and on")
    eases_on = [(round(b.bbone_easein, 2), round(b.bbone_easeout, 2)) for b in rig().data.bones if b.bbone_segments > 1]
    yield from tick_box("fit_curve")
    op = lastop(); eases_off = [(round(b.bbone_easein, 2), round(b.bbone_easeout, 2)) for b in rig().data.bones if b.bbone_segments > 1]
    check("2: Follow Chain Curve unticked by a click", op.properties.fit_curve is False, eases_on=eases_on, eases_off=eases_off)
    shot("05b_follow_off")
    yield from tick_box("fit_curve")
    yield from tick_box("keep_weights")
    op = lastop(); sk = state()
    check("2: Keep Weights unticked by a click: the mesh keeps the old groups (stops following)", op.properties.keep_weights is False and any(".bendy" not in g for g in sk["groups"]), groups=sk["groups"][:4])
    shot("06_keep_weights_off")
    yield from tick_box("keep_weights")
    op = lastop(); log("after re-tick", op.properties.fit_curve, op.properties.keep_weights)
    step("2: Unit Count typed: 3 (for the pull)")
    yield from type_number("unit_count", 'THREE', '3')
    s4 = state(); op = lastop()
    check("2: back to Number 3, Follow Chain Curve and Keep Weights on", s4["bendy"] == 3 and op.properties.fit_curve and op.properties.keep_weights, s4=short(s4))
    shot("07_redo_number_3")

    # ---------------- TRY_ME 3
    step("TRY_ME 3: Ctrl+Z, then Ctrl+Shift+Z")
    key('Z', ctrl=True); yield sleep(1.3)
    su = state()
    check("3: Ctrl+Z gives the plain chain", su["names"] == s0["names"] and su["cons"] == 0, s=short(su))
    key('Z', ctrl=True, shift=True); yield sleep(1.3)
    sr = state()
    check("3: Ctrl+Shift+Z gives the converted rig back (3 units)", sr["names"] == s4["names"], s=short(sr))

    # ---------------- TRY_ME 4
    step("TRY_ME 4: Pose Mode, click a middle control ring")
    ob = rig()
    if ob.mode != 'POSE':
        with override():
            bpy.ops.object.mode_set('EXEC_DEFAULT', True, mode='POSE')
        yield sleep(0.5)
    for pb in ob.pose.bones:
        pb.select = False
    with override():
        bpy.ops.ed.undo_push(message="r2: deselect")
    yield sleep(0.5)
    ctrls = sorted([b for b in ob.data.bones if ".ctrl" in b.name], key=lambda b: b.head_local.z)
    if not ctrls:
        OUT["error"] = "no controls at step 4 (an earlier click went wrong)"; return
    mid = ctrls[len(ctrls) // 2]
    pb = ob.pose.bones[mid.name]
    s_ = pb.custom_shape_scale_xyz[0]
    ring = ob.matrix_world @ (pb.matrix @ __import__("mathutils").Vector((s_, 0, 0)))
    p = to_screen(ring); log("ring point of", mid.name, "on screen", p)
    midname = mid.name
    yield from hclick(*p); yield sleep(0.8)
    ob = rig()
    selected = [b.name for b in ob.pose.bones if b.select]
    check("4: a real click on the ring selects the control", selected == [midname], selected=selected, active=ob.data.bones.active.name if ob.data.bones.active else None)
    step("4: W (Bforartists: Move tool), then Ctrl+W (move now), mouse moves, click to confirm")
    key('W'); yield sleep(0.6)
    OUT["tool_after_W"] = active_tool(); log("tool after W", OUT["tool_after_W"])
    shot("08_after_W_move_tool")
    ob = rig()
    head0 = ob.pose.bones[midname].head.copy()
    x, y = centre()
    key('W', ctrl=True, at=(x, y)); yield sleep(0.4)
    OUT["modal_after_ctrl_W"] = modal_names(); log("modal after Ctrl+W", OUT["modal_after_ctrl_W"])
    for i in range(1, 9):
        move(x + 14 * i, y + 4 * i); yield sleep(0.06)
    yield sleep(0.3)
    win().event_simulate(type='LEFTMOUSE', value='PRESS', x=x + 112, y=y + 32)
    win().event_simulate(type='LEFTMOUSE', value='RELEASE', x=x + 112, y=y + 32)
    yield sleep(1.0)
    ob = rig()
    moved = (ob.pose.bones[midname].head - head0).length
    lo = lastop()
    OUT["real_move"] = dict(moved_m=moved, last_operator=lo.bl_idname if lo else None)
    if moved < 1e-4:
        note("4: Ctrl+W did not start a move; the move is started as bpy.ops.transform.translate('INVOKE_DEFAULT') from the timer, then real mouse moves and a real click")
        with override():
            bpy.ops.transform.translate('INVOKE_DEFAULT', True)
        yield sleep(0.3)
        OUT["modal_after_invoke"] = modal_names()
        for i in range(1, 9):
            move(x + 14 * i, y + 4 * i); yield sleep(0.06)
        yield sleep(0.3)
        win().event_simulate(type='LEFTMOUSE', value='PRESS', x=x + 112, y=y + 32)
        win().event_simulate(type='LEFTMOUSE', value='RELEASE', x=x + 112, y=y + 32)
        yield sleep(1.0)
        ob = rig()
        moved = (ob.pose.bones[midname].head - head0).length
        lo = lastop()
        OUT["invoked_move"] = dict(moved_m=moved, last_operator=lo.bl_idname if lo else None)
    sm = state()
    check("4: the control moved by a modal move driven by real mouse events, and the mesh follows", moved > 0.02 and sm["mesh_move"] > 0.01, moved_m=moved, mesh_move=sm["mesh_move"], op=lo.bl_idname if lo else None)
    step("4: E (Rotate tool), Ctrl+E (rotate now), mouse moves, click")
    key('E'); yield sleep(0.5)
    OUT["tool_after_E"] = active_tool()
    ob = rig()
    rot0 = ob.pose.bones[midname].matrix.to_quaternion()
    key('E', ctrl=True, at=(x + 40, y)); yield sleep(0.4)
    OUT["modal_after_ctrl_E"] = modal_names()
    for i in range(1, 9):
        move(x + 40 - 3 * i, y + 16 * i); yield sleep(0.06)
    yield sleep(0.3)
    win().event_simulate(type='LEFTMOUSE', value='PRESS', x=x + 16, y=y + 128)
    win().event_simulate(type='LEFTMOUSE', value='RELEASE', x=x + 16, y=y + 128)
    yield sleep(1.0)
    ob = rig()
    turned = math.degrees(rot0.rotation_difference(ob.pose.bones[midname].matrix.to_quaternion()).angle)
    check("4: the control turned by a modal rotate driven by real mouse events", turned > 2, turned_deg=turned, op=lastop().bl_idname if lastop() else None)
    shot("09_pulled_and_turned")
    step("4: Ctrl+Z twice takes the turn and the move back")
    key('Z', ctrl=True); yield sleep(1.0)
    key('Z', ctrl=True); yield sleep(1.2)
    sb = state()
    check("4: after two Ctrl+Z the mesh is at rest again", sb["mesh_move"] < 1e-4, s=short(sb))

    # ---------------- TRY_ME 5
    step("TRY_ME 5: sidebar with a bendy bone active; several bendy bones selected, Copy to Selected (operator called as the button does)")
    ob = rig()
    bendy = sorted([b.name for b in ob.data.bones if b.bbone_segments > 1])
    for pbx in ob.pose.bones:
        pbx.select = pbx.name in bendy
    ob.data.bones.active = ob.data.bones[bendy[0]]
    with override():
        bpy.ops.ed.undo_push(message="r2: select bendy")
    yield sleep(0.6)
    shot("10_sidebar_bendy_active")
    ab = ob.data.bones[bendy[0]]
    ab.bbone_easein = 0.4; ab.bbone_segments = 6
    with override():
        bpy.ops.ed.undo_push(message="r2: sidebar values")
        bpy.ops.armature.bfa_quick_bendy_edit('INVOKE_DEFAULT', True, segments=6, ease_in=0.4, ease_out=ab.bbone_easeout)
    yield sleep(0.8)
    ob = rig()
    vals = [(ob.data.bones[n].bbone_segments, round(ob.data.bones[n].bbone_easein, 2)) for n in bendy]
    check("5: Copy to Selected gives every selected bendy bone the active one's values", all(v == (6, 0.4) for v in vals), vals=vals)
    key('Z', ctrl=True); yield sleep(1.0)
    ob = rig()
    vals2 = [(ob.data.bones[n].bbone_segments, round(ob.data.bones[n].bbone_easein, 2)) for n in bendy]
    check("5: one Ctrl+Z takes Copy to Selected back (the active bone keeps its own edit)", vals2[1:] != vals[1:], vals=vals2)

    # ---------------- TRY_ME 6
    step("TRY_ME 6: Grow from the tail control (Pose menu entry: operator called as the entry does, Action Grow), twice")
    ob = rig()
    cb = sorted([b for b in ob.data.bones if ".ctrl" in b.name], key=lambda b: b.head_local.z)
    tipname = max(cb, key=lambda b: (b.head_local - cb[0].head_local).length).name
    ctrl_names = [b.name for b in cb]
    for pbx in ob.pose.bones:
        pbx.select = pbx.name == tipname
    ob.data.bones.active = ob.data.bones[tipname]
    with override():
        bpy.ops.ed.undo_push(message="r2: select tip control")
        bpy.ops.armature.bfa_quick_bendy_bone('INVOKE_DEFAULT', True, action='GROW')
    yield sleep(1.0)
    with override():
        bpy.ops.armature.bfa_quick_bendy_bone('INVOKE_DEFAULT', True, action='GROW')
    yield sleep(1.0)
    sg = state()
    check("6: two grows add two units sharing controls (3 + 2 = 5 bendy, 4 + 2 = 6 controls)", sg["bendy"] == 5 and sg["ctrls"] == 6, s=short(sg))
    shot("11_after_grow")

    # ---------------- TRY_ME 7
    step("TRY_ME 7: Remove with one control selected (entry called as the menu does), then with everything selected")
    ob = rig()
    for pbx in ob.pose.bones:
        pbx.select = pbx.name == ctrl_names[1]
    with override():
        bpy.ops.ed.undo_push(message="r2: one control")
        try:
            rr = bpy.ops.armature.bfa_quick_bendy_remove('INVOKE_DEFAULT', True)
        except RuntimeError as e:
            rr = "error: " + str(e)[:120]
    yield sleep(0.8)
    ob = rig()
    s7 = state()
    check("7: one control alone removes nothing", s7["bendy"] == 5, result=str(rr))
    shot("12_remove_one_control_message")
    for pbx in ob.pose.bones:
        pbx.select = True
    with override():
        bpy.ops.ed.undo_push(message="r2: select all")
        rr = bpy.ops.armature.bfa_quick_bendy_remove('INVOKE_DEFAULT', True)
    yield sleep(1.0)
    s8 = state()
    check("7: Remove with everything selected gives plain bones, mesh bound and at rest", s8["bendy"] == 0 and s8["cons"] == 0 and s8["mesh_move"] < 1e-4, s=short(s8))

    # ---------------- TRY_ME 8
    step("TRY_ME 8: key the plain chain in Pose Mode (I key), frames 1 and 20")
    ob = rig()
    plain = [b.name for b in ob.data.bones]
    import random
    rnd = random.Random(2)
    for f in (1, 20):
        bpy.context.scene.frame_set(f)
        ob = rig()
        for n in plain:
            pbx = ob.pose.bones[n]
            pbx.rotation_mode = 'XYZ'
            pbx.rotation_euler = (0, 0, 0) if f == 1 else (rnd.uniform(-.35, .35), 0, rnd.uniform(-.35, .35))
            pbx.select = True
        with override():
            bpy.ops.ed.undo_push(message="r2: pose for key")
        yield sleep(0.4)
        key('I'); yield sleep(0.8)
    ob = rig()
    fcs_n = len(ob.animation_data.action.fcurves) if ob.animation_data and ob.animation_data.action and hasattr(ob.animation_data.action, "fcurves") else None
    if fcs_n is None:
        from bpy_extras import anim_utils
        ad = ob.animation_data
        cb = anim_utils.action_get_channelbag_for_slot(ad.action, ad.action_slot) if ad and ad.action else None
        fcs_n = len(cb.fcurves) if cb else 0
    check("8: I inserted keys on the plain chain", fcs_n > 0, fcurves=fcs_n)
    bpy.context.scene.frame_set(20)
    yield sleep(0.4)
    V20 = None
    dg = bpy.context.evaluated_depsgraph_get(); me = mesh().evaluated_get(dg).data
    V20 = np.empty(len(me.vertices) * 3); me.vertices.foreach_get('co', V20)
    bpy.context.scene.frame_set(1)
    step("8: key 2 to Edit Mode (Bforartists keymap; Tab toggles the overlays), A to select all, Armature menu > Quick Bendy Bone (accelerator Q)")
    key('TWO'); yield sleep(0.8)
    OUT["mode_after_key_2"] = rig().mode
    key('A'); yield sleep(0.6)
    nb_before = state()
    with override():
        bpy.ops.wm.call_menu(name='VIEW3D_MT_edit_armature')
    yield sleep(0.8)
    key('Q'); yield sleep(1.5)
    s9 = state(); op = lastop()
    OUT["step8_entry"] = dict(op=op.bl_idname if op else None, action=getattr(op.properties, "action", None) if op else None,
                              done=getattr(op.properties, "done_action", None) if op else None, state=short(s9))
    converted = all(n not in s9["names"] for n in plain)
    check("8: the menu entry CONVERTS the selected keyed chain (after the Grow of step 6)", converted, action=OUT["step8_entry"]["action"], done=OUT["step8_entry"]["done"], s=short(s9))
    r = hud()
    if r is not None and r.width > 3:
        if r.height < 60:
            click(r.x + 60, r.y + r.height - 10); yield sleep(0.8); move(*centre()); yield sleep(0.3)
    shot("13_step8_after_menu_redo_panel")
    if converted:
        step("8: Units > Per Bone (drop-down click, letter P)")
        yield from pick_units('P')
        sp = state()
        bpy.context.scene.frame_set(20); yield sleep(0.5)
        dg = bpy.context.evaluated_depsgraph_get(); me = mesh().evaluated_get(dg).data
        Vp = np.empty(len(me.vertices) * 3); me.vertices.foreach_get('co', Vp)
        d = float(np.abs(Vp - V20).max()) if len(Vp) == len(V20) else -1
        check("8: Per Bone: the animation plays on the controls (mesh at frame 20 close to before)", sp["bendy"] == len(plain) and 0 <= d < 0.1, frame20_max_axis_diff_m=d, s=short(sp))
        shot("14_step8_per_bone_frame20")
        bpy.context.scene.frame_set(1); yield sleep(0.3)
        step("8: Units > One (drop-down click, letter O): the report line should say the keys are lost")
        yield from pick_units('O')
        so = state()
        check("8: Units One redone", so["bendy"] == 1, s=short(so))
        shot("15_step8_units_one_status_bar")
    # all reports of the window, in order
    with override():
        try:
            bpy.ops.ui.reports_to_textblock()
            t = [t for t in bpy.data.texts if t.name.startswith("Recent Reports")]
            OUT["reports"] = t[-1].as_string().splitlines()[-40:] if t else []
        except Exception as e:
            OUT["reports"] = ["error " + str(e)]
    OUT["survived"] = True


def run():
    gen = test(); st = dict(wait=None)

    def finish():
        OUT["elapsed_s"] = round(perf() - T0, 1)
        OUT["all_ok"] = all(c["ok"] for c in OUT["checks"]) and "error" not in OUT
        json.dump(OUT, open(os.path.join(R2, "results", "live_%s.json" % TAG), "w"), indent=1, default=str)
        log("RESULT survived=%s all_ok=%s" % (OUT.get("survived"), OUT["all_ok"]))
        try:
            bpy.ops.wm.quit_blender()
        except Exception:
            os._exit(0)

    def tick():
        if perf() - T0 > 170:
            OUT["error"] = "time limit 170 s"; finish(); return None
        if st["wait"] is not None:
            if perf() < st["wait"]:
                return 0.02
            st["wait"] = None
        try:
            r = next(gen)
        except StopIteration:
            finish(); return None
        except Exception:
            OUT["error"] = traceback.format_exc(); log(OUT["error"]); finish(); return None
        if r and r[0] == "sleep":
            st["wait"] = perf() + r[1]
        return 0.02
    bpy.app.timers.register(tick, first_interval=1.5, persistent=True)


run()
