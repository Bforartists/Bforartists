"""shared helpers for the headless tests"""
import sys, os, json, time, types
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
