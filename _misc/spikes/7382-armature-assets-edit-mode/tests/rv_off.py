"""Review live 3 (add-on off): the same pictures from the unmodified script (none), the changed script without the add-on (swap), the changed script after the add-on was on and off (onoff). Extra: variant"""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import live_lib as L, live_e as E, bpy
V = L.ARGS[2]
if V != "none":
    import intree_swap; L.log("swap", intree_swap.swap_back() if V == "base" else intree_swap.swap(os.path.join(intree_swap.WORK, "..", "code_patched", "intree", "space_view3d.py") if V == "patched" else None))   # base: the unmodified script through the same swap
if V == "onoff":
    import bfa_rigging; bfa_rigging.register(); bfa_rigging.unregister()
    libs = bpy.context.preferences.filepaths.asset_libraries          # the known leftover would add a library to the shelf: out, so only the hunks are compared
    for i, l in enumerate(libs):
        if l.name == "Rig Kit Assets": bpy.ops.preferences.asset_library_remove(index=i); break
def test():
    import bl_ui.space_view3d as _sv, inspect; _s = open(_sv.VIEW3D_HT_header.draw.__code__.co_filename, encoding="utf-8").read(); L.log("HAS", _sv.VIEW3D_HT_header.draw.__code__.co_filename[-60:], hasattr(_sv, "VIEW3D_MT_object_mode"), "Without a hook Blender's own call stays" in _s)
    yield L.sleep(2); yield from E.escape_splash()
    body = bpy.data.objects["BIPED Light"]; S = bpy.context.scene.collection.objects
    arm = bpy.data.armatures.new("A"); ao = bpy.data.objects.new("A", arm); S.link(ao)
    cu = bpy.data.objects.new("C", bpy.data.curves.new("C", 'CURVE')); S.link(cu); em = bpy.data.objects.new("E", None); S.link(em)
    gp = bpy.data.objects.new("G", bpy.data.grease_pencils.new("G")); S.link(gp); bpy.context.view_layer.update()
    L.set_selected([ao])
    with L.override(): bpy.ops.object.mode_set(mode='EDIT')
    b = arm.edit_bones.new("b"); b.tail = (0, 0, 1)
    with L.override(): bpy.ops.object.mode_set(mode='OBJECT')
    yield from L.frame_on([body], 'FRONT', height_px=430)
    for name, ob, mode in (("mesh", body, 'OBJECT'), ("mesh_edit", body, 'EDIT'), ("mesh_weight", body, 'WEIGHT_PAINT'), ("arm", ao, 'OBJECT'), ("arm_edit", ao, 'EDIT'), ("arm_pose", ao, 'POSE'), ("curve", cu, 'OBJECT'), ("empty", em, 'OBJECT'), ("gp", gp, 'OBJECT')):
        L.set_selected([ob]); yield L.sleep(.2)
        if ob.mode != mode:
            with L.override(): bpy.ops.object.mode_set(mode=mode)
        L.send('MOUSEMOVE', 'NOTHING', 600, 500); yield L.sleep(1.0); L.screenshot(V + "_" + name + "_1view")
        yield from E.click((63, 733), settle=.9); L.send('MOUSEMOVE', 'NOTHING', 600, 400); yield L.sleep(.4); L.screenshot(V + "_" + name + "_2menu")
        yield from E.key('ESC', 600, 400); yield L.sleep(.3)
        with L.override(): bpy.ops.wm.call_menu_pie('INVOKE_DEFAULT', name="VIEW3D_MT_object_mode_pie")
        yield L.sleep(.9); L.screenshot(V + "_" + name + "_3pie"); yield from E.key('ESC', 600, 400); yield L.sleep(.3)
        if ob.mode != 'OBJECT':
            with L.override(): bpy.ops.object.mode_set(mode='OBJECT')
    L.set_selected([body]); yield L.sleep(.3)
    # the tooltip of the mode button, the keyboard pick in the list, the wheel over the button
    L.send('MOUSEMOVE', 'NOTHING', 60, 731); yield L.sleep(.2); L.send('MOUSEMOVE', 'NOTHING', 63, 733); yield L.sleep(2.2); L.screenshot(V + "_tooltip")
    L.send('MOUSEMOVE', 'NOTHING', 600, 500); yield L.sleep(.5)
    yield from E.click((63, 733), settle=.8); yield from E.key('E', 63, 700); yield L.sleep(.8); L.OUT["key_E"] = bpy.context.mode; L.screenshot(V + "_after_key_e")
    if bpy.context.mode == 'OBJECT': yield from E.key('ESC', 600, 400)
    with L.override(): bpy.ops.object.mode_set(mode='OBJECT')
    L.send('MOUSEMOVE', 'NOTHING', 63, 733); yield L.sleep(.4); L.send('WHEELDOWNMOUSE', 'PRESS', 63, 733, ctrl=True); yield L.sleep(.6); L.OUT["ctrl_wheel"] = bpy.context.mode
    with L.override(): bpy.ops.object.mode_set(mode='OBJECT')
    # the last chosen entry is remembered under the mouse the next time: pick Edit by mouse, open again
    L.log("OUT", L.OUT["key_E"], L.OUT["ctrl_wheel"])
    if V == "swap":          # a hook that raises
        import bl_ui.space_view3d as sv
        def bad(*a): raise RuntimeError("hook error (review)")
        for n, lst in (("label", sv.VIEW3D_MT_object_mode.label_hooks), ("overlay", sv.VIEW3D_HT_header.overlay_hooks), ("draw", sv.VIEW3D_MT_object_mode.draw_hooks)):
            lst.append(bad); L.send('MOUSEMOVE', 'NOTHING', 610, 500); L.area3d()[1].tag_redraw(); yield L.sleep(.8)
            if n == "draw": yield from E.click((63, 733), settle=.8)
            L.screenshot(V + "_raise_" + n); lst.remove(bad); yield from E.key('ESC', 600, 400)
L.run(test, limit=170)
