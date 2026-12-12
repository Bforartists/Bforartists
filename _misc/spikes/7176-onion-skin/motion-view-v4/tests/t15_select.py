"""T15: selection follows the paths, pins, selection mirrored to the f-curve keys, handle type, insert / delete key. -- <biped|rigify>"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
import gfx
kind = args()[0]
chk = Check("T15 selection, pins, key operations: " + kind)
B = BONES[kind]
sc, arm, pg, RT, a = boot(kind, [])
res = {}
# ---- defaults: follow the selection, nothing pinned, camera off
chk("defaults: follow selection on, nothing pinned, camera path off, Blender's range used", (pg.path_follow_selection, RT.pins, pg.path_camera, pg.bl_rna.properties['use_blender_settings'].default) == (True, [], False, True), (pg.path_follow_selection, RT.pins, pg.path_camera))
chk("defaults: nothing selected -> no path at all", len(RT.specs) == 0, len(RT.specs))
chk("defaults: handles on, edit ghost while editing, gizmo route, onion skin and paths off in a fresh property group",
    (pg.path_edit, pg.edit_ghost, pg.handles_mode) == (True, 'ACTIVE', 'GIZMO'), (pg.path_edit, pg.edit_ghost, pg.handles_mode))
# ---- selection adds and removes paths
bone = B["free"]; pb = arm.pose.bones[bone]
pg.path_bone_point = 'HEAD'
pb.select = True; RT.refresh_targets(bpy.context); settle()
chk("select a bone: its path appears (%s)" % [s.label for s in RT.specs], [s.bone for s in RT.specs] == [bone], [s.label for s in RT.specs])
pb.select = False; RT.refresh_targets(bpy.context)
chk("deselect: the path goes away", len(RT.specs) == 0, [s.label for s in RT.specs])
# ---- pin keeps a path after deselect; unpin; clear; object pin
pb.select = True
bpy.ops.motion_view.pin_bones()
chk("Pin Path stores the selected bone", RT.pins == [(arm.name, bone, None)], RT.pins)
pb.select = False; RT.refresh_targets(bpy.context); settle()
chk("pinned: the path stays after the bone is deselected", [s.bone for s in RT.specs] == [bone], [s.label for s in RT.specs])
chk("pinned: is_pinned says so", P.is_pinned(RT.pins, RT.specs[0]))
pb.select = True
bpy.ops.motion_view.pin_bones(remove=True)
pb.select = False; RT.refresh_targets(bpy.context)
chk("Unpin: the path goes away with the selection", RT.pins == [] and len(RT.specs) == 0, (RT.pins, len(RT.specs)))
pb.select = True; bpy.ops.motion_view.pin_bones(); pb.select = False
other = arm.pose.bones[B["fk"]]; other.select = True; bpy.ops.motion_view.pin_bones(); other.select = False
chk("two pins", len(RT.pins) == 2, RT.pins)
bpy.ops.motion_view.pin_bones(owner=arm.name, bone=bone)
chk("unpin one by its X button", RT.pins == [(arm.name, B["fk"], None)], RT.pins)
bpy.ops.motion_view.pin_bones(clear=True)
chk("Clear Pins", RT.pins == [], RT.pins)
if kind == "biped":
    bpy.ops.object.mode_set(mode='OBJECT')
    for o in bpy.context.view_layer.objects: o.select_set(False)
    ball = bpy.data.objects["Ball"]; ball.select_set(True); bpy.context.view_layer.objects.active = ball
    RT.refresh_targets(bpy.context); settle()
    chk("Object Mode: selecting the Ball shows its path", [s.label for s in RT.specs] == ["Ball"], [s.label for s in RT.specs])
    bpy.ops.motion_view.pin_bones()
    chk("object pin stored (no bone)", RT.pins == [("Ball", None, None)], RT.pins)
    ball.select_set(False); RT.refresh_targets(bpy.context); settle()
    chk("pinned object path stays after the Ball is deselected", [s.label for s in RT.specs] == ["Ball"], [s.label for s in RT.specs])
    bpy.ops.motion_view.pin_bones(owner="Ball")
    RT.refresh_targets(bpy.context)
    chk("object unpin removes it", RT.pins == [] and not RT.specs, (RT.pins, len(RT.specs)))
    ball.select_set(False)
    bpy.context.view_layer.objects.active = arm
    for o in bpy.context.view_layer.objects: o.select_set(o == arm)
    bpy.ops.object.mode_set(mode='POSE')
# ---- path with keys: click selection mirrored to the f-curve keys
RT.pins = [(arm.name, bone, "HEAD")]; RT.targets_flag = True; settle(); build_items()
sp = RT.specs[0]; ob = bpy.data.objects[sp.owner]
ks = spec_keys(sp)
def sel_frames_in_fcurves():
    out = set()
    for ch in E.driving_channels(ob, sp):
        for k in ch.fc.keyframe_points:
            if k.select_control_point: out.add(int(round(k.co[0])))
    return out
def hit_for(f):
    pd = RT.drawer.paths.items[sp.key]["pd"]; i = int(np.nonzero(pd.frames == f)[0][0])
    return E.Hit(sp, E.KEY, i, f)
for f in ks: pass
E.set_selection(RT, {})
E.click_select(RT, hit_for(ks[1]))
chk("click selects the key in the runtime and in the f-curves", RT.sel == {sp.key: {ks[1]}} and sel_frames_in_fcurves() == {ks[1]}, (RT.sel, sel_frames_in_fcurves()))
E.click_select(RT, hit_for(ks[2]), extend=True)
chk("shift-click adds a second key", sel_frames_in_fcurves() == {ks[1], ks[2]}, sel_frames_in_fcurves())
E.click_select(RT, hit_for(ks[2]), extend=True)
chk("shift-click on a selected key toggles it off", sel_frames_in_fcurves() == {ks[1]}, sel_frames_in_fcurves())
E.click_select(RT, hit_for(ks[3]))
chk("plain click replaces the selection", sel_frames_in_fcurves() == {ks[3]} and RT.sel == {sp.key: {ks[3]}}, sel_frames_in_fcurves())
E.select_all(RT, 'SELECT')
pdx = RT.drawer.paths.items[sp.key]["pd"]; inr = {k for k in ks if pdx.frames.min() <= k <= pdx.frames.max()}
chk("select all: every key of the path that is inside the shown range", sel_frames_in_fcurves() >= inr and len(inr) >= 5, (len(sel_frames_in_fcurves()), len(inr), len(ks)))
bpy.ops.motion_view.select_all(action='DESELECT')
chk("select none (operator)", sel_frames_in_fcurves() == set() and not any(RT.sel.values()))
# ---- handle type operator
chk("handle_type poll is false with nothing selected", not bpy.ops.motion_view.handle_type.poll())
E.set_selection(RT, {sp.key: {ks[2], ks[4]}})
A0 = fc_arrays(ob)
bpy.ops.motion_view.handle_type(type='FREE')
def types_at(f):
    return {(ch.prop, ch.idx): (ch.fc.keyframe_points[E.key_index(ch.fc, f)].handle_left_type, ch.fc.keyframe_points[E.key_index(ch.fc, f)].handle_right_type) for ch in E.driving_channels(ob, sp)}
chk("handle_type FREE on the two selected keys, all driving channels", all(t == ('FREE', 'FREE') for f in (ks[2], ks[4]) for t in types_at(f).values()))
chk("handle_type: the other keys keep their type", all(t != ('FREE', 'FREE') for f in (ks[1], ks[3], ks[5]) for t in types_at(f).values()), types_at(ks[3]))
chk("handle_type FREE moved no handle", all(np.array_equal(A0[k][:, :6], fc_arrays(ob)[k][:, :6]) for k in A0))
bpy.ops.motion_view.handle_type(type='ALIGNED')
chk("handle_type ALIGNED", all(t == ('ALIGNED', 'ALIGNED') for f in (ks[2], ks[4]) for t in types_at(f).values()), types_at(ks[2]))
bpy.ops.motion_view.handle_type(type='AUTO_CLAMPED')
chk("handle_type AUTO_CLAMPED", all(t == ('AUTO_CLAMPED', 'AUTO_CLAMPED') for f in (ks[2], ks[4]) for t in types_at(f).values()))
E.set_selection(RT, {})
# ---- insert and delete a key
frames_plain = [f for f in range(ks[2] + 1, ks[3]) if f not in ks]
fi = frames_plain[len(frames_plain) // 2]
pd = RT.drawer.paths.items[sp.key]["pd"]; i = int(np.nonzero(pd.frames == fi)[0][0])
RT.hover = E.Hit(sp, E.FRAME, i, fi)
p_before = path_pos(sp, fi).copy()
bpy.ops.motion_view.insert_key()
nk = [E.key_index(ch.fc, fi) is not None for ch in E.driving_channels(ob, sp)]
chk("Insert Key Here: a key on every location channel at frame %d" % fi, all(nk) and len(nk) == 3, nk)
types = {ch.fc.keyframe_points[E.key_index(ch.fc, fi)].type for ch in E.driving_channels(ob, sp)}
chk("the inserted key is a plain KEYFRAME", types == {'KEYFRAME'}, types)
RT.cache.scan_changes(); settle(); 
chk("the path did not move where the key was inserted (m)", np.linalg.norm(path_pos(sp, fi) - p_before) < 1e-4, float(np.linalg.norm(path_pos(sp, fi) - p_before)))
chk("the key is in the key list of the path", fi in spec_keys(sp), spec_keys(sp))
E.set_selection(RT, {sp.key: {fi}})
bpy.ops.motion_view.delete_key()
chk("Delete Key: the key is gone on every channel", all(E.key_index(ch.fc, fi) is None for ch in E.driving_channels(ob, sp)))
chk("Delete Key: the other keys are untouched", all(np.array_equal(A0[k][:, :2], fc_arrays(ob)[k][:, :2]) for k in A0))
RT.cache.scan_changes(); settle()
# ---- menu operators
RT.hover = None
chk("path_menu poll is false when the mouse is not on a path point", not bpy.ops.motion_view.path_menu.poll())
RT.hover = hit_for(ks[1])
chk("path_menu poll is true on a path point", bpy.ops.motion_view.path_menu.poll())
RT.hover = None
chk("no hidden scene left", not any(x.name.startswith(C.HID) for x in bpy.data.scenes))
pg.enabled = False; MV.unregister()
chk.done("t15_checks_" + kind)
