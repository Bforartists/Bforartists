"""Helpers for the 7176 native ghost cache prototype. Not run directly.
Reads the Python spike's helpers (r_common) from the spike folder, read only."""
import sys, os, json, time, tempfile
os.environ.setdefault("PYTHONDONTWRITEBYTECODE", "1")
sys.dont_write_bytecode = True
REVIEW = r"C:\3D_Stuff\bfa_spikes\7176-onion-skin\review"
SPIKE = r"C:\3D_Stuff\bfa_spikes\7176-onion-skin"
sys.path.insert(0, REVIEW)
import bpy
import numpy as np
from r_common import open_char, find_rig, deps_of, key_motion, world_verts, GHOST_OFFSETS, CUR, med
HERE = os.path.dirname(os.path.abspath(__file__))
RESULTS = os.path.join(os.path.dirname(HERE), "results")
os.makedirs(RESULTS, exist_ok=True)
TMP = os.path.join(RESULTS, "tmp"); os.makedirs(TMP, exist_ok=True)
pc = time.perf_counter
OFFS = " ".join(str(o) for o in GHOST_OFFSETS)

def args():
    return sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []

_n = [0]
def op(action, **kw):
    """Call the test operator, return its JSON result (written to a file by the operator)."""
    _n[0] += 1
    path = kw.pop("filepath", None)
    resfile = path + ".json" if path else os.path.join(TMP, "r%d_%d.json" % (os.getpid(), _n[0]))
    path = path or resfile
    if os.path.exists(resfile): os.remove(resfile)
    kw.setdefault("offsets", OFFS)
    kw.setdefault("frame", CUR)
    t0 = pc()
    err = None
    try:
        r = bpy.ops.anim.bfa_ghost_cache_test(action=action, filepath=path, **kw)
    except RuntimeError as e:
        r = {"ERROR"}; err = str(e).strip()[:160]
    wall = (pc() - t0) * 1e3
    d = json.loads(_open(resfile)) if os.path.exists(resfile) else {}
    d["_wall_ms"] = wall; d["_ret"] = list(r)
    if err: d["_error"] = err
    return d

def load_real(key, simplify_test=False):
    info = open_char(key)
    sc = bpy.context.scene; vl = bpy.context.view_layer
    rig = find_rig(); meshes, others = deps_of(rig)
    targets = sorted([o for o in meshes if o.name in vl.objects and o.visible_get()], key=lambda o: o.name)
    rig.animation_data_create()
    act = bpy.data.actions.new("n_test"); rig.animation_data.action = act
    keyed = key_motion(rig)
    sc.frame_set(CUR)
    return info, rig, targets, keyed

def truth_frames(targets, frames, scene=None):
    sc = scene or bpy.context.scene
    cur = sc.frame_current
    out = {}
    for f in frames:
        sc.frame_set(f)
        d = sc.view_layers[0].depsgraph if scene else bpy.context.evaluated_depsgraph_get()
        out[f] = np.concatenate([world_verts(o.evaluated_get(d)) for o in targets]) if targets else np.zeros((0, 3), np.float32)
    sc.frame_set(cur)
    return out

def read_dump(base, frames):
    out = {}
    for f in frames:
        p = "%s.%d.bin" % (base, f)
        out[f] = np.fromfile(p, np.float32).reshape(-1, 3) if os.path.exists(p) else None
    return out

def dump_and_compare(rig_name, targets, frames, tag="d", scene=None):
    base = os.path.join(TMP, "dump_%d_%s" % (os.getpid(), tag))
    op("DUMP", object=rig_name, filepath=base)
    got = read_dump(base, frames)
    truth = truth_frames(targets, frames, scene)
    res = {}
    for f in frames:
        g, t = got[f], truth[f]
        if g is None: res[f] = None
        elif g.shape != t.shape: res[f] = "shape %s vs %s" % (g.shape, t.shape)
        else: res[f] = float(np.abs(g - t).max()) if len(g) else 0.0
    return res

def _open(p):
    with open(p, encoding="utf-8") as f:
        return f.read()
def save(name, data):
    p = os.path.join(RESULTS, name)
    with open(p, "w") as f:
        json.dump(data, f, indent=1, default=str)
    return p

def pick_effective_bone(rig, targets, candidates):
    """First pose bone whose location edit visibly moves the mesh (an unkeyed channel: only rotation is keyed)."""
    vl = bpy.context.view_layer
    def snap():
        vl.update(); d = bpy.context.evaluated_depsgraph_get()
        return np.concatenate([world_verts(o.evaluated_get(d)) for o in targets])
    base = snap()
    for name in candidates:
        pb = rig.pose.bones[name]
        if any(pb.lock_location): continue
        old = tuple(pb.location); pb.location[1] = old[1] + 0.3
        moved = float(np.abs(snap() - base).max()); pb.location = old
        if moved > 1e-3:
            vl.update(); return name, moved
    vl.update()
    return None, 0.0


def load_standin(size):
    """Stand-in character of the Python spike: generated Rigify rig (706 bones) + tube mesh, S=25k, M=97k, L=497k vertices."""
    sys.path.insert(0, SPIKE)
    import common as sc_common
    bpy.ops.wm.open_mainfile(filepath=os.path.join(SPIKE, sc_common.SIZES[size]), load_ui=False, use_scripts=False)
    rig = bpy.data.objects["rig"]; mesh = bpy.data.objects["character"]
    rig.animation_data_create()
    sc_common.make_walk(rig)
    sc = bpy.context.scene; sc.frame_set(CUR)
    return dict(file=sc_common.SIZES[size]), rig, [mesh], []

def bones_truth(rig, frames):
    sc = bpy.context.scene; cur = sc.frame_current; out = {}
    for f in frames:
        sc.frame_set(f); d = bpy.context.evaluated_depsgraph_get(); re = rig.evaluated_get(d)
        mw = np.array(re.matrix_world, np.float64)
        h = np.array([list(pb.head) for pb in re.pose.bones], np.float64); t = np.array([list(pb.tail) for pb in re.pose.bones], np.float64)
        w = lambda a: (a @ mw[:3, :3].T + mw[:3, 3]).astype(np.float32)
        out[f] = np.concatenate([w(h), w(t)])
    sc.frame_set(cur)
    return out

def pick_effective_edit(rig, targets, candidates):
    """Like pick_effective_bone, also tries scale (stand-in rigs key location). Returns (bone, moved, attr, idx, delta)."""
    vl = bpy.context.view_layer
    def snap():
        vl.update(); d = bpy.context.evaluated_depsgraph_get()
        return np.concatenate([world_verts(o.evaluated_get(d)) for o in targets])
    base = snap()
    for attr, idx, delta, lockattr in (("location", 1, 0.3, "lock_location"), ("scale", 1, 0.5, "lock_scale"), ("rotation_euler", 0, 0.6, "lock_rotation")):
        for name in candidates:
            pb = rig.pose.bones[name]
            if getattr(pb, lockattr)[idx]: continue
            if attr == "rotation_euler": pb.rotation_mode = 'XYZ'
            v = getattr(pb, attr); old = v[idx]; v[idx] = old + delta
            moved = float(np.abs(snap() - base).max()); v[idx] = old
            if moved > 1e-3:
                vl.update(); return name, moved, attr, idx, delta
    vl.update()
    return None, 0.0, None, 0, 0.0
