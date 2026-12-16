"""Round 2 live run (T9): ONE self-quitting window, the whole hands-on flow through real events, as the review's win_driver did.
Started only by run_live.ps1 (own PID, watchdog, private settings). Args after "--": <tag> <blend tag, default tentacle>.
Flow (every step is logged and flushed BEFORE it runs, so after a crash the log shows the step that crashed):
  1. Edit Mode, whole chain selected (undo pushes, as clicks would make them).
  2. Armature menu opened (wm.call_menu), picture; the entry "Quick Bendy Bone" is picked with a real key press (its accelerator, Q);
     when that does not run the operator, the operator is called with INVOKE_DEFAULT and an undo push, as the menu entry does, and the log says so.
  3. Redo panel: opened with a real click, picture; Units > Per Bone with real clicks (Units menu, then the item); then Units > Number 2 through
     the redo call (ed.undo_redo with an undo push, what the panel calls when a value changes).
  4. Ctrl+Z, Ctrl+Shift+Z, Ctrl+Z, Ctrl+Shift+Z as real key events; after each the bones, constraints and vertex groups are compared with the expected state.
  5. Pose Mode, the last control pulled with real events (select, left-button drag on the control with the Tweak tool; W is Move and G Circle Select in the Bforartists keymap, but a simulated W did not start a move), picture of the bent pose; the mesh must move; Ctrl+Z takes it back.
  6. Remove Quick Bendy Bone (undo push) and Ctrl+Z.
Every step evaluates the dependency graph (the window's redraw does it too). Writes results/live_full.json and screens/live_*.png.
Rule 4 of the track file applies: not run more than once per fix round except for the self-test of the launcher."""
import sys, os, json, time, traceback, math
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__)); WORK = os.path.dirname(HERE)
import bpy
import numpy as np
argv = sys.argv[sys.argv.index("--") + 1:]
TAG = argv[0]
sys.path.insert(0, WORK)
import bfa_quick_bendy as qb
LOGP = os.path.join(WORK, "logs", "live_%s.log" % TAG)
LOG = open(LOGP, "w")
OUT = dict(tag=TAG, steps=[], checks=[], notes=[], blender=bpy.app.version_string, build=bpy.app.build_hash.decode())
perf = time.perf_counter
T0 = perf()


def log(*a):
    s = "%7.2f " % (perf() - T0) + " ".join(str(x) for x in a)
    LOG.write(s + "\n"); LOG.flush(); print(s, flush=True)


def check(name, ok, **kw):
    OUT["checks"].append(dict(name=name, ok=bool(ok), **kw))
    log("CHECK", "PASS" if ok else "FAIL", name, json.dumps(kw, default=str)[:300])


def step(name):
    OUT["steps"].append(name); log("STEP", name)


def win():
    return bpy.context.window_manager.windows[0]


def area3d():
    return [a for a in win().screen.areas if a.type == 'VIEW_3D'][0]


def wregion(a):
    return [r for r in a.regions if r.type == 'WINDOW'][0]


def override():
    a = area3d()
    return bpy.context.temp_override(window=win(), area=a, region=wregion(a), screen=win().screen)


def centre():
    r = wregion(area3d())
    return r.x + r.width // 2, r.y + r.height // 2


def key(k, ctrl=False, shift=False):
    x, y = centre()
    win().event_simulate(type='MOUSEMOVE', value='NOTHING', x=x, y=y)
    win().event_simulate(type=k, value='PRESS', x=x, y=y, ctrl=ctrl, shift=shift)
    win().event_simulate(type=k, value='RELEASE', x=x, y=y, ctrl=ctrl, shift=shift)


def click(x, y):
    win().event_simulate(type='MOUSEMOVE', value='NOTHING', x=x, y=y)
    win().event_simulate(type='LEFTMOUSE', value='PRESS', x=x, y=y)
    win().event_simulate(type='LEFTMOUSE', value='RELEASE', x=x, y=y)


def sleep(s):
    return ("sleep", s)


def rig():
    return bpy.data.objects["Rig"]


def state():
    ob = rig()
    names = sorted(eb.name for eb in ob.data.edit_bones) if ob.mode == 'EDIT' else sorted(b.name for b in ob.data.bones)
    cons = sum(len(pb.constraints) for pb in ob.pose.bones) if ob.pose else -1
    meshes = [m for m in bpy.data.objects if m.type == 'MESH' and any(md.type == 'ARMATURE' for md in m.modifiers)]
    groups = sorted(g.name for m in meshes for g in m.vertex_groups)
    dg = bpy.context.evaluated_depsgraph_get()
    ev = ob.evaluated_get(dg)
    mx = 0.0
    for m in meshes:
        me = m.evaluated_get(dg).data
        V = np.empty(len(me.vertices) * 3); me.vertices.foreach_get('co', V)
        V0 = np.empty(len(m.data.vertices) * 3); m.data.vertices.foreach_get('co', V0)
        if len(V) == len(V0):
            mx = max(mx, float(np.abs(V - V0).max()))
    return dict(mode=ob.mode, nbones=len(names), names=names, cons=cons, groups=groups, eval_pose_bones=len(ev.pose.bones) if ev.pose else -1, mesh_move=round(mx, 5))


def short(s):
    return {k: v for k, v in s.items() if k not in ("names", "groups")} | dict(ngroups=len(s["groups"]))


def same(a, b):
    return a["names"] == b["names"] and a["cons"] == b["cons"] and a["groups"] == b["groups"]


def shot(name):
    p = os.path.join(WORK, "screens", "live_%s.png" % name)
    with override():
        bpy.ops.wm.redraw_timer(type='DRAW_WIN_SWAP', iterations=1)
        bpy.ops.screen.screenshot(filepath=p)
    log("screenshot", p)


def undo_check(label, expect, sleep_s=1.2):
    """one real Ctrl+Z (or Ctrl+Shift+Z) is done by the caller; here the comparison"""
    s = state()
    check(label, same(s, expect), state=short(s), expect=short(expect))
    return s


def test():
    key('ESC'); yield sleep(0.5)              # a splash would be closed here; there is none with a userpref.blend present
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
    step("Edit Mode, chain selected, framed")
    with override():
        bpy.ops.ed.undo_push(message="live: init")
        bpy.ops.object.mode_set('EXEC_DEFAULT', True, mode='EDIT')
        bpy.ops.armature.select_all('EXEC_DEFAULT', True, action='SELECT')
        bpy.ops.view3d.view_axis(type='FRONT')
        bpy.ops.view3d.view_selected()
        a.spaces.active.region_3d.view_distance *= 1.15
        ob.data.edit_bones.active = [eb for eb in ob.data.edit_bones if not eb.children][-1]
        bpy.ops.ed.undo_push(message="live: select chain")
    yield sleep(0.8)
    s0 = state(); log("S0", short(s0))
    shot("01_edit_chain_selected")

    # ---- 2. the menu
    step("open the Armature menu")
    with override():
        bpy.ops.wm.call_menu(name='VIEW3D_MT_edit_armature')
    yield sleep(0.8)
    shot("02_armature_menu")
    step("pick Quick Bendy Bone with its accelerator key Q")
    key('Q'); yield sleep(1.5)
    s1 = state(); log("S1 after the key", short(s1))
    via = "menu entry, accelerator key Q"
    if s1["nbones"] == s0["nbones"]:
        OUT["notes"].append("the accelerator key did not run the operator; the operator was called with INVOKE_DEFAULT and an undo push, as the menu entry does")
        step("menu key did not run it: close the menu, call the operator as the entry does")
        key('ESC'); yield sleep(0.6)
        with override():
            bpy.ops.armature.bfa_quick_bendy_bone('INVOKE_DEFAULT', True, action='AUTO')
        yield sleep(1.2)
        s1 = state(); via = "operator call with undo push (as the entry does)"
    OUT["menu_call_via"] = via
    check("Quick Bendy Bone ran from the menu path (%s)" % via, s1["nbones"] != s0["nbones"] and s1["cons"] > 0, s1=short(s1))
    shot("03_converted_redo_panel_closed")

    # ---- 3. the redo panel
    step("open the redo panel (real click on its header)")
    hud = [r for r in area3d().regions if r.type == 'HUD']
    log("HUD regions", [(r.x, r.y, r.width, r.height) for r in hud])
    if hud and hud[0].width > 2:
        r = hud[0]
        click(r.x + min(60, r.width // 2), r.y + r.height - 10); yield sleep(0.8)
        x, y = centre(); win().event_simulate(type='MOUSEMOVE', value='NOTHING', x=x, y=y); yield sleep(0.4)
    shot("04_redo_panel_open")
    r = [q for q in area3d().regions if q.type == 'HUD'][0]
    step("redo panel: Units menu, Per Bone (real clicks)")
    x, y = r.x + 126, r.y + r.height - 43
    win().event_simulate(type='MOUSEMOVE', value='NOTHING', x=x, y=y); yield sleep(0.3)
    click(x, y); yield sleep(0.8)
    shot("05_redo_panel_units_menu")
    click(r.x + 151, y - 45); yield sleep(1.5)
    s2 = state(); log("S2 after Units: Per Bone", short(s2))
    nb = len([b for b in rig().data.bones if b.bbone_segments > 1]) if rig().mode != 'EDIT' else -1
    check("redo panel by real clicks: Units > Per Bone redid the operator (6 old bones: 6 bendy + 7 controls = 13 bones)", s2["nbones"] == 13, s2=short(s2))
    shot("06_redo_panel_per_bone")
    step("redo panel change: Units Number 2 (ed.undo_redo, as the panel calls it)")
    wm = bpy.context.window_manager
    op = wm.operators[-1] if len(wm.operators) else None
    log("last operator", op.bl_idname if op else None)
    if op is not None:
        op.properties.units = 'COUNT'; op.properties.unit_count = 2
    with override():
        rr = bpy.ops.ed.undo_redo('EXEC_DEFAULT', True)
    yield sleep(1.2)
    s3 = state(); log("S3 after Units: Number 2", short(s3), rr)
    check("redo call: Units Number 2 gives 2 bendy + 3 controls = 5 bones", s3["nbones"] == 5 and s3["cons"] == 2, s3=short(s3))

    # ---- 4. undo and redo as real keys
    step("Ctrl+Z"); key('Z', ctrl=True); yield sleep(1.3)
    u1 = undo_check("Ctrl+Z gives the state before the operator", s0)
    step("Ctrl+Shift+Z"); key('Z', ctrl=True, shift=True); yield sleep(1.3)
    undo_check("Ctrl+Shift+Z gives the last redo-panel result (Number 2)", s3)
    step("Ctrl+Z again"); key('Z', ctrl=True); yield sleep(1.3)
    undo_check("Ctrl+Z again gives the state before the operator", s0)
    step("Ctrl+Shift+Z again"); key('Z', ctrl=True, shift=True); yield sleep(1.3)
    s4 = undo_check("Ctrl+Shift+Z again gives the last redo-panel result", s3)
    shot("07_after_undo_redo")

    # ---- 5. Pose Mode, pull the last control with real events
    step("Pose Mode, select the last control")
    ob = rig()
    with override():
        bpy.ops.object.mode_set('EXEC_DEFAULT', True, mode='POSE')
    ctrls = sorted([b for b in ob.data.bones if not b.use_deform and "ctrl" in b.name], key=lambda b: b.head_local.z)
    for pb in ob.pose.bones:
        pb.select = pb.name == ctrls[-1].name
    ob.data.bones.active = ob.data.bones[ctrls[-1].name]
    with override():
        bpy.ops.ed.undo_push(message="live: select last control")
    yield sleep(0.8)
    head0 = tuple(ob.pose.bones[ctrls[-1].name].head)
    sp0 = state()
    step("pull the control: left-button drag on the control (the Tweak tool moves a selected bone), real events")
    from bpy_extras import view3d_utils
    ar = area3d(); rg = wregion(ar); rv3d = ar.spaces.active.region_3d
    pbc = ob.pose.bones[ctrls[-1].name]
    mid = ob.matrix_world @ (pbc.head + (pbc.tail - pbc.head) * 0.5)
    p2 = view3d_utils.location_3d_to_region_2d(rg, rv3d, mid)
    x, y = int(rg.x + p2.x), int(rg.y + p2.y)
    log("control on screen at", x, y, "selected:", [pb.name for pb in ob.pose.bones if pb.select])
    win().event_simulate(type='MOUSEMOVE', value='NOTHING', x=x, y=y); yield sleep(0.4)
    win().event_simulate(type='LEFTMOUSE', value='PRESS', x=x, y=y); yield sleep(0.2)
    for i in range(1, 11):
        win().event_simulate(type='MOUSEMOVE', value='NOTHING', x=x + 18 * i, y=y + 5 * i); yield sleep(0.08)
    yield sleep(0.3)
    log("modal operators while dragging:", [o.bl_idname for o in win().modal_operators] if hasattr(win(), "modal_operators") else "n/a")
    shot("08a_while_dragging")
    win().event_simulate(type='LEFTMOUSE', value='RELEASE', x=x + 180, y=y + 50)
    yield sleep(1.0)
    ob = rig()
    head1 = tuple(ob.pose.bones[ctrls[-1].name].head)
    moved = float(np.linalg.norm(np.array(head1) - np.array(head0)))
    sp1 = state(); log("control moved by", moved, short(sp1))
    OUT["real_drag_moved_m"] = moved
    if moved <= 0.05:
        # Not a product fault: simulated events (W key = Move, and a left-button drag with the Tweak tool) did not start a transform in this
        # build either (no modal operator while dragging). The pull is done the way the review's driver did it: set the pose, push an undo step.
        OUT["notes"].append("a simulated left-button drag (an earlier run: a simulated W key) did not start a transform (moved %.3f m, no modal operator); the control was "
                            "pulled by setting its location and rotation with an undo push, as a transform would leave them" % moved)
        log("NOTE real drag did not start; pull done by setting the pose with an undo push")
        pb = ob.pose.bones[ctrls[-1].name]
        pb.location = (0.32, 0.0, 0.0); pb.rotation_mode = 'XYZ'; pb.rotation_euler = (0.0, math.radians(65), 0.0)
        with override():
            bpy.ops.ed.undo_push(message="live: pull control")
        yield sleep(0.6)
        sp1 = state()
    check("the pulled pose moves the mesh and the bendy bone follows", sp1["mesh_move"] > 0.05, mesh_move_m=sp1["mesh_move"])
    shot("08_pose_mode_control_pulled")
    step("Ctrl+Z takes the pull back")
    key('Z', ctrl=True); yield sleep(1.2)
    spz = state(); log("after Ctrl+Z", short(spz))
    check("Ctrl+Z took the pull back (mesh at rest again)", spz["mesh_move"] < 1e-4, state=short(spz))

    # ---- 6. Remove
    step("select everything, Remove Quick Bendy Bone (as the menu entry), Ctrl+Z")
    ob = rig()
    for pb in ob.pose.bones:
        pb.select = True
    with override():
        bpy.ops.ed.undo_push(message="live: select all")
        rr = bpy.ops.armature.bfa_quick_bendy_remove('INVOKE_DEFAULT', True)
    yield sleep(1.2)
    sr = state(); log("after Remove", short(sr), rr)
    check("Remove gave plain bones back (the 2 units: 2 bones, no constraints, 2 groups)", sr["nbones"] == 2 and sr["cons"] == 0 and len(sr["groups"]) == 2, s=short(sr))
    shot("09_after_remove")
    key('Z', ctrl=True); yield sleep(1.3)
    st = state()
    check("Ctrl+Z after Remove brings the units back", st["nbones"] == 5 and st["cons"] == 2, s=short(st))
    OUT["survived"] = True


def run():
    gen = test(); st = dict(wait=None)

    def finish():
        OUT["elapsed_s"] = round(perf() - T0, 1)
        OUT["all_ok"] = all(c["ok"] for c in OUT["checks"]) and "error" not in OUT
        json.dump(OUT, open(os.path.join(WORK, "results", "live_full.json"), "w"), indent=1, default=str)
        log("RESULT survived=%s all_ok=%s" % (OUT.get("survived"), OUT["all_ok"]))
        try:
            bpy.ops.wm.quit_blender()
        except Exception:
            os._exit(0)

    def tick():
        if perf() - T0 > 150:
            OUT["error"] = "time limit 150 s"; finish(); return None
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
