"""T8: hit-testing and the mouse -> world mapping of the path drag, with stand-ins for the region and the event (the modal operator itself needs a window). -- <biped|rigify>"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
import gfx, math, types
from bpy_extras import view3d_utils
from mathutils import Matrix, Vector
kind = args()[0]
chk = Check("T8 hit-test and mouse mapping: " + kind)
sc = bpy.context.scene
MV.register(); pg = bpy.context.window_manager.motion_view
arm = bpy.data.objects[ARM[kind]]
bpy.context.view_layer.objects.active = arm
RT = R.RT; RT.setup(R.CfgView(pg, RT), sc)
bones = ["mixamorig:LeftHand", "mixamorig:Hips"] if kind == "biped" else ["foot_ik.L", "hand_ik.L"]
pg.enabled = True; pg.use_blender_settings = False; pg.path_type = 'RANGE'; pg.frame_start, pg.frame_end = sc.frame_start, sc.frame_end
RT.pins = [(arm.name, bones[0], 'HEAD'), (arm.name, bones[1], 'TIP')] if kind != 'biped' else [(arm.name, bones[1], 'HEAD'), (arm.name, bones[0], 'TIP')]
for _ in range(60):
    RT.tick()
    if not RT.cache.pending(): break
W, Hh = 1280, 720
base = np.array(arm.matrix_world.translation)
eye = (3.0, -3.4, 2.7) if kind == "biped" else tuple(base + (2.4, -2.4, 2.6)); tgt = (0, -0.7, 0.95) if kind == "biped" else tuple(base + (0, 0, 0.95))
view = gfx.look_at(eye, tgt); proj = gfx.persp(0.7, W / Hh)
persp_m = proj @ view
region = types.SimpleNamespace(width=W, height=Hh)
rv3d = types.SimpleNamespace(perspective_matrix=persp_m, view_matrix=view, window_matrix=proj, view_perspective='PERSP', is_perspective=True,
                             view_rotation=view.to_3x3().inverted().to_quaternion(), view_location=Vector(tgt), view_distance=5.0)
# build the path items the way the draw callback does (no gpu needed for the data)
class FakeLayer: pass
pl = RT.drawer.paths
for sp in RT.specs:
    ob = bpy.data.objects[sp.owner]; f0, f1, st = P.path_range(RT.cfg, sc, ob, sp.kind == 'BONE')
    pl.items[sp.key] = dict(pd=P.build_path(RT.cache, sp, f0, f1, st, RT.cfg, sc))
class Ev: pass
def event_at(xy):
    e = Ev(); e.mouse_region_x, e.mouse_region_y = float(xy[0]), float(xy[1]); e.shift = False; e.alt = False; return e
ctx = types.SimpleNamespace(region=region, region_data=rv3d, scene=sc)
dummy = None
picker = O.MV_OT_path_drag._pick
# project a key point and a plain point
spec_t = RT.specs[0]; pd = pl.items[spec_t.key]["pd"]
xy, front = D.project_to_region(rv3d, W, Hh, np.nan_to_num(pd.pos))
def nn(i):
    d = np.linalg.norm(xy - xy[i], axis=1); d[i] = 1e9; d[~pd.have] = 1e9
    return d.min()
keys_idx = [int(i) for i in np.nonzero(pd.iskey & pd.have)[0]]; plain_idx = [int(i) for i in np.nonzero(~pd.iskey & pd.have)[0]]
ki = max(keys_idx, key=nn); pi = max(plain_idx, key=nn)
res_nn = (nn(ki), nn(pi))
for label, i, want_key in (("a key point", ki, True), ("a plain frame point", pi, False)):
    hit = picker(dummy, ctx, event_at(xy[i] + np.array([0.8, -0.6])))
    chk("pick %s (1 px off): right path and frame" % label, hit is not None and hit[0].key == spec_t.key and hit[2] == int(pd.frames[i]) and hit[3] == want_key, hit and (hit[0].label, hit[2], hit[3]))
chk("far from every path: no hit (the click passes through to the normal tool)", picker(dummy, ctx, event_at((5, 5))) is None)
# key wins over a plain point when both are close: put the mouse halfway between a key and its neighbour
j = ki + 1 if not pd.iskey[ki + 1] else ki - 1
j = int(np.argmin(np.where(np.arange(len(xy)) == ki, 1e9, np.linalg.norm(xy - xy[ki], axis=1) + np.where(pd.have, 0, 1e9))))
mid = (xy[ki] + xy[j]) / 2
hit = picker(dummy, ctx, event_at(mid))
chk("between a key and a plain point the key wins", hit is not None and hit[3] is True, hit and (hit[2], hit[3]))
# mouse ray -> plane through the point -> target; then the drag moves the pose there
co = (xy[ki][0] + 40, xy[ki][1] - 25)
ro = np.array(view3d_utils.region_2d_to_origin_3d(region, rv3d, co)); rd = np.array(view3d_utils.region_2d_to_vector_3d(region, rv3d, co))
vdir = np.array(rv3d.view_rotation @ Vector((0, 0, -1)), np.float32)
T = M.plane_hit(ro, rd, pd.pos[ki], vdir)
back, _ = D.project_to_region(rv3d, W, Hh, T[None].astype(np.float32))
chk("the mouse point maps to a world point that projects back onto the mouse (px)", float(np.linalg.norm(back[0] - np.array(co))) < 0.5, float(np.linalg.norm(back[0] - np.array(co))))
chk("and lies in the view plane through the dragged point (m off the plane)", abs(float((T - pd.pos[ki]) @ vdir)) < 1e-4, float((T - pd.pos[ki]) @ vdir))
s = M.DragSession(RT.cache, spec_t, int(pd.frames[ki]), RT.cfg)
s.update(T, budget=1.0)
if spec_t.point == 'TIP':
    d = direct_arm(sc, arm, int(pd.frames[ki]))[RT.cache.arms[arm.name].bidx[spec_t.bone]]
    head = d[:3, 3]; tip = head + d[:3, 1] * RT.cache.arms[arm.name].length[RT.cache.arms[arm.name].bidx[spec_t.bone]]
    dirn = (T - head) / np.linalg.norm(T - head)
    ang = math.degrees(math.acos(float(np.clip(np.dot((tip - head) / np.linalg.norm(tip - head), dirn), -1, 1))))
    chk("drag through the mouse mapping: the bone aims at the mouse point (deg)", ang < 0.1, ang)
s.cancel(); RT.cache.finish()
pg.enabled = False; MV.unregister()
chk.done("t8_checks_" + kind)
