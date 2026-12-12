"""Bug 11, the cases where frame dots sit on the first key's pixel: (A) the first key is the only key (the state right after the first
Insert Keyframe), (B) a hold after the first key (LocRotScale keyed again at 20 after only rotating the cube), (C) the plain case.
For each playhead: what pick() returns on the key's centre, and what a gizmo press there starts (gesture kind or the refusal).
-- none <tag>"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from simwin import *

tag = args()[1]
rows = Rows("b11 cases [%s]" % tag)
sc = bpy.context.scene
MV.register()
pg = bpy.context.window_manager.motion_view
RT.setup(R.CfgView(pg, RT), sc)
v3d = None
for scr in bpy.data.screens:
    for ar in scr.areas:
        if ar.type == 'VIEW_3D' and v3d is None:
            reg = [r for r in ar.regions if r.type == 'WINDOW'][0]
            v3d = (ar.spaces.active.region_3d, max(reg.width, 400), max(reg.height, 300))
Wr, Hr = v3d[1], v3d[2]
region = types.SimpleNamespace(width=Wr, height=Hr)
rv3d = types.SimpleNamespace(perspective_matrix=v3d[0].perspective_matrix)
ctx = types.SimpleNamespace(region=region, region_data=rv3d, area=None, space_data=None, scene=sc, window=None,
                            workspace=types.SimpleNamespace(status_text_set=lambda t: None))
CASES = {
    "A only key": [(1, (0, 0, 0), (0, 0, 0))],
    "B hold after the first key": [(1, (0, 0, 0), (0, 0, 0)), (20, (0, 0, 0), (0, 0, 0.8)), (40, (4, 0, 0), (0, 0, 0.8))],
    "C moved at every key": [(1, (0, 0, 0), (0, 0, 0)), (20, (4, 0, 0), (0, 0, 0)), (40, (4, 3, 1), (0, 0, 0))],
}
for name, keys in CASES.items():
    pg.enabled = False
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    for a_ in list(bpy.data.actions):
        bpy.data.actions.remove(a_)
    bpy.ops.mesh.primitive_cube_add()
    cube = bpy.context.object
    cube.name = "Cube"
    sc.frame_start, sc.frame_end = 1, 250
    for f, loc, rot in keys:
        sc.frame_set(f)
        cube.location, cube.rotation_euler = loc, rot
        for p in ("location", "rotation_euler", "scale"):
            cube.keyframe_insert(p, frame=f)
    for o in bpy.context.view_layer.objects:
        o.select_set(o == cube)
    bpy.context.view_layer.objects.active = cube
    pg.enabled = True
    RT.targets_flag = True
    for cur in (1, 20, 41, 60, 120):
        sc.frame_set(cur)
        RT.targets_flag = True
        for _ in range(30):
            RT.tick()
        sp = RT.specs[0]
        f0, f1, st = P.path_range_for(RT.cache, RT.cfg, sc, sp, cube)
        RT.drawer.paths.items[sp.key] = dict(pd=P.build_path(RT.cache, sp, f0, f1, st, RT.cfg, sc))
        RT.pickcache = None
        pd = RT.drawer.paths.items[sp.key]["pd"]
        xy, _ = E.project_to_region(rv3d, Wr, Hr, np.nan_to_num(pd.pos))
        c = xy[int(np.nonzero(pd.frames == 1)[0][0])]
        h = E.pick(RT, region, rv3d, (float(c[0]), float(c[1])), cur_frame=cur)
        RT.sel = {}
        gz = types.SimpleNamespace(is_highlight=True)
        t = GZ.MV_GT_path.test_select(gz, ctx, (float(c[0]), float(c[1])))
        hv = RT.hover
        r = GZ.MV_GT_path.invoke(gz, ctx, mkev(c, type_='LEFTMOUSE', value='PRESS'))
        g = GZ._STATE["gesture"]
        started = (g.kind if g is not None else None)
        msg = (g.message if g is not None else "")
        GZ.MV_GT_path.exit(gz, ctx, True) if r == {'RUNNING_MODAL'} else None
        RT.edit = None
        key_ok = h is not None and h.kind == E.KEY
        rows("%s, playhead %d: on the first key's centre pick -> %s; a press starts %s %s" % (name, cur, h, started if r == {'RUNNING_MODAL'} else "nothing (passes to the tool)", msg),
             key_ok and (h.frame == 1 or name.startswith("B")) and r == {'RUNNING_MODAL'})
rows.done("b11_cases_%s" % tag)
RT.cache.finish(); pg.enabled = False; MV.unregister()
