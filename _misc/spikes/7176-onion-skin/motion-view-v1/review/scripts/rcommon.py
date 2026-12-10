"""review helpers: load the add-on code from MV_CODE (default: the code under review), build test scenes from scratch, direct evaluation"""
import sys, os, json, time, types, math
HERE = os.path.dirname(os.path.abspath(__file__))
REVIEW = os.path.dirname(HERE)
V1 = os.path.dirname(REVIEW)
CODE = os.environ.get("MV_CODE", os.path.join(V1, "code"))
sys.dont_write_bytecode = True
sys.path.insert(0, CODE)
import numpy as np
import bpy
from mathutils import Matrix, Vector, Euler
import motion_view as MV
from motion_view import mv_cache as C, mv_paths as P, mv_manip as M, mv_draw as D, mv_runtime as R, mv_ops as O
OUT = os.path.join(REVIEW, "out")
PIC = os.path.join(REVIEW, "pictures")
TMP = os.path.join(REVIEW, "tmp")
for d in (OUT, PIC, TMP):
    os.makedirs(d, exist_ok=True)
print("MV code from", os.path.dirname(MV.__file__))


def args():
    return sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []


def cfg(**kw):
    d = dict(C.DEFAULTS)
    d.update(kw)
    return types.SimpleNamespace(**d)


class Rep:
    def __init__(self, name):
        self.name, self.rows = name, []

    def __call__(self, key, value, note=""):
        self.rows.append(dict(key=key, value=value, note=note))
        print("ROW", key, "=", json.dumps(value, default=_js), note, flush=True)

    def save(self):
        with open(os.path.join(OUT, self.name + ".json"), "w") as f:
            json.dump(self.rows, f, indent=1, default=_js)
        print("== saved", self.name)


def _js(o):
    if hasattr(o, "tolist"):
        return o.tolist()
    if hasattr(o, "__float__"):
        return float(o)
    return str(o)


def clear_scene():
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    for a in list(bpy.data.actions):
        bpy.data.actions.remove(a)


def key_set(owner, path, frame, value, idx=-1):
    """set a value then keyframe it (idx -1 = all)"""
    if isinstance(value, (list, tuple)):
        setattr(owner, path, value)
    elif idx >= 0:
        getattr(owner, path)[idx] = value
    else:
        setattr(owner, path, value)
    owner.keyframe_insert(path, index=idx, frame=frame)


def all_fcurves(idb):
    return list(C.iter_fcurves(idb))


def find_fc(idb, path, idx):
    for fc in C.iter_fcurves(idb):
        if fc.data_path == path and fc.array_index == idx:
            return fc
    return None


def direct_bones(sc, arm, f):
    sc.frame_set(f)
    dg = bpy.context.evaluated_depsgraph_get()
    eo = arm.evaluated_get(dg)
    W = np.array(eo.matrix_world)
    return np.stack([W @ np.array(pb.matrix) for pb in eo.pose.bones]).astype(np.float32)


def direct_obj(sc, ob, f):
    sc.frame_set(f)
    return np.array(ob.evaluated_get(bpy.context.evaluated_depsgraph_get()).matrix_world, np.float32)


def direct_mesh(sc, ob, f):
    sc.frame_set(f)
    dg = bpy.context.evaluated_depsgraph_get()
    eo = ob.evaluated_get(dg)
    W = np.array(eo.matrix_world)
    co = np.empty(len(eo.data.vertices) * 3, np.float32)
    eo.data.vertices.foreach_get("co", co)
    return (co.reshape(-1, 3) @ W[:3, :3].T.astype(np.float32) + W[:3, 3].astype(np.float32))


def fill_all(pc, budget=0.05, limit=20000):
    t = time.perf_counter()
    n = 0
    loops = 0
    for _ in range(limit):
        loops += 1
        if not pc.pending():
            break
        k = pc.fill_slice(budget)
        n += k
        if k == 0:
            break
    pc.finish()
    return n, time.perf_counter() - t, loops


def skinned_grid(name, arm, bones_z, res=6, size=0.3, subdiv=0):
    """a column of rings along z, weighted to bones by height: bones_z = [(bone name, z0, z1)]"""
    import bmesh
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    z0 = min(z for _, z, _ in bones_z); z1 = max(z for _, _, z in bones_z)
    bmesh.ops.create_cone(bm, cap_ends=True, segments=res * 2, radius1=size, radius2=size, depth=(z1 - z0))
    bmesh.ops.translate(bm, verts=bm.verts, vec=(0, 0, (z0 + z1) / 2))
    if subdiv:
        bmesh.ops.subdivide_edges(bm, edges=bm.edges, cuts=subdiv, use_grid_fill=True)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    for bn, a, b in bones_z:
        g = ob.vertex_groups.new(name=bn)
        idx = [v.index for v in me.vertices if a - 1e-6 <= v.co.z <= b + 1e-6]
        if idx:
            g.add(idx, 1.0, 'REPLACE')
    mod = ob.modifiers.new("Armature", 'ARMATURE')
    mod.object = arm
    ob.parent = arm
    return ob
