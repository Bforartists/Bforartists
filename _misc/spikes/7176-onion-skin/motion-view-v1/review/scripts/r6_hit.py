"""R6 hit test: the operator's own _pick on a dense path (250 frames, step 1, small motion) and on a pendulum path, stand-in region/rv3d.
bforartists -b --factory-startup --python r6_hit.py"""
import sys, os, types; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rcommon import *
import scene_dep
sys.path.insert(0, os.path.join(V1, "tests"))
import gfx
from mathutils import Vector

rep = Rep("r6_hit")
clear = scene_dep.clear_scene
clear()
sc = bpy.context.scene
sc.frame_start, sc.frame_end = 1, 250
A = scene_dep.make_armature("Arm", [("b", (0, 0, 0), (0, 0, 0.3), None, False), ("p", (2, 0, 0), (2, 0, 0.3), None, False)])
b = A.pose.bones["b"]
for f, x in ((1, 0.0), (100, 0.35), (250, 0.6)):
    b.location = (x, 0, 0.05 * math.sin(x * 10)); b.keyframe_insert("location", frame=f)
p = A.pose.bones["p"]                       # pendulum: out and back along the same line
for f, x in ((1, 0.0), (125, 0.5), (250, 0.0)):
    p.location = (x, 0, 0); p.keyframe_insert("location", frame=f)
for fc in C.iter_fcurves(A):
    for k in fc.keyframe_points:
        k.interpolation = 'LINEAR'
sc.frame_set(1)
RT = R.RT
cf = cfg(use_blender_settings=False, path_type='RANGE', frame_start=1, frame_end=250, frame_step=1, ghost_on=False)
RT.setup(cf, sc)
RT.cache = C.PoseCache(sc)
a = RT.cache.track_arm(A)
RT.cache.need_bones[A.name] = {0, 1}
RT.cache.set_window(1, 250)
fill_all(RT.cache)
RT.specs = [P.PathSpec('BONE', A.name, "b", 'HEAD'), P.PathSpec('BONE', A.name, "p", 'HEAD')]
for sp in RT.specs:
    RT.drawer.paths.items[sp.key] = dict(pd=P.build_path(RT.cache, sp, 1, 250, 1, cf, sc))
W, H = 1280, 720
eye, tgt = (1.0, -6.0, 0.2), (1.0, 0.0, 0.0)
view = gfx.look_at(eye, tgt); proj = gfx.persp(0.7, W / H)
region = types.SimpleNamespace(width=W, height=H)
rv3d = types.SimpleNamespace(perspective_matrix=proj @ view, view_matrix=view, window_matrix=proj, view_perspective='PERSP', is_perspective=True,
                             view_rotation=view.to_3x3().inverted().to_quaternion(), view_location=Vector(tgt), view_distance=6.0)
ctx = types.SimpleNamespace(region=region, region_data=rv3d, scene=sc)


class Ev: pass


def pick(xy):
    e = Ev(); e.mouse_region_x, e.mouse_region_y = float(xy[0]), float(xy[1]); e.shift = False; e.alt = False
    h = O.MV_OT_path_drag._pick(None, ctx, e)
    return None if h is None else (h[0].bone, h[2], h[3])


pd = RT.drawer.paths.items[RT.specs[0].key]["pd"]
xy, _ = D.project_to_region(rv3d, W, H, np.nan_to_num(pd.pos))
spacing = np.linalg.norm(np.diff(xy, axis=0), axis=1)
rep("dense path: px between frame dots (median, min)", (float(np.median(spacing)), float(spacing.min())), "drawn dot 4 px, key 9 px")
res = {}
for want in (40, 95, 98, 100, 103, 160):
    i = want - 1
    res[want] = pick(xy[i])
rep("dense path: mouse exactly on frame N -> picked (bone, frame, is_key)", res, "keys at 1,100,250")
pd2 = RT.drawer.paths.items[RT.specs[1].key]["pd"]
xy2, _ = D.project_to_region(rv3d, W, H, np.nan_to_num(pd2.pos))
res2 = {}
for cur in (1, 60, 200):
    sc.frame_current = cur
    res2[cur] = pick(xy2[49])          # frame 50 on the way out; frame 200 lies on the same spot on the way back
rep("pendulum: mouse on frame 50 (frame 200 overlaps) -> picked frame, by playhead", res2)
rep.save()
