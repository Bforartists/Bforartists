# SPDX-License-Identifier: GPL-2.0-or-later
"""the second check's live scenarios on its own characters, real window, simulated mouse. -- <backend> <tag> <scenario>"""
import sys, os, json, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
try:
    import live_boot
except BaseException:
    import traceback; traceback.print_exc(); os._exit(1)
import live_lib as L, live_e as E, live_p as P
import bpy
from mathutils import Vector, Matrix
from bfa_rigging import drop, adjust as A, flat_ui as FU
SCEN = L.ARGS[2]
JS = bpy.data.filepath[:-6] + ".json"
T = json.load(open(JS)) if os.path.exists(JS) else None
MS = []
_ms = drop.make_state
def _timed(*a, **k):
    t = time.perf_counter(); r = _ms(*a, **k); MS.append((time.perf_counter() - t) * 1000); return r
drop.make_state = _timed
J = lambda l, i: Vector(list(T["joints"][l].values())[i])
at = lambda l, i, f: L.view_to_window(J(l, i).lerp(J(l, i + 1), f))
meshes = lambda: [o for o in bpy.context.scene.objects if o.type == 'MESH']
rigs = lambda: [o for o in bpy.data.objects if o.type == 'ARMATURE']
def nb():
    o = bpy.context.object
    return 0 if o is None or o.type != 'ARMATURE' else len(o.data.edit_bones) if o.mode == 'EDIT' else len(o.data.bones)
def par(): return {o.name: (o.parent.name if o.parent else None, o.parent_type, o.parent_bone, tuple(round(x, 5) for r in o.matrix_world for x in r)) for o in meshes()}
def cho():
    m = FU.model(); return [list(s) for s in m["slots"]] if m else None
def msg():
    r = [x for x in getattr(bpy.context.window_manager, "reports", [])][-1:]; return [x.message for x in r]
def setup(scale=None, height=430):
    yield L.sleep(1.0)
    if scale: bpy.context.preferences.view.ui_scale = scale; yield L.sleep(.8)
    yield from E.escape_splash()
    w, a = L.area3d(); a.spaces[0].shading.type = 'MATERIAL'
    yield from L.frame_on(meshes(), 'FRONT', height_px=height)
    if scale is None: yield from E.add_armature_assets()
    else:
        with L.override(): bpy.ops.bfa_rig.armature_assets_add('EXEC_DEFAULT')
    yield L.sleep(.8)
    L.check("Armature Edit Mode with the shelf", bpy.context.mode == 'EDIT_ARMATURE' and L.active_shelf() == "VIEW3D_AST_bfa_rig_parts")
def drop_on(part, p, name):
    yield from L.drag_part(part, p); yield L.sleep(.7)
    st = L.state(); L.OUT.setdefault("drag", {})[name] = dict(kind=st.get("kind"), flat=st.get("flat") is not None, refused=st.get("flat_refused"))
    L.screenshot(name + "_drag"); yield from L.release_at(p); yield L.sleep(.9)
    L.screenshot(name + "_released"); L.log("STATE", name, L.OUT["drag"][name], cho(), "blocked", FU.blocked() if A.active() else None)
def press_build(name):
    shot = L.screenshot(name + "_before_build"); x = P.green_check_x(shot)
    L.check(name + ": Build button found", x is not None, x=x)
    if x is not None: yield from P.click((x + 20, P.sy(93)), settle=1.4)
def shiftclick(p):
    L.send('MOUSEMOVE', 'NOTHING', *p); yield L.sleep(.3)
    L.send('LEFTMOUSE', 'PRESS', *p, shift=True); yield L.sleep(.1); L.send('LEFTMOUSE', 'RELEASE', *p, shift=True); yield L.sleep(.7)
def key(k, **kw):
    L.send('MOUSEMOVE', 'NOTHING', 690, 480); yield L.sleep(.2); yield from E.key(k, 690, 480, **kw); yield L.sleep(.7)

def path():
    """the whole artist path"""
    yield from setup()
    p0, o0, b0 = par(), sorted(o.name for o in bpy.data.objects), nb()
    yield from drop_on("arm", at("arm.L", 1, .5), "01_arm")
    c0 = cho(); L.check("adjust mode, three segments", A.active() and c0 and all(c0), slots=c0)
    L.OUT["fills"] = [(c[:3], n) for c, n in FU.DRAW_LOG]
    j0 = {n: v.copy() for n, v in A.ADJ["parts"][0]["pos"].items()}
    for f in (.3, .55, .8):          # the hand is small: does a click on it reach it
        c = cho(); yield from P.click(at("arm.L", 2, f)); hit = cho() != c
        L.OUT.setdefault("hand_click", {})[str(f)] = hit
        if hit: L.screenshot("02_hand_out"); L.OUT["blocked_hand_out"] = FU.blocked(); yield from key('Z', ctrl=True)
    L.OUT["joints_moved_by_clicks_mm"] = {n: round((v - j0[n]).length * 1000) for n, v in A.ADJ["parts"][0]["pos"].items()}; L.check("clicks on the hand move no joint", max(L.OUT["joints_moved_by_clicks_mm"].values()) == 0, by=L.OUT["joints_moved_by_clicks_mm"])
    L.check("a click on the hand takes it out", any(L.OUT["hand_click"].values()), by=L.OUT["hand_click"]); L.check("Ctrl+Z puts it back", cho() == c0, now=cho())
    yield from shiftclick(at("arm.L", 1, .5)); c = cho(); L.check("Shift+click: next segment", c != c0, slots=c, legend=FU.legend()); L.screenshot("03_shifted")
    yield from key('Z', ctrl=True); L.check("back", cho() == c0)
    e = [A.ADJ["parts"][0]["pos"][n].copy() for n in FU.model()["names"]]
    q = L.view_to_window(e[1]); yield from P.drag(q, (q[0] + 25, q[1] - 12)); n1 = A.ADJ["parts"][0]["pos"][FU.model()["names"][1]]
    L.check("elbow dragged in the plane", (n1 - e[1]).length > .02 and abs((n1 - e[1]).y) < 1e-4); L.screenshot("04_dragged"); yield from key('Z', ctrl=True)
    yield from key('F'); L.screenshot("05_flipped"); L.check("F flips", FU.model()["flip"]); yield from key('F')
    yield from key('ESC'); L.check("Esc leaves nothing", not A.active() and par() == p0 and sorted(o.name for o in bpy.data.objects if o.name != "Armature") == [o for o in o0 if o != "Armature"] and nb() == b0, bones=nb(), was=b0, new=sorted({o.name for o in bpy.data.objects} - set(o0)))
    L.screenshot("06_escaped")
    yield from drop_on("arm", at("arm.L", 0, .6), "07_arm"); yield from key('RET'); L.check("Enter builds", not A.active() and nb() > b0, bones=nb()); L.screenshot("08_built")
    p1, b1 = par(), nb(); yield from key('Z', ctrl=True); L.check("one Ctrl+Z removes all", par() == p0 and nb() == b0, bones=nb(), mode=bpy.context.mode)
    yield from key('Z', ctrl=True, shift=True); L.check("redo", par() == p1 and nb() == b1, bones=nb())
    yield from drop_on("leg", at("leg.L", 0, .5), "09_leg_thigh")
    if not A.active(): L.OUT["leg_on_thigh_refused"] = True; yield from drop_on("leg", at("leg.L", 1, .5), "10_leg_shin")
    if A.active() and FU.blocked(): L.OUT["leg_blocked"] = FU.blocked(); yield from P.click(at("leg.L", 0, .5)); L.OUT["leg_after_click"] = [cho(), FU.blocked()]; L.screenshot("11_leg_click")
    yield from press_build("12"); L.check("leg built in the same armature", len(rigs()) == 1 and nb() > b1, rigs=[o.name for o in rigs()], bones=nb())
    rig = rigs()[0]; bpy.ops.object.mode_set(mode='POSE'); bpy.ops.pose.select_all(action='DESELECT'); yield L.sleep(.4)
    p2 = par(); pb = rig.pose.bones["ik_hand.L"]; pb.matrix = Matrix.Translation((.05, 0, .2)) @ pb.matrix; bpy.context.view_layer.update(); yield L.sleep(.5)
    L.screenshot("13_posed"); d = {n: round(max(abs(a - b) for a, b in zip(p2[n][3], v[3])), 3) for n, v in par().items()}; L.check("only the arm's pieces moved", all((v > .001) == (n in T["own"]["arm.L"]) for n, v in d.items()), moved={n: v for n, v in d.items() if v})
    L.OUT["fk_moved"] = {b: round((rig.matrix_world @ rig.pose.bones[b].tail - rig.matrix_world @ rig.data.bones[b].tail_local).length, 4) for b in ("fk_upper_arm.L", "fk_hand.L", "ik_hand.L")}

def shoulder():
    yield from setup(); yield from drop_on("arm", at("arm.L", 1, .5), "01_arm")
    nm = FU.model()["names"]; L0 = sum((J("arm.L", i + 1) - J("arm.L", i)).length for i in range(3))
    err = lambda: {n: round(((A.ADJ["parts"][0]["pos"][n] - J("arm.L", i)) * Vector((1, 0, 1))).length * 1000, 1) for i, n in enumerate(nm)}
    L.OUT["before_mm"], L.OUT["limit_mm"] = err(), round(L0 * 50, 1); e0 = err()
    c = cho(); yield from P.click(at("arm.L", 0, .5)); L.OUT["a_click_on_the_upper_arm"] = [cho(), err()]; L.screenshot("02_clicked"); yield from key('Z', ctrl=True)
    q = L.view_to_window(A.ADJ["parts"][0]["pos"][nm[0]]); g = L.view_to_window(J("arm.L", 0)); yield from P.drag(q, g); L.OUT["after_one_drag_mm"] = err(); L.screenshot("03_dragged")
    L.check("one drag of the shoulder handle puts every joint within 5 %", max(err().values()) <= L0 * 50, before=e0, after=err())
    yield from press_build("04"); L.check("built", not A.active()); L.screenshot("05_built")

def spine():
    yield from setup(); p0 = par(); top = L.view_to_window((J("arm.L", 0) + J("leg.R", 0)) / 2)
    yield from drop_on("spine", top, "01_spine"); L.check("spine opens the adjust mode", A.active(), chosen=FU.model()["chosen"] if A.active() else None)
    if not A.active(): return
    L.OUT["chosen"] = list(FU.model()["chosen"]); yield from press_build("02"); L.check("spine built", nb() > 1, bones=nb(), parents={n: v[2] for n, v in par().items() if v[0]}); L.screenshot("03_built")
    yield from drop_on("arm", at("arm.L", 1, .5), "04_arm"); yield from press_build("05")
    rig = rigs()[0]; ub = next((b for b in rig.data.edit_bones if b.name == "fk_upper_arm.L"), None); L.OUT["arm_hangs_from"] = ub.parent.name if ub and ub.parent else None
    bpy.ops.object.mode_set(mode='POSE'); q = par(); names = [b.name for b in rig.pose.bones if not b.name.startswith(("DEF", "SOCK", "mch"))]; L.OUT["bones"] = names
    for n in names:
        if "spine" in n or "chest" in n or "torso" in n: rig.pose.bones[n].rotation_mode = 'XYZ'; rig.pose.bones[n].rotation_euler = (0, 0, .15)
    bpy.context.view_layer.update(); yield L.sleep(.5); L.screenshot("06_posed"); L.OUT["still"] = [n for n, v in par().items() if v == q[n]]

def reload():
    yield from setup(); yield from drop_on("arm", at("arm.L", 1, .5), "01_arm"); L.check("adjusting", A.active()); f = bpy.data.filepath; t = os.path.join(os.path.dirname(L.W), "tmp", "mid_%s.blend" % L.BACKEND)
    bpy.ops.wm.save_as_mainfile(filepath=t, copy=True); L.check("save in the middle keeps the mode", A.active()); yield L.sleep(.5)
    bpy.ops.wm.open_mainfile(filepath=t); yield L.sleep(1.5); L.check("reopen in the middle: mode gone, nothing built", not A.active(), bones=[len(o.data.bones) for o in rigs()]); L.screenshot("02_reopened")
    with L.override(): bpy.ops.ed.undo_push(message="x")
    os.remove(t); bpy.ops.wm.open_mainfile(filepath=f); yield L.sleep(1.2)
    yield from L.frame_on(meshes(), 'FRONT', height_px=430)
    with L.override(): bpy.ops.bfa_rig.armature_assets_add('EXEC_DEFAULT')
    yield L.sleep(1); yield from drop_on("arm", at("arm.L", 1, .5), "03_arm"); L.check("a drop works after reopening", A.active())
    bpy.ops.wm.read_homefile(use_empty=False, use_factory_startup=True); yield L.sleep(1.5); L.check("new file in the middle", not A.active()); L.screenshot("04_new")
    import bfa_rigging
    for i in range(2): bfa_rigging.unregister(); yield L.sleep(.4); bfa_rigging.register(); yield L.sleep(.4)
    L.check("off and on twice in the window", True)

def ui():
    s = float(L.ARGS[3]); yield from setup(scale=s, height=int(L.ARGS[4])); w, a = L.area3d()
    for side in (True, False):
        a.spaces[0].show_region_ui = side; yield L.sleep(.6)
        if not A.active(): 
            p = at("arm.L", 1, .5)
            from bfa_rigging import drop as D
            w_, a_ = L.area3d(); r = L.region(a_, 'WINDOW'); o, d = D.RegionView(r, r.data).ray_at((p[0] - r.x, p[1] - r.y)); part = os.path.join(os.path.dirname(D.__file__), "parts.blend"); D._defs.clear(); de = D.read_definition_from_file(part, "Part Arm")
            st = D.make_state(bpy.context.evaluated_depsgraph_get(), bpy.context.scene, de, "arm", o, d)
            with L.override(): A.begin_drop(bpy.context, st, de)
        yield L.sleep(.8); L.screenshot("scale%s_%s_side%d" % (L.ARGS[3], L.ARGS[4], side)); L.OUT.setdefault("regions", {})[str(side)] = L.regions_info()
    names = FU.model()["names"]; L.OUT["handles_px"] = [L.view_to_window(A.ADJ["parts"][0]["pos"][n]) for n in names]; L.check("shown", A.active())

def perf():
    yield from setup(); MS.clear(); yield from L.drag_part("arm", at("arm.L", 1, .5)); yield L.sleep(.8); first = max(MS) if MS else None; n0 = len(MS); MS.clear(); pts = [at("arm.L", i % 3, .2 + .1 * (i % 6)) for i in range(18)]; t = time.perf_counter(); n = 0
    while time.perf_counter() - t < 3: L.send('MOUSEMOVE', 'NOTHING', *pts[n % 18]); n += 1; yield L.sleep(.02)
    s = sorted(MS); L.check("hover", bool(s), first_ms=round(first or 0), median_ms=round(s[len(s) // 2], 2) if s else None, max_ms=round(s[-1], 1) if s else None); L.send('ESC', 'PRESS', 600, 400); yield L.sleep(.3); L.send('LEFTMOUSE', 'RELEASE', 600, 400); yield L.sleep(.4)

def quad():
    """four legs dropped by mouse, no spine: what ties them, what the artist sees when the body moves"""
    yield from setup()
    for i, l in enumerate(T["joints"]):
        yield from drop_on("leg", at(l, 1, .5), "%02d_%s" % (i + 1, l.replace(".", "")))
        if A.active() and not FU.blocked(): yield from key('RET')
        elif A.active(): L.OUT.setdefault("blocked", {})[l] = FU.blocked(); yield from key('ESC')
        L.check(l + " built", not A.active(), bones=nb(), rigs=[o.name for o in rigs()])
    rig = rigs()[0]; bpy.ops.object.mode_set(mode='POSE'); bpy.ops.pose.select_all(action='DESELECT'); yield L.sleep(.4); L.screenshot("05_rest")
    B = rig.data.bones; L.OUT["hangs"] = {b.name: b.parent.name for b in B if b.parent and b.name.startswith(("fk_thigh", "ik_foot", "SOCK"))}; L.OUT["top"] = [b.name for b in B if b.parent is None]
    q = par(); pb = rig.pose.bones[L.OUT["top"][0]]; pb.matrix = Matrix.Translation((.15, 0, .15)) @ pb.matrix; bpy.context.view_layer.update(); yield L.sleep(.5); L.screenshot("06_root_moved")
    d = {n: round((Vector(v[3][3::4][:3]) - Vector(q[n][3][3::4][:3])).length, 3) for n, v in par().items()}; L.OUT["root_moved_pieces"] = d

L.run(dict(path=path, shoulder=shoulder, spine=spine, reload=reload, ui=ui, perf=perf, quad=quad)[SCEN])
