"""shared helpers for the headless tests"""
import sys, os, json, time, types, math
HERE = os.path.dirname(os.path.abspath(__file__))
V1 = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(V1, "code"))
import numpy as np
import bpy
import motion_view as MV
from motion_view import mv_cache as C, mv_paths as P, mv_manip as M, mv_draw as D, mv_runtime as R, mv_ops as O
OUT = os.path.join(HERE, "out")
os.makedirs(OUT, exist_ok=True)
SCENES = os.path.join(V1, "scenes")
SCENE_FILES = dict(biped=os.path.join(SCENES, "biped_walk.blend"), tentacle=os.path.join(SCENES, "tentacle_wall.blend"), rigify=os.path.join(SCENES, "rigify_arm_swing.blend"))
ARM = dict(biped="PLAIN ARMATURE A", tentacle="PLAIN ARMATURE T12", rigify="RIG BIPED Light")


def args():
    return sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []


def cfg(**kw):
    d = dict(C.DEFAULTS)
    d.update(kw)
    return types.SimpleNamespace(**d)


def save(name, obj):
    with open(os.path.join(OUT, name + ".json"), "w") as f:
        json.dump(obj, f, indent=1, default=lambda o: float(o) if hasattr(o, "__float__") else str(o))


class Check:
    def __init__(self, title):
        self.title, self.rows, self.fail = title, [], 0

    def __call__(self, name, ok, value=None, note=""):
        try:
            json.dumps(value, default=str)
        except TypeError:
            value = repr(value)
        self.rows.append(dict(name=name, ok=bool(ok), value=value, note=note))
        if not ok:
            self.fail += 1
        print(("PASS " if ok else "FAIL ") + name, "" if value is None else value, note, flush=True)

    def done(self, fname):
        save(fname, dict(title=self.title, failed=self.fail, rows=self.rows))
        print("== %s: %d checks, %d failed" % (self.title, len(self.rows), self.fail))


def direct_arm(sc, arm, f):
    """world matrices of all bones at frame f through the REAL scene (moves the playhead: tests only)"""
    sc.frame_set(f)
    dg = bpy.context.evaluated_depsgraph_get()
    eo = arm.evaluated_get(dg)
    W = np.array(eo.matrix_world)
    return np.stack([W @ np.array(pb.matrix) for pb in eo.pose.bones]).astype(np.float32)


def direct_mesh(sc, ob, f):
    sc.frame_set(f)
    dg = bpy.context.evaluated_depsgraph_get()
    eo = ob.evaluated_get(dg)
    W = np.array(eo.matrix_world)
    co = np.empty(len(eo.data.vertices) * 3, np.float32)
    eo.data.vertices.foreach_get("co", co)
    return (co.reshape(-1, 3) @ W[:3, :3].T.astype(np.float32) + W[:3, 3].astype(np.float32))


def direct_obj(sc, ob, f):
    sc.frame_set(f)
    return np.array(ob.evaluated_get(bpy.context.evaluated_depsgraph_get()).matrix_world, np.float32)


def setup_cache(scene_kind, frames=None, meshes=True, bones='all', pc=None):
    sc = bpy.context.scene
    arm = bpy.data.objects[ARM[scene_kind]]
    pc = pc or C.PoseCache(sc)
    a = pc.track_arm(arm)
    pc.track_meshes(arm)
    pc.need_bones[arm.name] = set(range(len(a.bnames))) if bones == 'all' else set(bones)
    pc.set_window(sc.frame_start, sc.frame_end)
    if meshes:
        pc.want_mesh = set(frames or range(sc.frame_start, sc.frame_end + 1))
    return sc, arm, a, pc


def fill_all(pc, budget=0.05):
    t = time.perf_counter()
    n = 0
    for _guard in range(10000):
        if not pc.pending():
            break
        k = pc.fill_slice(budget)
        n += k
        if k == 0 or n > 20 * (len(pc.frames()) + 1):
            break
    pc.finish()
    return n, time.perf_counter() - t


# ---------------------------------------------------------------------------------------------------------------------
# v2 helpers
import types as _types
from motion_view import mv_edit as E, mv_gesture as G, mv_gizmo as GZ, mv_ui as UI, mv_theme as TH
RT = R.RT
BONES = dict(biped=dict(free="mixamorig:Hips", fk="mixamorig:LeftForeArm", hand="mixamorig:LeftHand"),
             rigify=dict(free="hand_ik.L", fk="upper_arm_fk.L", hand="hand_fk.L"))


def add_rotation_keys(arm, bone, frames, axis=0, amp=0.5):
    """the Rigify test scene only has location keys: give an FK bone a few rotation keys so the tip path (AIM) can be tested"""
    pb = arm.pose.bones[bone]
    pb.rotation_mode = 'QUATERNION'
    for i, f in enumerate(frames):
        v = [1.0, 0.0, 0.0, 0.0]
        q = [math.cos(amp * math.sin(i * 1.3) / 2), 0, 0, 0]
        q[1 + axis] = math.sin(amp * math.sin(i * 1.3) / 2)
        pb.rotation_quaternion = q
        pb.keyframe_insert("rotation_quaternion", frame=f)


def boot(kind, pins=(), point='BOTH', pose=True, fill=True):
    """register, switch on, pin some paths (pins = (owner, bone|None, point|None)), fill the cache, build the path items like the draw callback"""
    sc = bpy.context.scene
    MV.register()
    pg = bpy.context.window_manager.motion_view
    arm = bpy.data.objects[ARM[kind]]
    bpy.context.view_layer.objects.active = arm
    for o in bpy.context.view_layer.objects:
        o.select_set(o == arm)
    if pose and arm.mode != 'POSE':
        bpy.ops.object.mode_set(mode='POSE')
    for pb in arm.pose.bones:
        pb.select = False
    RT.setup(R.CfgView(pg, RT), sc)
    pg.use_blender_settings = False
    pg.path_type = 'RANGE'
    pg.frame_start, pg.frame_end = sc.frame_start, sc.frame_end
    pg.path_bone_point = point
    pg.enabled = True
    RT.pins = list(pins)
    RT.targets_flag = True
    settle()
    return sc, arm, pg, RT, RT.cache.arms[arm.name]


def settle(n=80):
    RT.last_update = 0.0                                  # do not wait for the 120 ms of quiet after an edit
    for _ in range(n):
        RT.tick()
        if not RT.cache.pending():
            break
    RT.cache.finish()


def build_items(sc=None):
    sc = sc or bpy.context.scene
    for sp in RT.specs:
        ob = bpy.data.objects[sp.owner]
        f0, f1, st = P.path_range_for(RT.cache, RT.cfg, sc, sp, ob)
        RT.drawer.paths.items[sp.key] = dict(pd=P.build_path(RT.cache, sp, f0, f1, st, RT.cfg, sc))


def spec_of(kind_, owner, bone=None, point='HEAD'):
    return P.PathSpec(kind_, owner, bone, point)


def fc_arrays(ob):
    return {(fc.data_path, fc.array_index): C.fcurve_arrays(fc) for fc in C.iter_fcurves(ob)}


def arrays_equal(x, y):
    return x.keys() == y.keys() and all(x[k].shape == y[k].shape and np.array_equal(x[k], y[k]) for k in x)


def changed(x, y):
    return sorted(k for k in set(x) | set(y) if k not in x or k not in y or x[k].shape != y[k].shape or not np.array_equal(x[k], y[k]))


def path_pos(spec, f):
    c = RT.cache
    if spec.kind == 'OBJ':
        return np.array(c.objs[spec.owner].mats[f][:3, 3], np.float64)
    a = c.arms[spec.owner]; m = a.mats[f][a.bidx[spec.bone]]
    return np.array(m[:3, 3] if spec.point == 'HEAD' else m[:3, 3] + m[:3, 1] * a.length[a.bidx[spec.bone]], np.float64)


def direct_point(sc, spec, f, sub=0.0):
    """world position of the path point at a (fractional) frame through the real scene: used for derivatives and dense polylines"""
    sc.frame_set(int(math.floor(f)), subframe=float(f - math.floor(f)))
    dg = bpy.context.evaluated_depsgraph_get()
    ob = bpy.data.objects[spec.owner].evaluated_get(dg)
    if spec.kind == 'OBJ':
        return np.array(ob.matrix_world.translation, np.float64)
    pb = ob.pose.bones[spec.bone]
    m = np.array(ob.matrix_world @ pb.matrix)
    ln = bpy.data.objects[spec.owner].data.bones[spec.bone].length
    return m[:3, 3] if spec.point == 'HEAD' else m[:3, 3] + m[:3, 1] * ln


def key_frames_nonflat(spec, side='R', thr=1e-3):
    """key frames of a path whose handle on `side` is not zero length (so a direction exists), interior keys only"""
    c = RT.cache
    ks = [int(round(k)) for k in (C.key_frames_of_bone(c.arms[spec.owner], spec.bone) if spec.kind == 'BONE' else C.key_frames_of_object(c.objs[spec.owner]))]
    out = []
    for f in ks[1:-1]:
        hm = E.handle_model_for(RT, spec, f)
        if hm is not None and np.linalg.norm(hm[side] - hm["key"]) > thr:
            out.append(f)
    if not out and thr >= 0:
        return key_frames_nonflat(spec, side, -1.0)
    return out


def spec_keys(spec):
    c = RT.cache
    return [int(round(k)) for k in (C.key_frames_of_bone(c.arms[spec.owner], spec.bone) if spec.kind == 'BONE' else C.key_frames_of_object(c.objs[spec.owner]))]


def pick_segment(spec, min_gap=4, nth=0):
    ks = spec_keys(spec)
    segs = [(a_, b_) for a_, b_ in zip(ks[:-1], ks[1:]) if b_ - a_ >= min_gap]
    if not segs:                                          # short segments only (a bouncing ball): the longest ones, at least 2 frames
        segs = sorted([(a_, b_) for a_, b_ in zip(ks[:-1], ks[1:]) if b_ - a_ >= 2], key=lambda t: -(t[1] - t[0]))
    return segs[min(nth, len(segs) - 1)]


def dense_polyline(sc, spec, t0, t1, step=0.05):
    fr = np.arange(t0, t1 + 1e-9, step)
    pts = np.array([direct_point(sc, spec, f) for f in fr])
    sc.frame_set(sc.frame_start)
    return fr, pts


def dist_to_polyline(pts, poly):
    """distance of each point to the polyline (piecewise linear) through `poly`"""
    A, B = poly[:-1], poly[1:]
    AB = B - A
    den = np.maximum((AB * AB).sum(1), 1e-18)
    out = []
    for p in pts:
        t = np.clip(((p[None] - A) * AB).sum(1) / den, 0, 1)
        out.append(float(np.linalg.norm(A + AB * t[:, None] - p[None], axis=1).min()))
    return np.array(out)


def slide_spec_for(kind, specs):
    want = "mixamorig:Hips" if kind == "biped" else "torso"
    return next(s for s in specs if s.kind == 'BONE' and s.bone == want and s.point == 'HEAD')


# ---------------------------------------------------------------------------------------------------------------------
# v3 helpers: a keyed cube on the factory scene, a stand-in 3D view
def make_cube(keys=(1, 20, 40), xs=(0.0, 3.0, -2.0), prop="location", name="Cube", select=True):
    """the factory scene's default cube (made when the factory file has none) with location keys; the playhead at the scene start"""
    sc = bpy.context.scene
    if bpy.data.objects.get(name) is None:
        bpy.ops.mesh.primitive_cube_add()
        bpy.context.object.name = name
    cube = bpy.data.objects[name]
    sc.frame_start, sc.frame_end = 1, 60
    for f, x in zip(keys, xs):
        cube.location = (x, 0, 0)
        cube.keyframe_insert(prop, frame=f)
    sc.frame_set(1)
    if select:
        for o in bpy.context.view_layer.objects: o.select_set(o == cube)
        bpy.context.view_layer.objects.active = cube
    return cube


def boot_free(cube, pins=()):
    """register and switch on Motion View for an already prepared scene (no armature needed)"""
    sc = bpy.context.scene
    MV.register(); pg = bpy.context.window_manager.motion_view
    RT.setup(R.CfgView(pg, RT), sc)
    pg.enabled = True
    RT.pins = list(pins); RT.targets_flag = True
    settle()
    return sc, pg


def stand_in_view(center, eye_offset=(0, -9, 4), fov=0.7, W=1280, H=720):
    import gfx as _gfx
    view = _gfx.look_at(tuple(np.array(center) + np.array(eye_offset)), tuple(center)); proj = _gfx.persp(fov, W / H)
    region = types.SimpleNamespace(width=W, height=H)
    rv3d = types.SimpleNamespace(perspective_matrix=proj @ view)
    ctx = types.SimpleNamespace(region=region, region_data=rv3d, area=None, workspace=types.SimpleNamespace(status_text_set=lambda t: None),
                                window_manager=types.SimpleNamespace(modal_handler_add=lambda op: True), space_data=None, scene=bpy.context.scene, window=None)
    return region, rv3d, ctx, view, proj


class Ev:
    pass


def ev(xy, shift=False, ctrl=False, alt=False, type_='MOUSEMOVE', value='NOTHING'):
    e = Ev(); e.mouse_region_x, e.mouse_region_y = float(xy[0]), float(xy[1]); e.shift, e.ctrl, e.alt, e.type, e.value = shift, ctrl, alt, type_, value; return e


def key_px(rv3d, W, H, sp, f):
    pd = RT.drawer.paths.items[sp.key]["pd"]
    i = int(np.nonzero(pd.frames == f)[0][0])
    xy, _ = E.project_to_region(rv3d, W, H, np.nan_to_num(pd.pos))
    return xy[i]


class FakeOp:
    report = lambda self, *a, **k: None
    _end = O.MV_OT_path_drag._end


def route_drag(route, ctx, press, move, shift=False, ctrl=False):
    """a full gesture through the gizmo class methods ('gizmo') or the modal operator ('operator') with stand-in events. -> (started, result)"""
    steps = [np.array(press) + (np.array(move) - np.array(press)) * (i + 1) / 4 for i in range(4)]
    if route == "gizmo":
        fs = types.SimpleNamespace(is_highlight=True)
        t = GZ.MV_GT_path.test_select(fs, ctx, press)
        r = GZ.MV_GT_path.invoke(fs, ctx, ev(press, shift, ctrl, False, 'LEFTMOUSE', 'PRESS'))
        for m in steps: GZ.MV_GT_path.modal(fs, ctx, ev(m, shift, ctrl), set())
        GZ.MV_GT_path.exit(fs, ctx, False)
        return r == {'RUNNING_MODAL'}, t
    op = FakeOp()
    r = O.MV_OT_path_drag.invoke(op, ctx, ev(press, shift, ctrl, False, 'LEFTMOUSE', 'PRESS'))
    for m in steps: O.MV_OT_path_drag.modal(op, ctx, ev(m, shift, ctrl))
    r2 = O.MV_OT_path_drag.modal(op, ctx, ev(steps[-1], shift, ctrl, False, 'LEFTMOUSE', 'RELEASE'))
    return r == {'RUNNING_MODAL'}, r2
