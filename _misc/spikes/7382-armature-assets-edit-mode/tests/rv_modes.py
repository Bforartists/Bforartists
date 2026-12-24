"""Review live 2: Asset Edit Mode / wizard with the tool settings bar hidden (Enter, Esc, Backspace), Ctrl+S and file load while each is on, add-on switched off while each is on, a new
armature drawn in Edit Mode, mode pie, the buttons of the tool shelf during the wizard."""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
try: import live_boot
except BaseException:
    import traceback; traceback.print_exc(); os._exit(1)
import live_lib as L, live_e as E, bpy
from mathutils import Vector
import bfa_rigging
from bfa_rigging import drop, adjust as A, entry, wizard as Z, partedit as P, contract as C
import bl_ui.space_view3d as sv
W = L.W; TMP = os.path.join(W, "tmp", "rv_modes_%s.blend" % L.BACKEND)
def setmode(m):
    with L.override(): bpy.ops.object.mode_set(mode=m)
def rig(): return next(o for o in bpy.data.objects if o.type == 'ARMATURE')
def enter():
    with L.override(): bpy.ops.bfa_rig.asset_edit_mode()
def leftovers():
    from bpy.types import SpaceView3D
    return dict(wz=bool(Z.WZ), pe=bool(P.PE), hidden=rig().hide_get(), pose=rig().data.pose_position, front=rig().show_in_front)
def test():
    yield L.sleep(2); yield from E.escape_splash()
    r = rig(); L.set_selected([r]); yield from L.frame_on([r], 'FRONT', height_px=200)
    a = L.area3d()[1]; sp = a.spaces.active
    base = leftovers()
    # ---- bar hidden
    sp.show_region_tool_header = False; yield L.sleep(.6)
    enter(); yield L.sleep(.6); L.screenshot("1_wizard_bar_hidden")
    L.send('MOUSEMOVE', 'NOTHING', 600, 500); yield L.sleep(.2)
    yield from E.key('RET', 600, 500); s1 = Z.step() if Z.active() else None
    yield from E.key('RET', 600, 500); s2 = Z.bend_index() if Z.active() else None
    yield from E.key('BACK_SPACE', 600, 500); s3 = Z.bend_index() if Z.active() else None
    L.check("bar hidden: Enter = Next twice, Backspace = Back", (s1, s2, s3) == ("bend", 1, 0), got=(s1, s2, s3), tpl=Z.WZ.get("template"))
    for _ in range(12):
        if Z.active() and Z.step() != "name": yield from E.key('RET', 600, 500)
    L.check("bar hidden: Enter reaches the name step", Z.active() and Z.step() == "name", step=Z.step() if Z.active() else None)
    L.screenshot("2_name_step_bar_hidden")
    yield from E.key('RET', 600, 500)
    L.check("bar hidden: Enter at the name step saves", rig().asset_data is not None, wizard=Z.active(), asset_edit=P.active())
    L.screenshot("3_asset_edit_bar_hidden")
    yield from E.key('RET', 600, 500)
    L.check("bar hidden: Enter is Done", not P.active() and C.has(rig()), pe=P.active())
    with L.override(): bpy.ops.bfa_rig.part_make()          # the wizard again, to the name step, and out with Esc
    for _ in range(12):
        if Z.active() and Z.step() != "name": yield from E.key('RET', 600, 500)
    yield from E.key('ESC', 600, 500)
    L.check("bar hidden: Esc leaves the wizard to Asset Edit Mode", P.active() and not Z.active(), wz=Z.active(), pe=P.active(), hidden=rig().hide_get())
    yield from E.key('RET', 600, 500)
    sp.show_region_tool_header = True; yield L.sleep(.4)
    # ---- the wizard is not offered any more: how to get it back
    enter(); yield L.sleep(.4)
    L.check("a second visit opens Asset Edit Mode, not the wizard", P.active() and not Z.active())
    yield from E.key('ESC', 600, 500)
    with L.override(): bpy.ops.bfa_rig.part_make()
    L.check("'Armature Asset Wizard' of the menu opens the wizard on a drafted armature", Z.active(), wz=Z.active(), asset_edit=P.active())
    yield from E.key('ESC', 600, 500); yield from E.key('ESC', 600, 500)
    # ---- Ctrl+S in the wizard and in Asset Edit Mode
    r = rig(); [r.pop(k) for k in (C.PROP, C.PROP_VERSION) if k in r]
    bpy.ops.wm.save_as_mainfile(filepath=TMP); yield L.sleep(.5)
    enter(); yield L.sleep(.4); Z.set_template("arm"); Z.set_joint(1, *Z.places()[0][:2]); yield L.sleep(.4)
    yield from E.key('S', 600, 500, ctrl=True); yield L.sleep(1.0)
    L.check("Ctrl+S in the wizard keeps the wizard or its answers", Z.active() or P.active() or C.has(rig()), **leftovers()); L.screenshot("4_after_ctrl_s")
    if not (Z.active() or P.active()): enter(); yield L.sleep(.4)
    if Z.active(): Z.set_template("arm"); Z.leave(bpy.context); yield L.sleep(.4)
    before_front = base["front"]
    yield from E.key('S', 600, 500, ctrl=True); yield L.sleep(1.0)
    import shutil; shutil.copy(TMP, TMP[:-6] + "_copy.blend")
    with bpy.data.libraries.load(TMP[:-6] + "_copy.blend", link=False) as (s, d): d.objects = [n for n in s.objects if n == rig().name]
    sv_ = d.objects[0]
    L.check("a file saved in Asset Edit Mode holds the armature's own pose setting and In Front", sv_.data.pose_position == base["pose"] and sv_.show_in_front == before_front, saved=(sv_.data.pose_position, sv_.show_in_front), own=(base["pose"], before_front))
    bpy.data.objects.remove(sv_)
    # ---- load while Asset Edit Mode is on, then while the wizard is on
    for what in ("asset edit", "wizard"):
        if what == "wizard":
            r = rig(); [r.pop(k) for k in (C.PROP, C.PROP_VERSION) if k in r]; enter()
            if not Z.active(): L.log("no wizard?")
            yield L.sleep(.4)
        n = len(drop.INVOKES)
        with L.override(): bpy.ops.wm.open_mainfile(filepath=os.path.join(W, "blend", "mesh__biped_light.blend"))
        yield L.sleep(1.5)
        L.check("load during %s: session gone, no error" % what, not Z.active() and not P.active() and bpy.context.mode == 'OBJECT', status_ok=True); L.screenshot("5_loaded_" + what.replace(" ", "_"))
        with L.override(): bpy.ops.wm.open_mainfile(filepath=TMP)
        yield L.sleep(1.2); L.set_selected([rig()])
        L.OUT["after_reload_" + what] = leftovers(); L.log("after reload", what, leftovers())
    # ---- a new armature drawn in Edit Mode, never left: Asset Edit Mode must open the wizard
    a = bpy.data.armatures.new("Drawn"); o = bpy.data.objects.new("Drawn", a); bpy.context.scene.collection.objects.link(o); bpy.context.view_layer.update(); L.set_selected([o]); setmode('EDIT')
    p = None; pts = [(0, 0, 1), (.3, 0, .9), (.55, 0, .8), (.65, 0, .78)]
    for i in range(3):
        b = a.edit_bones.new("d%d" % i); b.head, b.tail = pts[i], pts[i + 1]; b.parent = p; b.use_connect = bool(p); p = b
    enter(); yield L.sleep(.5)
    L.check("an armature drawn in Edit Mode and never left: the wizard opens", Z.active(), wz=Z.active(), asset_edit=P.active()); L.screenshot("6_drawn")
    # ---- every other mode from inside
    for m in ('EDIT', 'POSE', 'OBJECT'):
        if not (Z.active() or P.active()): enter(); yield L.sleep(.3)
        with L.override(): bpy.ops.bfa_rig.mode_set(mode=m)
        yield L.sleep(.4); L.check("leave to " + m, bpy.context.object.mode == m and not Z.active() and not P.active() and not bpy.context.object.hide_get(), mode=bpy.context.object.mode)
    # ---- Tab inside (the usual key for Edit Mode)
    enter(); yield L.sleep(.4); was = (Z.active(), P.active()); yield from E.key('TAB', 600, 500); yield L.sleep(.6)
    L.check("Tab inside Asset Edit Mode does not leave a half state", not ((Z.active() or P.active()) and bpy.context.mode != 'OBJECT'), was=was, wz=Z.active(), pe=P.active(), mode=bpy.context.mode, active=bpy.context.object.name if bpy.context.object else None); L.screenshot("7_tab_inside")
    if bpy.context.mode != 'OBJECT': setmode('OBJECT')
    if P.active(): P.cancel(bpy.context)
    if Z.active(): Z.end(bpy.context)
    # ---- the object deleted while on
    r = rig(); enter(); yield L.sleep(.3); L.OUT["pe_or_wz"] = (Z.active(), P.active())
    # ---- add-on off while on (first Asset Edit Mode or the wizard, then the wizard)
    for k in range(2):
        if not (Z.active() or P.active()):
            r = bpy.context.object; [r.pop(q) for q in (C.PROP, C.PROP_VERSION) if q in r]; enter(); yield L.sleep(.3)
        st = "wizard" if Z.active() else "asset edit"
        ob = bpy.context.object.name; bfa_rigging.unregister(); yield L.sleep(.6)
        x = bpy.data.objects[ob]
        L.check("add-on off during " + st + ": nothing left", not Z.WZ and not P.PE and not x.hide_get() and x.data.pose_position == 'POSE' and not sv.VIEW3D_MT_object_mode.draw_hooks and not sv.VIEW3D_HT_header.overlay_hooks and not any("bfa_rigging" in getattr(f, "__module__", "") for n in dir(bpy.app.handlers) if isinstance(getattr(bpy.app.handlers, n), list) for f in getattr(bpy.app.handlers, n)) and not bpy.app.timers.is_registered(P._menus_tick),
                hidden=x.hide_get(), pose=x.data.pose_position, show_front=x.show_in_front)
        L.screenshot("8_off_during_" + st.replace(" ", "_")); bfa_rigging.register(); yield L.sleep(.4); bpy.context.view_layer.objects.active = bpy.data.objects[ob]
L.run(test, limit=170)
