"""Review of #7292: one self-quitting test window that runs ONE undo scenario a few times (simulated events).

Started only by run_win.ps1 (own PID, watchdog, private settings). Args after "--":
  <scenario> <reps> <tag> <addon_dir or ->
Scenarios:
  builtin_redo     Edit Mode, Subdivide (built-in) through the same redo-panel and undo sequence as the operators
  minobj           an Object Mode operator that links a new collection (min_ops.py), same sequence
  builtin_pose     Edit Mode, Subdivide (built-in), Ctrl+Tab-like switch to Pose Mode, then Ctrl+Z / Ctrl+Shift+Z
  min:<flags>:<start>:<end>   the minimal operator of min_ops.py (no add-on), started in <start> mode, ending in <end>
  qb:<start>:<action>         the Quick Bendy Bone add-on from <addon_dir>, started in EDIT or POSE mode
Each repetition: reopen a fresh copy of the file (empty undo history), set the mode and the selection with undo pushes
(as the UI does), call the operator with an undo push (as a menu call does), then REAL key events: Ctrl+Z, Ctrl+Shift+Z,
a redo-panel change (the last operator's properties changed, then the same repeat call the redo panel makes), Ctrl+Z again.
After every step the depsgraph is evaluated and the state is compared with the expected one. Every step is logged and
flushed BEFORE it runs, so after a crash the log shows the step that crashed."""
import sys, os, json, time, traceback
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
REV = os.path.dirname(HERE)
import bpy
import numpy as np

argv = sys.argv[sys.argv.index("--") + 1:]
SCEN, REPS, TAG, ADDON = argv[0], int(argv[1]), argv[2], argv[3]
# "np-" prefix: NO undo pushes for the mode, the selection and the operator call (how the earlier live test called them)
# "click-" prefix: first one real left click on empty viewport space in Object Mode (pushes a "Select" undo step, as
# the earlier live test did by clicking where a splash screen was expected)
CLICK = SCEN.startswith("click-")
if CLICK:
    SCEN = SCEN[6:]
# "slider-" prefix: after the operator, the sidebar Segments slider is moved (a WindowManager property: the UI pushes
# no undo step for it, exactly as here), then Ctrl+Z
# "look-" prefix: in the first repetition, frame the chain, open the redo panel with a real click and take pictures of it,
# pose a bent chain with the controls and take a picture; in every repetition also run Copy to Selected
# (armature.bfa_quick_bendy_edit) with an undo push and check that Ctrl+Z takes it back
LOOK = SCEN.startswith("look-")
if LOOK:
    SCEN = SCEN[5:]
SLIDER = SCEN.startswith("slider-")
if SLIDER:
    SCEN = SCEN[7:]
NOPUSH = SCEN.startswith("np-")
if NOPUSH:
    SCEN = SCEN[3:]
PUSH = not NOPUSH
# "npop-" prefix: mode and selection WITH undo pushes, only the operator call WITHOUT one (a script calling bpy.ops
# with the default undo=False), then real Ctrl+Z: the undo history no longer matches the data
NOPUSH_OP = SCEN.startswith("npop-")
if NOPUSH_OP:
    SCEN = SCEN[5:]
    NOPUSH = True
BLEND = bpy.data.filepath
LOG = open(os.path.join(REV, "logs", "win_%s.log" % TAG), "w")
OUT = dict(tag=TAG, scenario=SCEN, reps=REPS, addon=ADDON, blender=bpy.app.version_string, build=bpy.app.build_hash.decode(),
           steps=[], checks=[])
perf = time.perf_counter
T0 = perf()


def log(*a):
    s = "%7.2f " % (perf() - T0) + " ".join(str(x) for x in a)
    LOG.write(s + "\n"); LOG.flush(); print(s, flush=True)


def check(name, ok, **kw):
    OUT["checks"].append(dict(name=name, ok=bool(ok), **kw))
    log("CHECK", "PASS" if ok else "FAIL", name, json.dumps(kw, default=str)[:400])


def win():
    return bpy.context.window_manager.windows[0]


def area3d():
    for a in win().screen.areas:
        if a.type == 'VIEW_3D':
            return a
    raise RuntimeError("no 3D view")


def wregion(a):
    return [r for r in a.regions if r.type == 'WINDOW'][0]


def override():
    a = area3d()
    return bpy.context.temp_override(window=win(), area=a, region=wregion(a), screen=win().screen)


def key(k, ctrl=False, shift=False):
    a = area3d(); r = wregion(a)
    x, y = r.x + r.width // 2, r.y + r.height // 2
    win().event_simulate(type='MOUSEMOVE', value='NOTHING', x=x, y=y)
    win().event_simulate(type=k, value='PRESS', x=x, y=y, ctrl=ctrl, shift=shift)
    win().event_simulate(type=k, value='RELEASE', x=x, y=y, ctrl=ctrl, shift=shift)


def rig():
    return bpy.data.objects["Rig"]


def state():
    ob = rig()
    if ob.mode == 'EDIT':
        names = sorted(eb.name for eb in ob.data.edit_bones)
    else:
        names = sorted(b.name for b in ob.data.bones)
    cons = sum(len(pb.constraints) for pb in ob.pose.bones) if ob.pose else -1
    meshes = [m for m in bpy.data.objects if m.type == 'MESH' and any(md.type == 'ARMATURE' for md in m.modifiers)]
    groups = sorted(g.name for m in meshes for g in m.vertex_groups)
    # full evaluation, the same as the window's redraw does, and read the evaluated pose and mesh
    dg = bpy.context.evaluated_depsgraph_get()
    ev = ob.evaluated_get(dg)
    npb = len(ev.pose.bones) if ev.pose else -1
    mx = 0.0
    for m in meshes:
        me = m.evaluated_get(dg).data
        V = np.empty(len(me.vertices) * 3); me.vertices.foreach_get('co', V)
        V0 = np.empty(len(m.data.vertices) * 3); m.data.vertices.foreach_get('co', V0)
        if len(V) == len(V0):
            mx = max(mx, float(np.abs(V - V0).max()))
    return dict(mode=ob.mode, nbones=len(names), names=names, cons=cons, groups=groups, eval_pose_bones=npb, mesh_move=round(mx, 6))


def same(a, b):
    return a["names"] == b["names"] and a["cons"] == b["cons"] and a["groups"] == b["groups"]


def short(s):
    return {k: v for k, v in s.items() if k not in ("names", "groups")} | dict(ngroups=len(s["groups"]))


def sleep(s):
    return ("sleep", s)


def step(name):
    OUT["steps"].append(name); log("STEP", name)


def do_click():
    if CLICK:
        ob = rig()
        a = area3d(); r = wregion(a)
        x, y = r.x + 40, r.y + 40
        win().event_simulate(type='MOUSEMOVE', value='NOTHING', x=x, y=y)
        win().event_simulate(type='LEFTMOUSE', value='PRESS', x=x, y=y)
        win().event_simulate(type='LEFTMOUSE', value='RELEASE', x=x, y=y)
        log("clicked empty viewport at", x, y, "mode", ob.mode)


def prepare(start):
    """Mode and selection with undo pushes (unless "np-"), as clicks in the UI would make them."""
    ob = rig()
    for o in bpy.context.view_layer.objects:
        o.select_set(False)
    bpy.context.view_layer.objects.active = ob
    ob.select_set(True)
    with override():
        if PUSH:
            bpy.ops.ed.undo_push(message="review: select rig")
        bpy.ops.object.mode_set('EXEC_DEFAULT', PUSH, mode=start)
        if start == 'OBJECT':
            pass
        elif start == 'EDIT':
            bpy.ops.armature.select_all('EXEC_DEFAULT', PUSH, action='SELECT')
            tip = [eb for eb in ob.data.edit_bones if not eb.children][-1]
            ob.data.edit_bones.active = tip
        else:
            bpy.ops.pose.select_all('EXEC_DEFAULT', PUSH, action='SELECT')
            tip = [b for b in ob.data.bones if not b.children][-1]
            ob.data.bones.active = tip
        if PUSH:
            bpy.ops.ed.undo_push(message="review: active tip")


def call_op():
    kind = SCEN.split(":")[0]
    with override():
        if kind == "builtin_redo":
            return bpy.ops.armature.subdivide('INVOKE_DEFAULT', not NOPUSH, number_cuts=1)
        if kind == "minobj":
            return bpy.ops.object.review_min_coll('INVOKE_DEFAULT', not NOPUSH)
        if kind == "min":
            _, flags, start, end = SCEN.split(":")
            return bpy.ops.armature.review_min_bones('INVOKE_DEFAULT', not NOPUSH, flags=flags, end_mode=end)
        _, start, action = SCEN.split(":")
        kw = dict(action=action, units='COUNT', unit_count=3, segments_mode='AUTO', handle_type='TANGENT', controls=True,
                  stretch=True, keep_volume=False, keep_weights=True, grow_from='TAIL', grow_length=0.0, ease_in=1.0, ease_out=1.0,
                  control_length=0.15)
        return bpy.ops.armature.bfa_quick_bendy_bone('INVOKE_DEFAULT', not NOPUSH, **kw)


def redo_change(variant=0):
    """What the redo panel does when a value changes: the last operator's property is set and the operator is repeated
    through the undo system (ED_undo_operator_repeat, which ed.undo_redo calls too)."""
    wm = bpy.context.window_manager
    op = wm.operators[-1] if len(wm.operators) else None
    log("last operator:", op.bl_idname if op else None)
    kind = SCEN.split(":")[0]
    if op is not None and kind == "builtin_redo":
        op.properties.number_cuts = 2 if variant == 0 else 3
    if op is not None and kind == "qb":
        action = SCEN.split(":")[2]
        if action == 'GROW':
            op.properties.segments_mode = 'FIXED'
            op.properties.segments = 16 if variant == 0 else 4
        else:
            if variant == 0:
                op.properties.units = 'PER_BONE'
            else:
                op.properties.units = 'COUNT'
                op.properties.unit_count = 2
                op.properties.controls = True
    # undo=True: without it a Python call raises the undo depth, the repeated operator then pushes NO undo step and the
    # history no longer matches the data (the first version of this script did that; its second-change results were void)
    with override():
        return bpy.ops.ed.undo_redo('EXEC_DEFAULT', True)


def scenario_ops(rep):
    start = 'EDIT' if SCEN == "builtin_redo" else 'OBJECT' if SCEN.startswith("minobj") else (SCEN.split(":")[2] if SCEN.startswith("min") else SCEN.split(":")[1])
    if CLICK:
        step("rep %d click" % rep); do_click(); yield sleep(0.8)
    step("rep %d prepare %s" % (rep, start)); prepare(start); yield sleep(0.6)
    if LOOK and rep == 0:
        frame_chain(); yield sleep(0.6)
    s0 = state(); log("S0", short(s0))
    step("rep %d operator" % rep); r = call_op(); yield sleep(1.0)
    s1 = state(); log("S1", short(s1), r)
    check("rep %d operator finished" % rep, 'FINISHED' in r, s1=short(s1))
    if rep == 0:
        shot("after_op")
    if LOOK and rep == 0:
        yield from open_hud()
        shot("redo_panel_open")
        if SCEN.split(":")[-1] in ('CONVERT', 'AUTO') and start in ('EDIT', 'POSE'):
            yield from click_units_per_bone()
            s1b = state(); log("S1b after real clicks in the redo panel (Units: Per Bone)", short(s1b))
            check("rep 0 real clicks in the redo panel (Units: Per Bone) redo the operator", s1b["nbones"] == 25, s1b=short(s1b))
            shot("redo_panel_after_click")
    if SLIDER:
        ob = rig()
        bendy = [b.name for b in ob.data.bones if b.bbone_segments > 1]
        log("selected bendy bones before the slider:", [n for n in bendy if ob.pose.bones[n].select])
        step("rep %d sidebar slider Segments = 6 (no undo push, as in the UI)" % rep)
        with override():
            bpy.context.window_manager.bfa_quick_bendy.segments = 6
        yield sleep(0.8)
        log("segments after slider:", {n: ob.data.bones[n].bbone_segments for n in bendy})
        for i in range(3):
            step("rep %d Ctrl+Z %d after the slider" % (rep, i + 1)); key('Z', ctrl=True); yield sleep(1.2)
            st = state(); log("U", short(st))
            ob = rig()
            log("segments:", {b.name: b.bbone_segments for b in ob.data.bones if b.bbone_segments > 1})
        for m in ('POSE', 'OBJECT', 'EDIT', 'POSE'):
            step("rep %d mode %s" % (rep, m))
            with override():
                bpy.ops.object.mode_set('EXEC_DEFAULT', True, mode=m)
            yield sleep(0.8); log("M", short(state()))
        for _ in range(3):
            step("rep %d Ctrl+Shift+Z" % rep); key('Z', ctrl=True, shift=True); yield sleep(1.0); log("R", short(state()))
        return
    if NOPUSH:
        step("rep %d Ctrl+Z (no undo pushes before)" % rep); key('Z', ctrl=True); yield sleep(1.2)
        log("U1", short(state()))
        step("rep %d Ctrl+Shift+Z" % rep); key('Z', ctrl=True, shift=True); yield sleep(1.2)
        log("R1", short(state()))
        if NOPUSH_OP:
            # what a user does next: change mode (Ctrl+Tab / Tab), undo again
            for m in ('POSE', 'OBJECT', 'EDIT', 'POSE'):
                step("rep %d mode %s" % (rep, m))
                with override():
                    bpy.ops.object.mode_set('EXEC_DEFAULT', True, mode=m)
                yield sleep(0.8); log("M", short(state()))
            for _ in range(3):
                step("rep %d Ctrl+Z" % rep); key('Z', ctrl=True); yield sleep(1.0); log("U", short(state()))
        return
    # the redo panel is only there right after the operator: change it twice (as a user tries values)
    step("rep %d redo panel change 1" % rep); rr = redo_change(0); yield sleep(1.2)
    s2 = state(); log("S2", short(s2), rr)
    check("rep %d redo panel change 1 ran" % rep, 'FINISHED' in rr, s2=short(s2))
    if rep == 0:
        shot("after_redo_change")
    step("rep %d redo panel change 2" % rep); rr = redo_change(1); yield sleep(1.2)
    s3 = state(); log("S3", short(s3), rr)
    if LOOK and rep == 0:
        shot("after_redo_change_2")
    check("rep %d redo panel change 2 ran" % rep, 'FINISHED' in rr, s3=short(s3))
    step("rep %d Ctrl+Z" % rep); key('Z', ctrl=True); yield sleep(1.2)
    u1 = state(); log("U1", short(u1))
    check("rep %d Ctrl+Z gives the state before the operator" % rep, same(u1, s0), u1=short(u1), s0=short(s0))
    step("rep %d Ctrl+Shift+Z" % rep); key('Z', ctrl=True, shift=True); yield sleep(1.2)
    r1 = state(); log("R1", short(r1))
    check("rep %d Ctrl+Shift+Z gives the last redo-panel result" % rep, same(r1, s3), r1=short(r1), s3=short(s3))
    nops = len(bpy.context.window_manager.operators)
    log("operators in the redo list after Ctrl+Shift+Z:", nops)
    OUT.setdefault("redo_list_after_redo", []).append(nops)
    step("rep %d Ctrl+Z again" % rep); key('Z', ctrl=True); yield sleep(1.2)
    u2 = state(); log("U2", short(u2))
    check("rep %d Ctrl+Z again gives the state before the operator" % rep, same(u2, s0), u2=short(u2), s0=short(s0))
    step("rep %d Ctrl+Z twice more, Ctrl+Shift+Z three times" % rep)
    for _ in range(2):
        key('Z', ctrl=True); yield sleep(0.8); log("U", short(state()))
    for _ in range(3):
        key('Z', ctrl=True, shift=True); yield sleep(0.8); log("R", short(state()))
    s4 = state()
    check("rep %d back at the last result after 3 undo and 3 redo" % rep, same(s4, s3), s4=short(s4), s3=short(s3))
    if start == 'OBJECT':
        return
    if LOOK:
        yield from copy_to_selected_and_undo(rep)
    if LOOK and rep == 0:
        yield from bent_pose_picture()
    step("rep %d operator again on the result" % rep)
    with override():
        if rig().mode != 'EDIT':
            bpy.ops.object.mode_set('EXEC_DEFAULT', True, mode='EDIT')
        bpy.ops.armature.select_all('EXEC_DEFAULT', True, action='SELECT')
    yield sleep(0.5)
    try:
        r = call_op()
    except RuntimeError as e:          # the patched add-on refuses a second explicit Convert of a converted chain
        r = "refused: %s" % e
    yield sleep(1.0)
    s5 = state(); log("S5 (second call)", short(s5), r)
    step("rep %d Ctrl+Z after the second call" % rep); key('Z', ctrl=True); yield sleep(1.2)
    log("U5", short(state()))


def frame_chain():
    a = area3d()
    with override():
        bpy.ops.view3d.view_axis(type='FRONT')
        bpy.ops.view3d.view_selected()
    a.spaces.active.region_3d.view_distance *= 1.3
    rig().show_in_front = True


def open_hud():
    """One real left click on the header of the redo panel (Adjust Last Operation) to open it."""
    a = area3d()
    hud = [r for r in a.regions if r.type == 'HUD']
    if not hud or hud[0].width < 2:
        log("no redo panel region"); return
    r = hud[0]
    x, y = r.x + min(60, r.width // 2), r.y + r.height - 10
    log("redo panel region", r.x, r.y, r.width, r.height, "click", x, y)
    win().event_simulate(type='MOUSEMOVE', value='NOTHING', x=x, y=y)
    win().event_simulate(type='LEFTMOUSE', value='PRESS', x=x, y=y)
    win().event_simulate(type='LEFTMOUSE', value='RELEASE', x=x, y=y)
    yield sleep(0.8)
    r = [q for q in area3d().regions if q.type == 'HUD'][0]
    log("redo panel region after click", r.x, r.y, r.width, r.height)
    win().event_simulate(type='MOUSEMOVE', value='NOTHING', x=a.x + a.width // 2, y=a.y + a.height // 2)
    yield sleep(0.4)


def click_units_per_bone():
    """Real clicks in the opened redo panel: open the Units menu (first row), pick Per Bone (second item)."""
    r = [q for q in area3d().regions if q.type == 'HUD'][0]
    x, y = r.x + 126, r.y + r.height - 43
    log("click Units menu at", x, y, "region", r.x, r.y, r.width, r.height)
    win().event_simulate(type='MOUSEMOVE', value='NOTHING', x=x, y=y)
    yield sleep(0.3)
    win().event_simulate(type='LEFTMOUSE', value='PRESS', x=x, y=y)
    win().event_simulate(type='LEFTMOUSE', value='RELEASE', x=x, y=y)
    yield sleep(0.8)
    shot("redo_panel_units_menu")
    x2, y2 = r.x + 151, y - 45
    log("click Per Bone at", x2, y2)
    win().event_simulate(type='MOUSEMOVE', value='NOTHING', x=x2, y=y2)
    yield sleep(0.3)
    win().event_simulate(type='LEFTMOUSE', value='PRESS', x=x2, y=y2)
    win().event_simulate(type='LEFTMOUSE', value='RELEASE', x=x2, y=y2)
    yield sleep(1.5)


def copy_to_selected_and_undo(rep):
    """Pose Mode, all bendy bones selected, one active: Copy to Selected (the edit operator) with Segments 3, then Ctrl+Z."""
    ob = rig()
    with override():
        if ob.mode != 'POSE':
            bpy.ops.object.mode_set('EXEC_DEFAULT', True, mode='POSE')
        bendy = [b.name for b in ob.data.bones if b.bbone_segments > 1]
        for pb in ob.pose.bones:
            pb.select = pb.name in bendy
        ob.data.bones.active = ob.data.bones[bendy[0]]
        bpy.ops.ed.undo_push(message="review: select bendy bones")
    yield sleep(0.5)
    before = {n: ob.data.bones[n].bbone_segments for n in bendy}
    step("rep %d Copy to Selected, Segments 3" % rep)
    with override():
        r = bpy.ops.armature.bfa_quick_bendy_edit('INVOKE_DEFAULT', True, segments=3, ease_in=0.5, ease_out=1.5)
    yield sleep(0.8)
    ob = rig()
    mid = {n: ob.data.bones[n].bbone_segments for n in bendy}
    step("rep %d Ctrl+Z after Copy to Selected" % rep); key('Z', ctrl=True); yield sleep(1.0)
    ob = rig()
    after = {n: ob.data.bones[n].bbone_segments for n in bendy if n in ob.data.bones}
    check("rep %d Copy to Selected is one undo step" % rep, all(v == 3 for v in mid.values()) and after == before,
          result=str(r), before=before, set_to=mid, after_undo=after)


def bent_pose_picture():
    """Bend the chain with its controls (an undo push, as a transform would make), redraw, take the picture."""
    ob = rig()
    with override():
        if ob.mode != 'POSE':
            bpy.ops.object.mode_set('EXEC_DEFAULT', True, mode='POSE')
    ctrls = sorted([b.name for b in ob.data.bones if not b.use_deform], key=lambda n: ob.data.bones[n].head_local.z)
    import math
    for i, n in enumerate(ctrls[1:], 1):
        pb = ob.pose.bones[n]
        pb.rotation_mode = 'XYZ'
        pb.rotation_euler = (0.0, math.radians(-25.0), 0.0)
    last = ob.pose.bones[ctrls[-1]]
    last.location = (0.0, 0.25, 0.0)
    for pb in ob.pose.bones:
        pb.select = pb.name == ctrls[-1]
    ob.data.bones.active = ob.data.bones[ctrls[-1]]
    with override():
        bpy.ops.ed.undo_push(message="review: bend")
        bpy.ops.wm.redraw_timer(type='DRAW_WIN_SWAP', iterations=1)
    yield sleep(1.0)
    st = state(); log("bent", short(st))
    check("bent pose moves the mesh", st["mesh_move"] > 0.1, mesh_move=st["mesh_move"])
    with override():
        bpy.ops.wm.redraw_timer(type='DRAW_WIN_SWAP', iterations=1)
    yield sleep(0.5)
    shot("bent_pose")


def scenario_builtin(rep):
    if CLICK:
        step("rep %d click" % rep); do_click(); yield sleep(0.8)
    step("rep %d prepare EDIT" % rep); prepare('EDIT'); yield sleep(0.6)
    s0 = state(); log("S0", short(s0))
    step("rep %d subdivide" % rep)
    with override():
        r = bpy.ops.armature.subdivide('INVOKE_DEFAULT', not NOPUSH, number_cuts=1)
    yield sleep(1.0)
    s1 = state(); log("S1", short(s1), r)
    step("rep %d to Pose Mode" % rep)
    with override():
        bpy.ops.object.mode_set('EXEC_DEFAULT', not NOPUSH, mode='POSE')
    yield sleep(1.0)
    s1p = state(); log("S1p", short(s1p))
    step("rep %d Ctrl+Z" % rep); key('Z', ctrl=True); yield sleep(1.2)
    u1 = state(); log("U1", short(u1))
    step("rep %d Ctrl+Z" % rep); key('Z', ctrl=True); yield sleep(1.2)
    u2 = state(); log("U2", short(u2))
    check("rep %d two Ctrl+Z give the state before Subdivide" % rep, same(u2, s0), u2=short(u2), s0=short(s0))
    step("rep %d Ctrl+Shift+Z x2" % rep)
    for _ in range(2):
        key('Z', ctrl=True, shift=True); yield sleep(1.0)
    r2 = state(); log("R2", short(r2))
    check("rep %d redo gives the subdivided pose state" % rep, same(r2, s1p), r2=short(r2))
    step("rep %d Ctrl+Z x3" % rep)
    for _ in range(3):
        key('Z', ctrl=True); yield sleep(1.0); log("U", short(state()))


def shot(name):
    p = os.path.join(REV, "screens", "%s_%s.png" % (TAG, name))
    with override():
        bpy.ops.screen.screenshot(filepath=p)
    log("screenshot", p)


def test():
    key('ESC'); yield sleep(0.5)
    if SCEN.startswith("min"):
        sys.path.insert(0, HERE)
        import min_ops
        min_ops.register()
    elif SCEN.startswith("qb"):
        sys.path.insert(0, os.path.dirname(ADDON))
        import importlib
        qb = importlib.import_module(os.path.basename(ADDON))
        qb.register()
        log("add-on loaded from", qb.__file__)
    a = area3d()
    a.spaces.active.shading.type = 'SOLID'
    for rep in range(REPS):
        if rep > 0:
            step("rep %d reopen the file" % rep)
            bpy.ops.wm.open_mainfile(filepath=BLEND, load_ui=False)
            yield sleep(1.0)
        gen = scenario_builtin(rep) if SCEN == "builtin_pose" else scenario_ops(rep)
        yield from gen
    OUT["survived"] = True


def run():
    gen = test(); st = dict(wait=None)

    def finish():
        OUT["elapsed_s"] = round(perf() - T0, 1)
        OUT["all_ok"] = all(c["ok"] for c in OUT["checks"]) and "error" not in OUT
        json.dump(OUT, open(os.path.join(REV, "results", "win_%s.json" % TAG), "w"), indent=1, default=str)
        log("RESULT survived=%s all_ok=%s" % (OUT.get("survived"), OUT["all_ok"]))
        try:
            bpy.ops.wm.quit_blender()
        except Exception:
            os._exit(0)

    def tick():
        if perf() - T0 > 200:
            OUT["error"] = "time limit 200 s"; finish(); return None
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
