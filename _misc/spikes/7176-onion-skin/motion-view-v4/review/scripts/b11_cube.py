"""Bug 11: the default cube keyed like an animator does (Insert Keyframe on LocRotScale at frame 1, move, key at 20, move, key at 40; the
playhead left on the last key or put back to 1), Object Mode, the factory 3D view's own camera. Which pixels of the DRAWN key dot of each
key take the press as that key, as a frame dot, or as nothing (pick() and the gizmo's test_select route)? -- none <tag>"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from simwin import *
from motion_view import mv_theme as TH

tag = args()[1]
rows = Rows("b11 cube first key [%s]" % tag)
sc = bpy.context.scene
cube = bpy.data.objects.get("Cube")
if cube is None:
    bpy.ops.mesh.primitive_cube_add(); cube = bpy.context.object; cube.name = "Cube"
for o in bpy.context.view_layer.objects:
    o.select_set(o == cube)
bpy.context.view_layer.objects.active = cube
sc.frame_start, sc.frame_end = 1, 250
KEYS = [(1, (0, 0, 0)), (20, (4, 0, 0)), (40, (4, 3, 1))]
for f, loc in KEYS:
    sc.frame_set(f)
    cube.location = loc
    for p in ("location", "rotation_euler", "scale"):
        cube.keyframe_insert(p, frame=f)
# the factory Layout / Main view: its own matrices and size
v3d = None
for scr in bpy.data.screens:
    for ar in scr.areas:
        if ar.type == 'VIEW_3D' and v3d is None:
            reg = [r for r in ar.regions if r.type == 'WINDOW'][0]
            v3d = (scr.name, ar.spaces.active.region_3d, reg.width, reg.height)
print("NOTE view", v3d[0], v3d[2], v3d[3], flush=True)
MV.register()
pg = bpy.context.window_manager.motion_view
RT.setup(R.CfgView(pg, RT), sc)
pg.enabled = True
RT.targets_flag = True
for _ in range(60):
    RT.tick()
sp = RT.specs[0]
rv3d_real = v3d[1]
Wr, Hr = max(v3d[2], 400), max(v3d[3], 300)
region = types.SimpleNamespace(width=Wr, height=Hr)
rv3d = types.SimpleNamespace(perspective_matrix=rv3d_real.perspective_matrix)


def build():
    for s in RT.specs:
        f0, f1, st = P.path_range_for(RT.cache, RT.cfg, sc, s, cube)
        RT.drawer.paths.items[s.key] = dict(pd=P.build_path(RT.cache, s, f0, f1, st, RT.cfg, sc))
    RT.pickcache = None


s_ = TH.scale()
key_draw_r = (TH.key_dot(False)[1] + 2.0) * s_ * 0.5          # the drawn key dot with its outline
print("NOTE drawn key dot radius %.2f px, frame dot %.2f px, key hit radius %.1f, frame hit radius %.1f" % (
    key_draw_r, TH.frame_dot_size() * s_ * 0.5, max(E.KEY_RADIUS * TH.hit_scale(), TH.key_dot(False)[1] * s_ * 0.5 + 3 * s_), E.FRAME_RADIUS * TH.hit_scale()), flush=True)
summary = {}
for cur in (1, 20, 40, 10):
    sc.frame_set(cur)
    RT.targets_flag = True
    for _ in range(10):
        RT.tick()
    build()
    pd = RT.drawer.paths.items[sp.key]["pd"]
    xy, fr = E.project_to_region(rv3d, Wr, Hr, np.nan_to_num(pd.pos))
    for f, _l in KEYS:
        i = int(np.nonzero(pd.frames == f)[0][0])
        c = xy[i]
        n = {"KEY": 0, "FRAME": 0, "none": 0, "other": 0}
        tot = 0
        for dx in np.linspace(-key_draw_r, key_draw_r, 9):
            for dy in np.linspace(-key_draw_r, key_draw_r, 9):
                if dx * dx + dy * dy > key_draw_r * key_draw_r:
                    continue
                tot += 1
                h = E.pick(RT, region, rv3d, (c[0] + dx, c[1] + dy), cur_frame=cur)
                if h is None:
                    n["none"] += 1
                elif h.kind == E.KEY and h.frame == f:
                    n["KEY"] += 1
                elif h.kind == E.FRAME:
                    n["FRAME"] += 1
                else:
                    n["other"] += 1
        near = sorted(float(np.linalg.norm(xy[j] - c)) for j in range(len(pd.frames)) if pd.have[j] and j != i)[:3]
        summary[(cur, f)] = (n, tot)
        rows("playhead %d, key %d: of %d pixels in the drawn dot, %d take the key, %d a frame dot, %d nothing (nearest other dots %s px)" % (
            cur, f, tot, n["KEY"], n["FRAME"], n["none"], [round(x, 1) for x in near]), n["KEY"] == tot)
# selection state of the keys after keying (Blender selects every inserted key; the Timeline would deselect the older ones)
fcs = list(C.iter_fcurves(cube))
print("NOTE keyframe select flags after keyframe_insert:", [[int(k.select_control_point) for k in fc.keyframe_points] for fc in fcs[:1]], flush=True)
print("NOTE path frames", int(pd.frames.min()), int(pd.frames.max()), "keys", [int(x) for x in pd.frames[pd.iskey]], flush=True)
rows.done("b11_cube_%s" % tag)
RT.cache.finish(); pg.enabled = False; MV.unregister()
