"""One case, one method, in one headless Bforartists process (issue #7356, test bench).

Usage (run_bench.py does this): bforartists -b --factory-startup --python worker.py --
    --method <file.py> --case <name> --out <folder> [--options JSON] [--no-pictures]
Must never save a rig file and never write outside --out.
"""
import argparse
import ctypes
import ctypes.wintypes
import importlib.util
import json
import os
import sys
import time
import traceback

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import bpy
import numpy as np
from benchlib import cases as C, skeleton as SK, poses as PS, metrics as M, sheets as SH, extra as X

# The bone whose weights the coloured sheet shows, per skeleton type (first one that exists).
SHOW = {"biped": ["DEF-f_middle.01.L", "DEF-upper_arm.L"], "hand": ["DEF-f_middle.01.L"],
        "foot": ["DEF-toe_middle.01.L"], "quad": ["DEF-front_thigh.L"], "wing": ["DEF-wing.01.L"],
        "head": ["DEF-jaw"]}
PICTURE_POSES = {
    "biped": ["rest", "elbow90", "knee90", "arm_up90", "arm_down90", "hip90", "spine_twist90", "fingers90",
              "stress_crouch", "stress_kick", "stress_arms_down", "neck45"],
    "hand": ["rest", "fingers45", "fingers90", "only_index", "only_middle", "only_ring", "stress_alternate",
             "stress_alternate2", "stress_fist", "only_thumb", "wrist45", "only_pinky"],
    "foot": ["rest", "toes_curl45", "toes_curl90", "only_toe_big", "only_toe_index", "only_toe_middle",
             "only_toe_pinky", "toes_up", "ankle_down45", "stress"],
    "quad": ["rest", "front_knee90", "rear_knee90", "front_hip90", "rear_hip90", "neck_down90", "tail_up90",
             "spine_side45", "stress_sit", "stress_run", "hock90", "front_paw45"],
    "wing": ["rest", "wing_up90", "wing_down45", "wing_elbow90", "wing_wrist90", "knee90", "neck_down45",
             "tail_up45", "stress_flap", "stress_fold"],
    "head": ["rest", "neck_forward45", "neck_side45", "head_turn45", "head_turn90", "jaw_open10",
             "jaw_open20", "lids", "stress"],
}


class _Counters(ctypes.Structure):
    _fields_ = [("cb", ctypes.wintypes.DWORD), ("PageFaultCount", ctypes.wintypes.DWORD)] + \
        [(n, ctypes.c_size_t) for n in ("Peak", "Working", "QPP", "QP", "QPNP", "QNP", "Page", "PeakPage")]


def memory():
    """(working set, peak working set) of this process in bytes."""
    c = _Counters()
    c.cb = ctypes.sizeof(c)
    k = ctypes.windll.kernel32
    k.GetCurrentProcess.restype = ctypes.wintypes.HANDLE
    k.K32GetProcessMemoryInfo.argtypes = [ctypes.wintypes.HANDLE, ctypes.c_void_p, ctypes.wintypes.DWORD]
    k.K32GetProcessMemoryInfo(k.GetCurrentProcess(), ctypes.byref(c), c.cb)
    return c.Working, c.Peak


def load_method(path):
    path = os.path.abspath(path)
    sys.path.insert(0, os.path.dirname(path))
    spec = importlib.util.spec_from_file_location("bench_method", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.compute_weights


def _faces_for_file(case, piece, flip):
    """Faces as the file holds them. Measuring always uses the unflipped ones."""
    parts = {case["part_names"].index(p) for p in flip}
    return [f[::-1] if all(piece.home[i] in parts for i in f) else f for f in piece.faces]


def _add_old_groups(case, ob, how):
    everyone = list(range(len(ob.data.vertices)))
    if how == "other":
        ob.vertex_groups.new(name="pin").add(everyone[::2], 1.0, 'REPLACE')
        ob.vertex_groups.new(name="mask").add(everyone[1::3], 0.25, 'REPLACE')
        return
    names = [b["name"] for b in case["bones"]]
    groups = [ob.vertex_groups.new(name=n) for n in names]
    for i in everyone:                       # nonsense on purpose: none of it may survive
        groups[i % len(groups)].add([i], 1.0, 'REPLACE')


def build_scene(case):
    """The case as a Blender file. Object scale that was not applied, flipped faces and old groups live only here."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    how = case.get("scene", {})
    arm_scale, mesh_scale = how.get("arm_scale", 1.0), how.get("mesh_scale", 1.0)
    bones = [dict(b) for b in case["bones"]]
    for b in bones:
        for key in ("head", "tail"):
            b[key] = [v / arm_scale for v in b[key]]
        for key in ("head_radius", "tail_radius", "envelope_distance"):
            b[key] /= arm_scale
    arm = SK.build_armature(bones)
    arm.scale = (arm_scale,) * 3
    meshes = []
    for piece in case["pieces"]:
        me = bpy.data.meshes.new(piece.name)
        me.from_pydata((piece.co / mesh_scale).tolist(), [], _faces_for_file(case, piece, how.get("flip", [])))
        me.update()
        ob = bpy.data.objects.new(piece.name, me)
        ob.scale = (mesh_scale,) * 3
        bpy.context.scene.collection.objects.link(ob)
        if how.get("groups"):
            _add_old_groups(case, ob, how["groups"])
        meshes.append(ob)
    bpy.context.view_layer.update()
    for ob in bpy.context.view_layer.objects:
        ob.select_set(False)
    bpy.context.view_layer.objects.active = None
    return arm, meshes


def state(arm, meshes):
    """What a method must leave alone."""
    out = {}
    for ob in meshes:
        co = np.empty(len(ob.data.vertices) * 3, np.float32)
        ob.data.vertices.foreach_get("co", co)
        out[ob.name] = (co.tobytes(), len(ob.data.polygons), len(ob.data.edges),
                        tuple(tuple(r) for r in ob.matrix_world), ob.parent.name if ob.parent else None,
                        ob.select_get())
    out["armature"] = (tuple(tuple(r) for r in arm.matrix_world), arm.select_get())
    out["bones"] = tuple((b.name, tuple(b.head_local), tuple(b.tail_local)) for b in arm.data.bones)
    out["envelopes"] = tuple((b.head_radius, b.tail_radius) for b in arm.data.bones)
    out["mode"] = bpy.context.mode
    active = bpy.context.view_layer.objects.active
    out["active object"] = active.name if active else None
    out["objects in the file"] = tuple(sorted(o.name for o in bpy.data.objects))
    out["visibility"] = tuple((o.name, o.hide_viewport, o.hide_get()) for o in [arm] + meshes)
    out["use_deform"] = tuple(b.use_deform for b in arm.data.bones)
    out["pose"] = tuple(tuple(tuple(r) for r in pb.matrix_basis) for pb in arm.pose.bones)
    out["materials"] = tuple(len(ob.data.materials) for ob in meshes)
    # Groups that belong to no bone are the artist's own.
    out["groups of no bone"] = tuple((ob.name, g.name, tuple(
        round(e.weight, 4) for v in ob.data.vertices for e in v.groups if e.group == g.index))
        for ob in meshes for g in ob.vertex_groups if not g.name.startswith("DEF-"))
    out["other modifiers"] = tuple(tuple(m.type for m in ob.modifiers if m.type != 'ARMATURE') for ob in meshes)
    return out


def contract_check(arm, meshes, before, bones):
    after = state(arm, meshes)
    problems = []
    for key in before:
        if before[key] != after.get(key):
            what = "envelope radii" if key == "envelopes" else key
            problems.append("changed: %s" % what)
    names = {b["name"] for b in bones}
    for ob in meshes:
        mods = [m for m in ob.modifiers if m.type == 'ARMATURE']
        if len(mods) != 1 or mods[0].object != arm or not mods[0].use_vertex_groups or mods[0].use_bone_envelopes:
            problems.append("%s: needs one Armature modifier with vertex groups on, envelopes off" % ob.name)
        missing = names - {g.name for g in ob.vertex_groups}
        if missing:
            problems.append("%s: %d deform bones have no vertex group" % (ob.name, len(missing)))
    return problems


def read_weights(meshes, bones):
    index = {b["name"]: i for i, b in enumerate(bones)}
    vi, bi, w, base = [], [], [], 0
    for ob in meshes:
        gmap = [index.get(g.name, -1) for g in ob.vertex_groups]
        for v in ob.data.vertices:
            for g in v.groups:
                b = gmap[g.group]
                if b >= 0 and g.weight != 0.0:
                    vi.append(base + v.index)
                    bi.append(b)
                    w.append(g.weight)
        base += len(ob.data.vertices)
    return np.array(vi, np.int64), np.array(bi, np.int64), np.array(w, np.float64)


def joined(case):
    pieces = case["pieces"]
    co = np.vstack([p.co for p in pieces])
    faces, base = [], 0
    for p in pieces:
        faces += [[i + base for i in f] for f in p.faces]
        base += len(p.co)
    home = np.concatenate([p.home for p in pieces])
    allowed = np.vstack([p.allowed for p in pieces])
    return co, faces, home, allowed


def modifier_check(arm, meshes, case, weights, ops, frame=None):
    """Proof that the numpy posing equals Blender's Armature modifier: largest gap, % of height."""
    mats = PS.transforms(case["bones"], ops, case["extra"].get("scale", 1.0), frame)
    co = joined(case)[0]
    mine = PS.skin(co, weights, mats)
    from mathutils import Matrix
    to_world = arm.matrix_world.copy()
    for b in case["bones"]:          # parents first
        pb = arm.pose.bones[b["name"]]
        m = Matrix(mats[[x["name"] for x in case["bones"]].index(b["name"])].tolist())
        pb.matrix = to_world.inverted() @ m @ to_world @ pb.bone.matrix_local
        bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    theirs = []
    for ob in meshes:
        ev = ob.evaluated_get(dg)
        me = ev.to_mesh()
        v = np.empty(len(me.vertices) * 3, np.float32)
        me.vertices.foreach_get("co", v)
        mw = np.array(ob.matrix_world)
        theirs.append(v.reshape(-1, 3).astype(np.float64) @ mw[:3, :3].T + mw[:3, 3])
        ev.to_mesh_clear()
    for pb in arm.pose.bones:
        pb.matrix_basis.identity()
    return 100.0 * float(np.linalg.norm(mine - np.vstack(theirs), axis=1).max()) / case["height"]


def pictures(folder, case_name, method_name, case, weights, w, share, poses, frame=None):
    co, faces, _, _ = joined(case)
    kind, bones = case["kind"], case["bones"]
    wn, weighted = M.normalised(w)
    axes = SH.view_axes(kind, bones)
    names = [b["name"] for b in bones]
    bone = next(n for n in SHOW[kind] if n in names)
    chosen = [p for p in PICTURE_POSES[kind] if p in poses]
    if len(co) > 60000:
        chosen = ["rest", "stress_crouch"]
    scale = case["extra"].get("scale", 1.0)
    posed = [PS.skin(co, weights, PS.transforms(bones, poses[p], scale, frame)) for p in chosen]
    grey = np.where(weighted[:, None], np.array(SH.GREY), np.array(SH.UNWEIGHTED))
    unit = 1.0 / case["height"]          # draw every size at one size
    middle = co.mean(0)                  # a far character is drawn where the camera is
    posed = [c - middle for c in posed]
    for tag, colours, what in (("grey", grey, "posed (magenta = no weight)"),
                               ("bone", SH.heat(wn[:, names.index(bone)], weighted), "weight of " + bone),
                               ("wrong", SH.wrong_colours(share, weighted), "weight from an unrelated part (red)")):
        path = os.path.join(folder, "%s__%s.png" % (case_name, tag))
        if os.path.exists(path):
            os.remove(path)
        tiles = [(p, c * unit, colours) for p, c in zip(chosen, posed)]
        if not weighted.all():
            # A point without weight may be out of sight: show the other side too.
            for p, c in zip(chosen[:1] + chosen[-1:], posed[:1] + posed[-1:]):
                turned = (c @ axes.T) * np.array((-1, -1, 1)) @ axes
                tiles.append((p + " (other side)", turned * unit, colours))
        SH.render(path, tiles, faces, axes,
                  "%s  -  %s  -  %s" % (case_name, method_name, what))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--method", required=True)
    ap.add_argument("--case", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--options", default="")
    ap.add_argument("--no-pictures", action="store_true")
    a = ap.parse_args(sys.argv[sys.argv.index("--") + 1:])
    method_name = os.path.splitext(os.path.basename(a.method))[0]
    rdir = os.path.join(a.out, method_name)
    pdir = os.path.join(a.out, "sheets", method_name)
    gdir = os.path.join(a.out, "geo")
    for d in (rdir, pdir, gdir):
        os.makedirs(d, exist_ok=True)
    result = {"case": a.case, "method": method_name, "how_made": C.CASES[a.case][2], "status": "case build failed"}
    out_path = os.path.join(rdir, a.case + ".json")

    def save():
        with open(out_path, "w") as f:
            json.dump(result, f, indent=1)

    try:
        case = C.load(a.case)
        arm, meshes = build_scene(case)
        co, faces, home, allowed = joined(case)
        frame = case["extra"].get("frame")
        result.update(points=len(co), faces=len(faces), pieces=len(meshes), bones=len(case["bones"]),
                      height=case["height"], subject=case["subject"], kind=case["kind"], extra=case["extra"])
        compute = load_method(a.method)
        before = state(arm, meshes)
        options = json.loads(a.options) if a.options else None
        result["status"] = "method crashed"
        save()                         # stays behind if the process dies inside the method
        print("BENCH method begins", flush=True)
        ws0, peak0 = memory()
        result["mem_window_start"] = time.time()
        t0 = time.perf_counter()
        try:
            reply = compute(meshes[0] if len(meshes) == 1 else list(meshes), arm, options)
        except Exception as e:
            reply = {"ok": False, "message": "exception: %s" % e, "trace": traceback.format_exc()}
            result["method_exception"] = traceback.format_exc()
        result["seconds"] = time.perf_counter() - t0
        result["mem_window_end"] = time.time()
        ws1, peak1 = memory()
        print("BENCH method ends", flush=True)
        result.update(mem_before_mb=ws0 / 2**20, mem_peak_raised_mb=(peak1 - ws0) / 2**20 if peak1 > peak0 else None)
        result["method_reply"] = json.loads(json.dumps(reply, default=str))
        result["contract_problems"] = contract_check(arm, meshes, before, case["bones"])

        result["status"] = "measuring failed"
        save()
        weights = read_weights(meshes, case["bones"])
        nb = len(case["bones"])
        w = M.dense(weights, len(co), nb)
        edges = C.edges_of(faces)
        tris = np.array([(f[0], f[i], f[i + 1]) for f in faces for i in range(1, len(f) - 1)], np.int64)
        kind, height, names = case["kind"], case["height"], case["part_names"]
        scale = case["extra"].get("scale", 1.0)
        poses = PS.usable(PS.poses_for(kind), case["bones"])
        result["static"] = M.static_metrics(weights[2], w)
        # NaN or infinite weights slip through every average (and compare as "not wrong"): count them by themselves.
        result["static"]["non_finite_weights"] = int((~np.isfinite(weights[2])).sum())
        result["wrong_part"], share = M.wrong_part(w, case["bones"], names, home, allowed, kind)
        result["smoothness"] = M.smoothness(w, co, edges, height)
        result["limbs"] = M.limb_follow(co, weights, edges, case["bones"], names, home, kind, height, case["radius"])
        result["review"] = X.everything(co, weights, w, edges, case["bones"], names, home, allowed, kind, height, case["radius"], frame)
        result["pose_summary"], result["poses"] = M.pose_metrics(
            co, weights, edges, tris, faces, case["bones"], names, home, kind, height, scale, poses, frame)
        if len(co) <= 60000 and len(meshes) >= 1:
            result["modifier_check_gap_pct_height"] = modifier_check(
                arm, meshes, case, weights, list(poses.values())[-1], frame)
        np.savez_compressed(os.path.join(rdir, a.case + ".npz"), vi=weights[0].astype(np.int32),
                            bi=weights[1].astype(np.int16), w=weights[2].astype(np.float32))
        mats = np.array([PS.transforms(case["bones"], ops, scale, frame) for ops in poses.values()], np.float32)
        np.savez_compressed(os.path.join(gdir, a.case + ".npz"), co=co, mats=mats,
                            poses=np.array(list(poses)), bones=np.array([b["name"] for b in case["bones"]]))
        result["status"] = "measured"
        save()
        if not a.no_pictures:
            try:
                unrelated = X.split_wrong(w, case["bones"], names, home, allowed, kind)[1]
                pictures(pdir, a.case, method_name, case, weights, w, unrelated, poses, frame)
            except Exception:
                result["picture_error"] = traceback.format_exc()
    except Exception:
        result["error"] = traceback.format_exc()
        print(result["error"])
    save()
    print("BENCH done", a.case, result["status"], flush=True)


main()
