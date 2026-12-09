"""Review helpers (independent of the implementer's n_common, writes only under review\\results).
Reads characters through the spike review's r_common (read only)."""
import sys, os, json, time
sys.dont_write_bytecode = True
SPIKE = r"C:\3D_Stuff\bfa_spikes\7176-onion-skin"
sys.path.insert(0, os.path.join(SPIKE, "review"))
import bpy
import numpy as np
from r_common import open_char, find_rig, deps_of, key_motion, world_verts, GHOST_OFFSETS, CUR, med
HERE = os.path.dirname(os.path.abspath(__file__))
RES = os.path.join(os.path.dirname(HERE), "results")
TMP = os.path.join(RES, "tmp")
os.makedirs(TMP, exist_ok=True)
pc = time.perf_counter
OFFS = " ".join(str(o) for o in GHOST_OFFSETS)
FRAMES = [CUR + o for o in GHOST_OFFSETS]


def args():
    return sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []


_n = [0]


def op(action, **kw):
    _n[0] += 1
    path = kw.pop("filepath", None)
    resfile = path + ".json" if path else os.path.join(TMP, "r%d_%d.json" % (os.getpid(), _n[0]))
    path = path or resfile
    if os.path.exists(resfile):
        os.remove(resfile)
    kw.setdefault("offsets", OFFS)
    kw.setdefault("frame", CUR)
    t0 = pc()
    err = None
    try:
        r = bpy.ops.anim.bfa_ghost_cache_test(action=action, filepath=path, **kw)
    except RuntimeError as e:
        r = {"ERROR"}
        err = str(e).strip()[:200]
    wall = (pc() - t0) * 1e3
    d = json.load(open(resfile)) if os.path.exists(resfile) else {}
    d["_wall_ms"] = wall
    d["_ret"] = list(r)
    if err:
        d["_error"] = err
    return d


def load_real(key):
    if key in ("S", "M", "L"):
        sys.path.insert(0, SPIKE)
        import common as sc_common
        bpy.ops.wm.open_mainfile(filepath=os.path.join(SPIKE, sc_common.SIZES[key]), load_ui=False, use_scripts=False)
        rig = bpy.data.objects["rig"]
        mesh = bpy.data.objects["character"]
        rig.animation_data_create()
        sc_common.make_walk(rig)
        bpy.context.scene.frame_set(CUR)
        return rig, [mesh], ["foot_ik.L", "hand_ik.L"]
    open_char(key)
    vl = bpy.context.view_layer
    rig = find_rig()
    meshes, _ = deps_of(rig)
    targets = sorted([o for o in meshes if o.name in vl.objects and o.visible_get()], key=lambda o: o.name)
    rig.animation_data_create()
    act = bpy.data.actions.new("rv_test")
    rig.animation_data.action = act
    keyed = key_motion(rig)
    bpy.context.scene.frame_set(CUR)
    return rig, targets, keyed


def truth(targets, frames=FRAMES):
    sc = bpy.context.scene
    cur = sc.frame_current
    out = {}
    for f in frames:
        sc.frame_set(f)
        d = bpy.context.evaluated_depsgraph_get()
        out[f] = np.concatenate([world_verts(o.evaluated_get(d)) for o in targets]) if targets else np.zeros((0, 3), np.float32)
    sc.frame_set(cur)
    return out


def dump(rig_name, frames=FRAMES, tag="d", **kw):
    base = os.path.join(TMP, "dump_%d_%s" % (os.getpid(), tag))
    op("DUMP", object=rig_name, filepath=base, **kw)
    out = {}
    for f in frames:
        p = "%s.%d.bin" % (base, f)
        out[f] = np.fromfile(p, np.float32).reshape(-1, 3) if os.path.exists(p) else None
        if os.path.exists(p):
            os.remove(p)
    return out


def compare(got, tru):
    res = {}
    for f in tru:
        g, t = got.get(f), tru[f]
        if g is None:
            res[f] = None
        elif g.shape != t.shape:
            res[f] = "shape %s vs %s" % (g.shape, t.shape)
        else:
            res[f] = float(np.abs(g - t).max()) if len(g) else 0.0
    return res


def maxdiff(res):
    vals = [v for v in res.values() if isinstance(v, float)]
    bad = [v for v in res.values() if not isinstance(v, float)]
    return (max(vals) if vals else None) if not bad else ("BAD", bad[:2], max(vals) if vals else None)


def save(name, data):
    p = os.path.join(RES, name)
    with open(p, "w") as f:
        json.dump(data, f, indent=1, default=str)
    print("SAVED", p)
    sys.stdout.flush()
    return p


def ptrs(rig, targets):
    sc = bpy.context.scene
    vl = bpy.context.view_layer
    return dict(main=bpy.data.as_pointer(), scene=sc.as_pointer(), view_layer=vl.as_pointer(), rig=rig.as_pointer(),
                rig_data=rig.data.as_pointer(), pose=rig.pose.as_pointer(),
                pchan0=rig.pose.bones[0].as_pointer(),
                targets=[t.as_pointer() for t in targets],
                action=rig.animation_data.action.as_pointer() if rig.animation_data and rig.animation_data.action else None)
