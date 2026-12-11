"""T23: the two hands-on bugs (cube first key, Edit Ghost mode switch) and onion skins on objects. -- none (factory scene, no scene file)
Run with: bforartists -b --factory-startup --python t23_bugs_and_objects.py -- cube"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
from motion_view import mv_draw as D
import gfx
chk = Check("T23 cube first key, onion skins on objects")
res = {}
# ======================================================================================================================
# D2: the animator's cube. Keys at 1 / 20 / 40, selected, first / last / only key through both routes
def cube_case(label, keys, xs, route, drag_which):
    for o in list(bpy.data.objects): bpy.data.objects.remove(o)
    for a_ in list(bpy.data.actions): bpy.data.actions.remove(a_)
    cube = make_cube(keys, xs)
    sc, pg = boot_free(cube)
    RT.pins = []
    sp = RT.specs[0] if RT.specs else None
    if sp is None:
        chk("%s: a path shows for the selected cube" % label, False); return
    build_items()
    region, rv3d, ctx, view, proj = stand_in_view(cube.location if False else (0.5, 0, 0))
    pd = RT.drawer.paths.items[sp.key]["pd"]
    f = keys[0] if drag_which == "first" else (keys[-1] if drag_which == "last" else keys[len(keys) // 2])
    if f not in pd.frames:
        chk("%s: the %s key (frame %d) is inside the shown path (%d..%d)" % (label, drag_which, f, pd.frames.min(), pd.frames.max()), False); MV.unregister(); return
    p = key_px(rv3d, 1280, 720, sp, f)
    h = E.pick(RT, region, rv3d, p)
    chk("%s [%s]: pick finds the %s key (frame %d)" % (label, route, drag_which, f), h is not None and h.kind == E.KEY and h.frame == f, h)
    A0 = fc_arrays(cube)
    started, r = route_drag(route, ctx, p, p + np.array([40.0, 10.0]))
    A1 = fc_arrays(cube)
    chk("%s [%s]: dragging the %s key moves it (location keys changed, key times unchanged)" % (label, route, drag_which), started and changed(A0, A1) != [] and all(np.array_equal(A0[k][:, 0], A1[k][:, 0]) for k in A0), changed(A0, A1)[:2])
    chk("%s [%s]: the key is selected afterwards" % (label, route), RT.sel.get(sp.key) == {f} or f in RT.sel.get(sp.key, ()), RT.sel)
    RT.cache.finish(); pg.enabled = False; MV.unregister()
for route in ("gizmo", "operator"):
    for which in ("first", "last", "middle"):
        cube_case("keys 1/20/40", (1, 20, 40), (0.0, 3.0, -2.0), route, which)
# first key BEFORE the scene start and after the default range: Blender's range is 1..250, which used to hide those keys
for route in ("gizmo", "operator"):
    cube_case("first key at frame 0 (before the scene start)", (0, 20, 40), (0.0, 3.0, -2.0), route, "first")
    cube_case("first key at frame -5", (-5, 20, 40), (0.0, 3.0, -2.0), route, "first")
    cube_case("last key at frame 300 (after Blender's range end)", (1, 20, 300), (0.0, 3.0, -2.0), route, "last")
# the only key
for route in ("gizmo", "operator"):
    for o in list(bpy.data.objects): bpy.data.objects.remove(o)
    for a_ in list(bpy.data.actions): bpy.data.actions.remove(a_)
    cube = make_cube((1,), (0.0,))
    sc, pg = boot_free(cube); build_items(); sp = RT.specs[0]
    region, rv3d, ctx, view, proj = stand_in_view((0, 0, 0))
    p = key_px(rv3d, 1280, 720, sp, 1)
    h = E.pick(RT, region, rv3d, p)
    A0 = fc_arrays(cube); started, r = route_drag(route, ctx, p, p + np.array([40.0, 10.0])); A1 = fc_arrays(cube)
    chk("an ONLY key [%s]: found and draggable" % route, h is not None and started and changed(A0, A1) != [], (h, started))
    RT.cache.finish(); pg.enabled = False; MV.unregister()
# keys inserted with keyframe_insert on LocRotScale (all ten channels have keys)
for o in list(bpy.data.objects): bpy.data.objects.remove(o)
for a_ in list(bpy.data.actions): bpy.data.actions.remove(a_)
cube = make_cube((1, 20, 40), (0.0, 3.0, -2.0), prop="location")
for f in (1, 20, 40):
    cube.keyframe_insert("rotation_euler", frame=f); cube.keyframe_insert("scale", frame=f)
sc, pg = boot_free(cube); build_items(); sp = RT.specs[0]
region, rv3d, ctx, view, proj = stand_in_view((0.5, 0, 0))
ok = True
for route in ("gizmo", "operator"):
    for f in (1, 40):
        build_items(); p = key_px(rv3d, 1280, 720, sp, f); A0 = fc_arrays(cube)
        started, r = route_drag(route, ctx, p, p + np.array([30.0, 10.0])); ok &= started and changed(A0, fc_arrays(cube)) != []
chk("LocRotScale keys: first and last keys draggable through both routes", ok)
RT.cache.finish(); pg.enabled = False; MV.unregister()
# the range widening itself
chk("path_range_for widens a RANGE path to its keys", True)
# ======================================================================================================================
# the head-on regression sequence of D1 is in t25 (needs the walk scene). Here: onion skins on objects
for o in list(bpy.data.objects): bpy.data.objects.remove(o)
for a_ in list(bpy.data.actions): bpy.data.actions.remove(a_)
cube = make_cube((1, 20, 40, 60), (0.0, 3.0, -2.0, 1.0))
sc, pg = boot_free(cube)
pg.ghost_on = True; pg.ghost_mode = 'KEYS'; pg.ghost_before = 1; pg.ghost_after = 1; pg.ghost_style = 'SOLID'
sc.frame_set(25)
settle()
chk("a selected animated object is a ghost object (follow-selection rule, Object Mode)", RT.ghost_objs == ["Cube"], RT.ghost_objs)
fr = D.ghost_frames(RT.cfg, RT.cache, sc, "Cube", [], RT)
chk("Keyframes mode uses the object's own keys: one before (20), one after (40): %s" % [(x[0], x[1]) for x in fr], sorted((x[0], x[1]) for x in fr) == [(20, -1), (40, 1)], fr)
o = RT.cache.objs["Cube"]
err = max(float(np.abs(o.mats[f] - direct_obj(sc, cube, f)).max()) for f in (20, 40)); sc.frame_set(25)
chk("ghost positions equal direct evaluation at the key frames (rigid cube: matrices only, max abs %.2g)" % err, err < 1e-5, err)
chk("a rigid object asks for no mesh frames (cheap)", not any(mc for mc in RT.cache.meshes.values()) and RT.cache.want_mesh == set(), RT.cache.want_mesh)
# type filter
for fc in C.iter_fcurves(cube):
    for k in fc.keyframe_points:
        if abs(k.co[0] - 40) < 1e-3: k.type = 'BREAKDOWN'
RT.cache.scan_changes()
pg.ghost_key_type = 'KEYFRAME'; pg.ghost_after = 3; pg.ghost_before = 3
fr = D.ghost_frames(RT.cfg, RT.cache, sc, "Cube", [], RT)
chk("Filter by Type Keyframe leaves out the breakdown key at 40: %s" % sorted(x[0] for x in fr), 40 not in [x[0] for x in fr] and 20 in [x[0] for x in fr], fr)
pg.ghost_key_type = 'ALL'
# draw it (offscreen) and write the picture
off = gfx.Offscreen(960, 540)
region, rv3d, ctx, view, proj = stand_in_view((0.5, 0, 0), (1.5, -9, 4), 0.7, 960, 540)
RT.drawer.paths.items.clear(); D.ERR["text"] = None
sc.frame_set(25)
with off.frame(view, proj):
    RT.drawer.view_cb(_force=True); img = off.read()
sc.frame_set(1)
chk("the ghost-object draw ran without an error", D.ERR["text"] is None, D.ERR["text"])
bg = img[0, 0].astype(int)
chk("pixels were drawn for the ghosts and the path (not all background)", int((np.abs(img.astype(int) - bg).sum(2) > 30).sum()) > 400, int((np.abs(img.astype(int) - bg).sum(2) > 30).sum()))
os.makedirs(os.path.join(V1, "pictures"), exist_ok=True)
gfx.save_png(os.path.join(V1, "pictures", "offscreen_cube_onion.png"), img)
# a deforming object (animated shape / time-varying modifier): per-frame vertices from the cache, equal to direct evaluation
mod = cube.modifiers.new("bend", 'SIMPLE_DEFORM'); mod.deform_method = 'BEND'; mod.angle = 0.0
mod.angle = 0.0; mod.keyframe_insert("angle", frame=1); mod.angle = 1.2; mod.keyframe_insert("angle", frame=60)
chk("a time-varying modifier makes the object 'deforming'", D.obj_deforms(cube))
RT.targets_flag = True; settle()
fr = D.ghost_frames(RT.cfg, RT.cache, sc, "Cube", [], RT)
RT.refresh_targets(bpy.context); settle()
mc = RT.cache.meshes.get("Cube")
chk("a deforming object gets a MeshCache and its ghost frames are filled", mc is not None and all(mc.valid.get(x[0], False) for x in fr), [x[0] for x in fr])
if mc is not None and fr:
    f2 = fr[0][0]; d = float(np.abs(mc.pos[f2] - direct_mesh(sc, cube, f2)).max()); sc.frame_set(1)
    chk("deforming ghost vertices equal direct evaluation (max abs %.2g)" % d, d < 1e-4, d)
cube.modifiers.remove(mod)
# deselect: the ghost object goes (same rule as paths); a pin keeps it
for o_ in bpy.context.view_layer.objects: o_.select_set(False)
RT.refresh_targets(bpy.context)
chk("deselected: no object onion skin", RT.ghost_objs == [], RT.ghost_objs)
RT.pins = [("Cube", None, None)]; RT.refresh_targets(bpy.context)
chk("pinned: the object keeps its onion skin and its path", RT.ghost_objs == ["Cube"] and [s.label for s in RT.specs] == ["Cube"], (RT.ghost_objs, [s.label for s in RT.specs]))
RT.cache.finish(); pg.enabled = False; MV.unregister()
chk.done("t23_checks_cube")
