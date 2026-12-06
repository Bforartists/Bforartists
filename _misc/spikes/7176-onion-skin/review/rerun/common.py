"""Shared helpers for spike 7176 (onion skin ghosts). Not run directly."""
import os, sys, json, time, platform
import numpy as np
import bpy
HERE = os.path.dirname(os.path.abspath(__file__))
SRC_RIG = r"C:\3D_Stuff\bfa_spikes\7175-full-body-solver\rig.blend"
RES = os.path.join(HERE, "results.json")
SIZES = {"S": "char_S.blend", "M": "char_M.blend", "L": "char_L.blend"}
GHOST_OFFSETS = [-10, -5, 5, 10, 15]
CUR_FRAME = 20

def args():
    return sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []

def save_result(key, val):
    d = {}
    if os.path.exists(RES):
        d = json.load(open(RES))
    d[key] = val
    json.dump(d, open(RES, "w"), indent=1)

def med(a):
    return float(np.median(a))

def make_walk(rig, f0=1, f1=41):
    """Walk-like loop on IK controls: feet swing and lift, hands swing, hips bob, torso twist."""
    sc = bpy.context.scene
    pb = rig.pose.bones
    def key(name, prop, idx, f, v, mode='location'):
        p = pb[name]
        getattr(p, mode)[idx] = v
        p.keyframe_insert(mode, index=idx, frame=f)
    half = (f1 - f0) / 2.0
    stride = 0.35
    for i in range(0, 9):   # 8 intervals -> keys every 5 frames
        f = f0 + i * (f1 - f0) / 8.0
        ph = 2 * np.pi * i / 8.0
        # foot_ik local axes depend on rig; use location y (forward) and z (up) -- verified visually by vertex motion test
        for side, sgn in (("L", 1), ("R", -1)):
            y = sgn * stride * np.sin(ph)
            z = max(0.0, -sgn * np.cos(ph)) * 0.15 if True else 0
            key("foot_ik." + side, 'location', 1, f, y)
            key("foot_ik." + side, 'location', 2, f, z)
            key("hand_ik." + side, 'location', 1, f, -sgn * stride * 0.8 * np.sin(ph))
        key("torso", 'location', 2, f, 0.03 * np.cos(2 * ph))
        key("hips", 'location', 1, f, 0.0)
        p = pb["torso"]
        p.rotation_mode = 'XYZ'
        p.rotation_euler[2] = 0.15 * np.sin(ph)
        p.keyframe_insert("rotation_euler", index=2, frame=f)
    sc.frame_start, sc.frame_end = f0, f1
    for p in pb:
        p.location = (0, 0, 0)

def load_size(size):
    bpy.ops.wm.open_mainfile(filepath=os.path.join(HERE, SIZES[size]))
    rig = bpy.data.objects["rig"]
    mesh = bpy.data.objects["character"]
    return rig, mesh

def fingerprint(scene=None):
    """Everything that could be disturbed by a ghost fill or draw."""
    sc = scene or bpy.context.scene
    fp = {}
    fp["frame"] = (sc.frame_current, sc.frame_subframe)
    vl = bpy.context.view_layer
    fp["selection"] = sorted(o.name for o in sc.objects if o.select_get(view_layer=vl))
    fp["active"] = vl.objects.active.name if vl.objects.active else None
    fp["scene_objects"] = sorted(o.name for o in sc.objects)
    fp["scenes"] = sorted(s.name for s in bpy.data.scenes)
    counts = {}
    for attr in dir(bpy.data):
        c = getattr(bpy.data, attr, None)
        if isinstance(c, bpy.types.bpy_prop_collection) and attr not in ("window_managers", "screens", "workspaces"):
            try:
                counts[attr] = sorted(x.name for x in c)
            except Exception:
                pass
    fp["datablocks"] = counts
    rig = bpy.data.objects.get("rig")
    ch = bpy.data.objects.get("character")
    if rig:
        fp["orig_pose_sum"] = round(pose_sum(rig), 6)
        fp["orig_action"] = rig.animation_data.action.name if rig.animation_data and rig.animation_data.action else None
    if rig and ch:
        dg = bpy.context.evaluated_depsgraph_get()
        er = rig.evaluated_get(dg)
        fp["rig_pose_hash"] = float(sum(np.array(pb.matrix.to_4x4()).sum() for pb in er.pose.bones[:200]))
        ec = ch.evaluated_get(dg)
        m = ec.to_mesh()
        co = np.empty(len(m.vertices) * 3, np.float32); m.vertices.foreach_get("co", co)
        fp["char_eval_sum"] = float(co.sum(dtype=np.float64)); fp["char_eval_nverts"] = len(m.vertices)
        ec.to_mesh_clear()
    return fp

def fp_diff(a, b):
    out = []
    for k in a:
        if k == "datablocks":
            for c in a[k]:
                if a[k][c] != b[k].get(c):
                    out.append(("datablocks." + c, a[k][c], b[k].get(c)))
        elif a[k] != b[k]:
            out.append((k, a[k], b[k]))
    return out

def read_world_mesh(ob_eval, tris=False):
    """Evaluated object -> world-space float32 positions (n,3) and optionally triangle indices."""
    m = ob_eval.to_mesh()
    n = len(m.vertices)
    co = np.empty(n * 3, np.float32); m.vertices.foreach_get("co", co); co = co.reshape(-1, 3)
    mw = np.array(ob_eval.matrix_world)
    out = co @ mw[:3, :3].T.astype(np.float32) + mw[:3, 3].astype(np.float32)
    idx = None
    if tris:
        m.calc_loop_triangles()
        nt = len(m.loop_triangles)
        idx = np.empty(nt * 3, np.int32); m.loop_triangles.foreach_get("vertices", idx); idx = idx.reshape(-1, 3)
    ob_eval.to_mesh_clear()
    return out, idx

# ---------- process memory (Windows) ----------
import ctypes
from ctypes import wintypes
class _PMC(ctypes.Structure):
    _fields_ = [("cb", wintypes.DWORD), ("PageFaultCount", wintypes.DWORD),
                ("PeakWorkingSetSize", ctypes.c_size_t), ("WorkingSetSize", ctypes.c_size_t),
                ("QuotaPeakPagedPoolUsage", ctypes.c_size_t), ("QuotaPagedPoolUsage", ctypes.c_size_t),
                ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t), ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                ("PagefileUsage", ctypes.c_size_t), ("PeakPagefileUsage", ctypes.c_size_t)]
def mem():
    """(working set MB, peak working set MB) of this process."""
    pmc = _PMC(); pmc.cb = ctypes.sizeof(pmc)
    h = ctypes.windll.kernel32.GetCurrentProcess()
    ctypes.windll.psapi.GetProcessMemoryInfo.argtypes = [wintypes.HANDLE, ctypes.POINTER(_PMC), wintypes.DWORD]
    ctypes.windll.psapi.GetProcessMemoryInfo(h, ctypes.byref(pmc), pmc.cb)
    return pmc.WorkingSetSize / 2**20, pmc.PeakWorkingSetSize / 2**20

def pose_sum(rig):
    s = 0.0
    for pb in rig.pose.bones:
        s += sum(pb.location) + sum(pb.rotation_quaternion) + sum(pb.rotation_euler) + sum(pb.scale)
    return s
