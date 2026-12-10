"""R6 ops: MV_OT_path_drag invoke/modal driven with stand-in context and events (the real modal needs a window): click with jitter,
real drag, refusals, Esc. Works on the original and on the patched code (MV_CODE). bforartists -b --factory-startup --python r6_ops.py"""
import sys, os, types; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rcommon import *
import scene_dep
sys.path.insert(0, os.path.join(V1, "tests"))
import gfx
from mathutils import Vector

rep = Rep(os.environ.get("R6_OUT", "r6_ops"))
S = scene_dep.build()
sc = bpy.context.scene
A, fol, cam, prop = S["A"], S["fol"], S["cam"], S["prop"]
kid = bpy.data.objects.new("Kid", None); sc.collection.objects.link(kid); kid.parent = S["mover"]
kid.rotation_euler = (0, 0, 0.3); kid.delta_location = (0.1, 0, 0)
key_set(kid, "location", 1, (1, 0, 1)); key_set(kid, "location", 40, (1, 2, 1))
key_set(kid, "rotation_euler", 1, (0, 0, 0)); key_set(kid, "rotation_euler", 40, (0, 0, 1.0))
sc.frame_set(12)
RT = R.RT
cf = cfg(use_blender_settings=False, path_type='RANGE', frame_start=1, frame_end=40, frame_step=1, ghost_on=False, breakdown_insert=True, two_bone=False)
RT.setup(cf, sc)
RT.active = True
RT.cache = C.PoseCache(sc)
a = RT.cache.track_arm(A)
for o in (fol, cam, prop, kid):
    RT.cache.track_obj(o)
RT.cache.need_bones[A.name] = set(range(len(a.bnames)))
RT.cache.set_window(1, 40)
fill_all(RT.cache)
SPECS = {"root": P.PathSpec('BONE', A.name, "root", 'HEAD'), "locked": P.PathSpec('BONE', A.name, "locked", 'HEAD'),
         "upper_tip": P.PathSpec('BONE', A.name, "upper", 'TIP'), "hand_tip": P.PathSpec('BONE', A.name, "hand", 'TIP'),
         "cr_dst_tip": P.PathSpec('BONE', A.name, "cr_dst", 'TIP'), "drv_tip": P.PathSpec('BONE', A.name, "drv", 'TIP'),
         "Follower": P.PathSpec('OBJ', fol.name), "Cam": P.PathSpec('OBJ', cam.name), "Prop": P.PathSpec('OBJ', prop.name), "Kid": P.PathSpec('OBJ', kid.name)}
W, H = 1280, 720
view = gfx.look_at((6.0, -14.0, 4.0), (3.0, 0.0, 2.0)); proj = gfx.persp(0.9, W / H)
region = types.SimpleNamespace(width=W, height=H)
rv3d = types.SimpleNamespace(perspective_matrix=proj @ view, view_matrix=view, window_matrix=proj, view_perspective='PERSP', is_perspective=True,
                             view_rotation=view.to_3x3().inverted().to_quaternion(), view_location=Vector((3, 0, 2)), view_distance=15.0)
msgs = []
ctx = types.SimpleNamespace(region=region, region_data=rv3d, scene=sc, preferences=bpy.context.preferences, area=None,
                            window_manager=types.SimpleNamespace(modal_handler_add=lambda op: None),
                            window=types.SimpleNamespace(cursor_set=lambda c: None), workspace=types.SimpleNamespace(status_text_set=lambda t: None))


class Op:
    pass


for n in ("invoke", "modal", "_pick", "_retime", "_tag_view", "_finish", "_end"):
    setattr(Op, n, getattr(O.MV_OT_path_drag, n))
Op.report = lambda self, lvl, msg: msgs.append(msg)


class Ev:
    def __init__(self, xy, type='MOUSEMOVE', value='NOTHING', shift=False, alt=False):
        self.mouse_region_x, self.mouse_region_y = float(xy[0]), float(xy[1])
        self.type, self.value, self.shift, self.alt = type, value, shift, alt


def arrays():
    out = {}
    for idb in (A, fol, cam, prop, kid):
        for fc in C.iter_fcurves(idb):
            out[(idb.name, fc.data_path, fc.array_index)] = C.fcurve_arrays(fc)
    return out


def nchanged(x, y):
    return sum(1 for k in set(x) | set(y) if k not in x or k not in y or x[k].shape != y[k].shape or not np.array_equal(x[k], y[k]))


def run(label, key, frame, moves, end='RELEASE'):
    RT.specs = [SPECS[key]]
    RT.drawer.paths.items = {}
    RT.cache.scan_changes(); fill_all(RT.cache)
    sp = SPECS[key]
    pd = P.build_path(RT.cache, sp, 1, 40, 1, cf, sc)
    RT.drawer.paths.items[sp.key] = dict(pd=pd)
    xy, _ = D.project_to_region(rv3d, W, H, np.nan_to_num(pd.pos))
    p = xy[frame - 1]
    A0 = arrays()
    msgs.clear()
    op = Op()
    r0 = op.invoke(ctx, Ev(p, 'LEFTMOUSE', 'PRESS'))
    res = None
    if 'RUNNING_MODAL' in r0:
        for d in moves:
            op.modal(ctx, Ev(p + np.array(d)))
        res = op.modal(ctx, Ev(p + np.array(moves[-1] if moves else (0, 0)), 'LEFTMOUSE' if end == 'RELEASE' else 'ESC', 'RELEASE' if end == 'RELEASE' else 'PRESS'))
    A1 = arrays()
    got = None
    if res and 'FINISHED' in res:
        if sp.kind == 'OBJ':
            got = direct_obj(sc, bpy.data.objects[sp.owner], frame)[:3, 3]
            T = op.s.p0 + (M.plane_hit(np.array(__import__("bpy_extras").view3d_utils.region_2d_to_origin_3d(region, rv3d, tuple(p + np.array(moves[-1])))),
                                         np.array(__import__("bpy_extras").view3d_utils.region_2d_to_vector_3d(region, rv3d, tuple(p + np.array(moves[-1])))), op.p0, op.vdir) - op.p0)
            got = round(float(np.linalg.norm(got - T)) * 1000, 2)
            sc.frame_set(12)
    rep(label, dict(invoke=sorted(r0), end=sorted(res) if res else None, curves_changed=nchanged(A0, A1), message=list(msgs), obj_point_error_mm=got))
    # undo whatever was written so the next case starts clean
    if nchanged(A0, A1) and hasattr(op, "s"):
        op.s.cancel()


run("click on a plain dot (root frame 3), 1 px jitter, release", "root", 3, [(1, 0)])
run("click on a plain dot (root frame 3), 2 px jitter, release", "root", 3, [(2, 1)])
run("click on a key square (root frame 20), no move, release", "root", 20, [])
run("real drag of root key 20 by 30 px", "root", 20, [(5, 0), (15, 5), (30, 10)])
run("drag then Esc", "root", 20, [(30, 10)], end='ESC')
run("locked bone head @40", "locked", 40, [(30, 10)])
run("upper tip under IK @20", "upper_tip", 20, [(30, 10)])
run("hand tip @20 (free rotation, parent in IK)", "hand_tip", 20, [(30, 10)])
run("cr_dst tip (Copy Rotation) @20", "cr_dst_tip", 20, [(30, 10)])
run("drv tip (driven rot z) @20", "drv_tip", 20, [(30, 10)])
run("Follower (Child Of) @20", "Follower", 20, [(30, 10)])
run("Prop (bone parent) @7", "Prop", 7, [(30, 10)])
run("Cam (animated parent, Track To) key @40, playhead 12", "Cam", 40, [(30, 10)])
run("Cam @1 key, playhead 12", "Cam", 1, [(30, 10)])
run("Kid (animated parent, no constraint, rotation + delta) key @40, playhead 12", "Kid", 40, [(30, 10)])
rep("bl_options", sorted(O.MV_OT_path_drag.bl_options))
rep.save()
