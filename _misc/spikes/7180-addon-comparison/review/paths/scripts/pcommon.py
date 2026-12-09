"""Review of 7180 paths area: shared setup. Independent of the first report's scripts."""
import bpy, os, sys, json, time, math
from mathutils import Vector, Matrix

OUT = r"D:\bfa_spikes_work\7180-addon-comparison\review\paths\results"
BODYMECH = r"D:\LIBRARY\RIGS\Body Mechanics Rigs CC0.blend"
EMP = 'bl_ext.user_default.editable_motion_paths'


def dump(name, obj):
    os.makedirs(OUT, exist_ok=True)
    p = os.path.join(OUT, name)
    json.dump(obj, open(p, 'w'), indent=1, default=str)
    print("WROTE", p)


def enable_emp():
    import addon_utils, importlib
    addon_utils.enable(EMP, default_set=True, persistent=False)
    api = importlib.import_module(EMP + '.api')
    core = importlib.import_module(EMP + '.core')
    state = importlib.import_module(EMP + '.state')
    return api, core, state


def make_rigify():
    import addon_utils
    addon_utils.enable('rigify', default_set=True, persistent=False)
    bpy.ops.object.armature_human_metarig_add()
    meta = bpy.context.active_object
    bpy.ops.pose.rigify_generate()
    rig = bpy.data.objects['rig']
    bpy.data.objects.remove(meta)
    return rig


def tube_mesh(rig, n_ring=256, n_len=400, name='Body'):
    """A cylinder around the rig's height, skinned by height bins to DEF spine/leg bones. ~n_ring*n_len verts."""
    import bmesh
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    zs = [(i / (n_len - 1)) * 1.8 for i in range(n_len)]
    rings = []
    for z in zs:
        ring = [bm.verts.new((0.18 * math.cos(2 * math.pi * j / n_ring), 0.18 * math.sin(2 * math.pi * j / n_ring), z)) for j in range(n_ring)]
        rings.append(ring)
    for a, b in zip(rings, rings[1:]):
        for j in range(n_ring):
            bm.faces.new((a[j], a[(j + 1) % n_ring], b[(j + 1) % n_ring], b[j]))
    bm.to_mesh(me); bm.free()
    ob = bpy.data.objects.new(name, me); bpy.context.collection.objects.link(ob)
    defs = sorted([b for b in rig.data.bones if b.use_deform and b.name.startswith('DEF-')], key=lambda b: b.head_local.z)
    groups = {b.name: ob.vertex_groups.new(name=b.name) for b in defs}
    # assign each vertex to the DEF bone whose head z is closest below (cheap, deterministic)
    heads = [(b.head_local.z, b.name) for b in defs]
    import bisect
    hz = [h[0] for h in heads]
    by = {}
    for v in me.vertices:
        i = max(0, bisect.bisect_right(hz, v.co.z) - 1)
        by.setdefault(heads[i][1], []).append(v.index)
    for n, idx in by.items():
        groups[n].add(idx, 1.0, 'REPLACE')
    mod = ob.modifiers.new('Armature', 'ARMATURE'); mod.object = rig
    ob.parent = rig
    return ob


class HandlerCounter:
    names = ('frame_change_pre', 'frame_change_post', 'depsgraph_update_pre', 'depsgraph_update_post')

    def __init__(self):
        self.log = []
        self.fns = {}
        for n in self.names:
            def fn(scene, *a, _n=n):
                self.log.append((_n, scene.name if scene else None))
            self.fns[n] = fn
            getattr(bpy.app.handlers, n).append(fn)

    def mark(self):
        return len(self.log)

    def since(self, m):
        out = {}
        for n, s in self.log[m:]:
            out.setdefault(n, {}).setdefault(s, 0)
            out[n][s] += 1
        return out

    def remove(self):
        for n, fn in self.fns.items():
            getattr(bpy.app.handlers, n).remove(fn)


def key_motion(rig, bones, frames=(1, 25, 50, 75, 100), amp=0.15, rot=True):
    for i, f in enumerate(frames):
        for j, bn in enumerate(bones):
            pb = rig.pose.bones[bn]
            if not all(pb.lock_location):
                pb.location = (amp * math.sin(i + j), amp * math.cos(i * 1.3 + j), amp * 0.5 * math.sin(i * 0.7))
                pb.keyframe_insert('location', frame=f)
            if rot:
                pb.rotation_mode = pb.rotation_mode
                if pb.rotation_mode == 'QUATERNION':
                    from mathutils import Euler
                    pb.rotation_quaternion = Euler((0.3 * math.sin(i + j), 0.2 * math.cos(i), 0.25 * math.sin(i * 0.5 + j)), 'XYZ').to_quaternion()
                    pb.keyframe_insert('rotation_quaternion', frame=f)
                else:
                    pb.rotation_euler = (0.3 * math.sin(i + j), 0.2 * math.cos(i), 0.25 * math.sin(i * 0.5 + j))
                    pb.keyframe_insert('rotation_euler', frame=f)


def wpos(rig, bn, f, tip=False):
    bpy.context.scene.frame_set(f)
    pb = rig.pose.bones[bn]
    return rig.matrix_world @ (pb.tail if tip else pb.head)
