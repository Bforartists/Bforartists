"""Reviewer's shared helpers (own code). Imported by the probe scripts with importlib from this folder."""
import bpy, sys, os, json, math, time, statistics, re
from collections import defaultdict
from mathutils import Vector, Matrix, Quaternion, Euler

REVIEW = "<work>/engines/arp/review"


def argv():
    return sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []


def log(*a):
    print("RV", *a, flush=True)


def dump(obj, path):
    with open(path, "w") as f:
        json.dump(obj, f, indent=1, default=str)


# ---------------------------------------------------------------- add-on and operator context
def enable_arp():
    import addon_utils
    t = time.perf_counter()
    addon_utils.enable("auto_rig_pro", default_set=True, persistent=False)
    ok = hasattr(bpy.ops, "arp") and hasattr(bpy.ops.arp, "match_to_rig")
    return ok, round((time.perf_counter() - t) * 1000, 1)


def init_stand_in(module_name, class_name):
    """Session-only: the 2024 add-on defines Operator.__init__(self) without arguments; Blender 5.x passes arguments,
    so the operator cannot even be created (TypeError). Wrap the class's __init__; the add-on files are not touched."""
    mod = sys.modules[module_name]
    cls = getattr(mod, class_name)
    orig = cls.__init__
    if getattr(orig, "_rv_wrapped", False):
        return True

    def init(self, *a, **k):
        # the original only resets the dialog fields to defaults; with load_settings_when_exec the fields are then
        # loaded from the reference bone, as the dialog's invoke does. Base init only.
        bpy.types.Operator.__init__(self, *a, **k)
    init._rv_wrapped = True
    cls.__init__ = init
    return True


def v3d():
    for w in bpy.context.window_manager.windows:
        for a in w.screen.areas:
            if a.type == 'VIEW_3D':
                return dict(window=w, area=a, region=next(r for r in a.regions if r.type == 'WINDOW'),
                            space_data=a.spaces.active)
    raise RuntimeError("no 3D viewport in the loaded screen")


class BoneSelectStandIn:
    """Bone.select was removed from Blender 5.x; the 2024 add-on still reads it. Forward to the pose bone."""
    def __enter__(self):
        self.had = hasattr(bpy.types.Bone, "select")
        if not self.had:
            def owner(b):
                return next((o for o in bpy.data.objects if o.data is b.id_data), None)

            def get(b):
                o = owner(b)
                return bool(o and o.pose and b.name in o.pose.bones and o.pose.bones[b.name].select)

            def put(b, v):
                o = owner(b)
                if o and o.pose and b.name in o.pose.bones:
                    o.pose.bones[b.name].select = bool(v)
            bpy.types.Bone.select = property(get, put)
        return self

    def __exit__(self, *a):
        if not self.had and hasattr(bpy.types.Bone, "select"):
            del bpy.types.Bone.select
        bpy.context.preferences.edit.use_global_undo = True


def op(fn, *args, **kw):
    with BoneSelectStandIn(), bpy.context.temp_override(**v3d()):
        return fn(*args, **kw)


def mode(m):
    if bpy.context.mode.split("_")[0] != m.split("_")[0] or (m == 'OBJECT' and bpy.context.mode != 'OBJECT'):
        op(bpy.ops.object.mode_set, mode=m)


def select_only(rig):
    if bpy.context.mode != 'OBJECT':
        op(bpy.ops.object.mode_set, mode='OBJECT')
    vl = bpy.context.view_layer
    for o in vl.objects:
        o.select_set(False)
    rig.hide_viewport = False
    rig.hide_set(False)
    rig.select_set(True)
    vl.objects.active = rig


def press_match(rig, invoke=True):
    """Press Match to Rig the way the button does (INVOKE_DEFAULT runs the operator's invoke)."""
    select_only(rig)
    t = time.perf_counter()
    err = None
    r = None
    try:
        if invoke:
            r = op(bpy.ops.arp.match_to_rig, 'INVOKE_DEFAULT')
        else:
            r = op(bpy.ops.arp.match_to_rig)
    except Exception as e:
        err = repr(e)[:400]
    ms = (time.perf_counter() - t) * 1000.0
    if bpy.context.mode != 'OBJECT':
        op(bpy.ops.object.mode_set, mode='OBJECT')
    bpy.context.view_layer.update()
    return {"result": str(r), "error": err, "ms": round(ms, 1)}


# ---------------------------------------------------------------- posing and keying (own implementation)
AX = {"X": 0, "Y": 1, "Z": 2}


def reset_pose(rig):
    for pb in rig.pose.bones:
        pb.location = (0, 0, 0)
        pb.rotation_quaternion = (1, 0, 0, 0)
        pb.rotation_euler = (0, 0, 0)
        pb.rotation_axis_angle = (0, 0, 1, 0)
        pb.scale = (1, 1, 1)


def set_control(rig, spec, fac):
    """location: local axis offset (m); rotation: degrees about the bone's local axis, any rotation mode."""
    pb = rig.pose.bones[spec["bone"]]
    a = AX[spec["axis"]]
    amt = spec["amount"] * fac
    if spec["channel"] == "location":
        v = Vector((0, 0, 0)); v[a] = amt
        pb.location = v
        return "location"
    ang = math.radians(amt)
    if pb.rotation_mode == 'QUATERNION':
        axis = Vector((0, 0, 0)); axis[a] = 1.0
        pb.rotation_quaternion = Quaternion(axis, ang)
        return "rotation_quaternion"
    if pb.rotation_mode == 'AXIS_ANGLE':
        axis = [0, 0, 0]; axis[a] = 1.0
        pb.rotation_axis_angle = (ang, *axis)
        return "rotation_axis_angle"
    e = Euler((0, 0, 0), pb.rotation_mode); e[a] = ang
    pb.rotation_euler = e
    return "rotation_euler"


def key_variant(rig, var, keyed_switch=True, frames=(1, 21)):
    """frame 1 = rest values, frame 21 = full amount. Switch properties set (and keyed if asked)."""
    reset_pose(rig)
    if rig.animation_data and rig.animation_data.action:
        rig.animation_data.action = None
    for s in var.get("set", []):
        rig.path_resolve(s["path"].rsplit("[", 1)[0])  # bone exists
        exec_set(rig, s["path"], s["value"])
    for fr, fac in ((frames[0], 0.0), (frames[1], 1.0)):
        for sp in var["controls"]:
            ch = set_control(rig, sp, fac)
            rig.pose.bones[sp["bone"]].keyframe_insert(ch, frame=fr)
        if keyed_switch:
            for s in var.get("set", []):
                rig.keyframe_insert(data_path=s["path"], frame=fr)
    return rig.animation_data.action


def exec_set(rig, path, value):
    m = re.match(r'pose\.bones\["(.+?)"\]\["(.+?)"\]$', path)
    if m:
        rig.pose.bones[m.group(1)][m.group(2)] = value
    else:
        obj, attr = path.rsplit(".", 1)
        setattr(rig.path_resolve(obj), attr, value)


def action_fcurves(act):
    if act is None:
        return []
    try:
        if act.layers:
            out = []
            for L in act.layers:
                for s in L.strips:
                    for cb in s.channelbags:
                        out.extend(cb.fcurves)
            return out
    except AttributeError:
        pass
    return list(getattr(act, "fcurves", []))


def fcurves_resolving(rig, act):
    n = bad = 0
    badlist = []
    for fc in action_fcurves(act):
        n += 1
        try:
            rig.path_resolve(fc.data_path)
        except Exception:
            bad += 1
            badlist.append(fc.data_path)
    return n, bad, badlist[:10]


def deform_names(rig):
    return sorted(b.name for b in rig.data.bones if b.use_deform)


def deform_world(rig, names=None):
    names = names or deform_names(rig)
    mw = rig.matrix_world
    return {n: mw @ rig.pose.bones[n].matrix for n in names if n in rig.pose.bones}


def snapshot(rig, frames=(1, 11, 21), names=None):
    out = {}
    for f in frames:
        bpy.context.scene.frame_set(f)
        out[f] = {k: v.copy() for k, v in deform_world(rig, names).items()}
    return out


def mat_diff(a, b):
    dt = (a.translation - b.translation).length * 1000.0
    qa = a.to_3x3().normalized().to_quaternion(); qb = b.to_3x3().normalized().to_quaternion()
    d = min(1.0, abs(qa.dot(qb)))
    dr = math.degrees(2 * math.acos(d))
    return dt, dr


def snap_diff(A, B):
    w = [0.0, 0.0]; worst = {}
    missing = set()
    for f in A:
        if f not in B:
            continue
        missing |= set(A[f]) ^ set(B[f])
        for k in set(A[f]) & set(B[f]):
            dt, dr = mat_diff(A[f][k], B[f][k])
            w[0] = max(w[0], dt); w[1] = max(w[1], dr)
            o = worst.get(k, (0, 0)); worst[k] = (max(o[0], dt), max(o[1], dr))
    top = sorted(worst.items(), key=lambda kv: -(kv[1][0] + kv[1][1]))[:5]
    return {"max_mm": round(w[0], 4), "max_deg": round(w[1], 4), "names_missing_or_new": sorted(missing)[:20],
            "n_missing_or_new": len(missing), "worst": [(k, round(v[0], 3), round(v[1], 3)) for k, v in top]}


def bound_meshes(rig):
    return [o for o in bpy.data.objects if o.type == 'MESH' and
            any(m.type == 'ARMATURE' and m.object is rig for m in o.modifiers)]


def mesh_eval(rig):
    dg = bpy.context.evaluated_depsgraph_get()
    out = {}
    for m in bound_meshes(rig):
        e = m.evaluated_get(dg); me = e.to_mesh()
        out[m.name] = [m.matrix_world @ v.co for v in me.vertices]
        e.to_mesh_clear()
    return out


def mesh_diff(a, b):
    w = 0.0
    for k in a:
        if k in b and len(a[k]) == len(b[k]):
            for p, q in zip(a[k], b[k]):
                w = max(w, (p - q).length)
    return round(w * 1000, 3)


def weights(rig):
    out = {}
    for m in bound_meshes(rig):
        names = {g.index: g.name for g in m.vertex_groups}
        d = {}
        for v in m.data.vertices:
            for g in v.groups:
                if g.weight > 0:
                    d[(v.index, names[g.group])] = g.weight
        out[m.name] = d
    return out


def weights_diff(a, b):
    r = {}
    for m in a:
        A, B = a[m], b.get(m, {})
        keys = set(A) | set(B)
        changed = sum(1 for k in keys if abs(A.get(k, 0) - B.get(k, 0)) > 1e-4)
        r[m] = {"entries_before": len(A), "entries_after": len(B), "changed": changed,
                "groups_before": len({k[1] for k in A}), "groups_after": len({k[1] for k in B}),
                "groups_gone": sorted({k[1] for k in A} - {k[1] for k in B})[:20],
                "groups_new": sorted({k[1] for k in B} - {k[1] for k in A})[:20]}
    return r


def rig_counts(rig):
    ad = rig.animation_data
    return {"bones": len(rig.data.bones), "deform": sum(b.use_deform for b in rig.data.bones),
            "ref": sum(1 for b in rig.data.bones if "_ref" in b.name),
            "constraints": sum(len(p.constraints) for p in rig.pose.bones),
            "ik": sum(1 for p in rig.pose.bones for c in p.constraints if c.type == 'IK'),
            "drivers": len(ad.drivers) if ad else 0,
            "bbone_bones": sum(1 for b in rig.data.bones if b.bbone_segments > 1)}


def saved_copy_actions(path):
    bpy.ops.wm.save_as_mainfile(filepath=path, copy=True, compress=False)
    with bpy.data.libraries.load(path) as (src, dst):
        names = list(src.actions)
    try:
        os.remove(path)
    except Exception:
        pass
    return names


# ---------------------------------------------------------------- dependency depth (own implementation)
BONE_RE = re.compile(r'pose\.bones\["((?:[^"\\]|\\.)*)"\]')


def dep_edges(rig, with_space=True):
    """x depends on y. kinds: parent, cns, ik_chain, space, drv_bone, drv_prop"""
    names = {b.name for b in rig.data.bones}
    E = []
    for b in rig.data.bones:
        if b.parent:
            E.append((b.name, b.parent.name, "parent", ""))
    for pb in rig.pose.bones:
        for c in pb.constraints:
            tgts = []
            if c.type == 'ARMATURE':
                tgts += [(t.target, t.subtarget) for t in c.targets]
            if hasattr(c, "target") and hasattr(c, "subtarget"):
                tgts.append((c.target, c.subtarget))
            if hasattr(c, "pole_target"):
                tgts.append((c.pole_target, c.pole_subtarget))
            for o, s in tgts:
                if o is rig and s in names and s != pb.name:
                    E.append((pb.name, s, "cns", c.type + ":" + c.name))
                    if c.type == 'IK':
                        cur, k = pb.parent, 1
                        while cur is not None and (c.chain_count == 0 or k < c.chain_count):
                            E.append((cur.name, s, "ik_chain", c.name))
                            cur, k = cur.parent, k + 1
            if with_space:
                for attr in ("owner_space", "target_space"):
                    if getattr(c, attr, None) == 'CUSTOM' and c.space_object is rig and c.space_subtarget in names:
                        E.append((pb.name, c.space_subtarget, "space", c.type + ":" + c.name))
    for idb in (rig, rig.data):
        ad = idb.animation_data
        if not ad:
            continue
        for fc in ad.drivers:
            m = BONE_RE.search(fc.data_path)
            if not m or m.group(1) not in names:
                continue
            owner = m.group(1)
            for v in fc.driver.variables:
                for t in v.targets:
                    if v.type == 'SINGLE_PROP':
                        if t.id is rig or t.id is rig.data:
                            mm = BONE_RE.search(t.data_path or "")
                            if mm and mm.group(1) in names:
                                tail = t.data_path[mm.end():]
                                # Blender's depsgraph: a pose-bone channel or custom property read links to
                                # BONE_LOCAL (the keyed value, no constraints); matrix/head/tail/length to BONE_DONE.
                                if tail.startswith((".matrix", ".head", ".tail", ".length")):
                                    E.append((owner, mm.group(1), "drv_bone", fc.data_path))
                                else:
                                    E.append((owner, mm.group(1) + "@prop", "drv_prop", fc.data_path))
                    else:
                        if t.id is rig and t.bone_target in names:
                            E.append((owner, t.bone_target, "drv_bone", fc.data_path))
    return E


def hops(rig, with_space=True, ik_chain=True):
    E = dep_edges(rig, with_space)
    adj = defaultdict(list)
    for x, y, k, why in E:
        if k == "ik_chain" and not ik_chain:
            continue
        adj[x].append((y, 0 if k == "parent" else 1, k, why))
    memo, nxt, onstack = {}, {}, set()
    cyc = []

    def f(n):
        if n in memo:
            return memo[n]
        if n in onstack:
            cyc.append(n); return 0
        onstack.add(n)
        best, bn = 0, None
        for y, w, k, why in adj.get(n, ()):
            v = w + f(y)
            if v > best or (bn is None and v == best and w == 0 and adj.get(y)):
                best, bn = v, (y, k, why)
        onstack.discard(n)
        memo[n] = best; nxt[n] = bn
        return best
    sys.setrecursionlimit(20000)
    dn = deform_names(rig)
    per = {n: f(n) for n in dn}
    cyc_detail = []
    for c in cyc[:5]:
        cyc_detail.append((c, [(y, k, why) for y, w, k, why in adj.get(c, ())][:6]))

    def path(n):
        out = [n]; seen = set()
        while nxt.get(n) and n not in seen:
            seen.add(n)
            y, k, why = nxt[n]
            out.append("-%s(%s)-> %s" % (k, why.split(":")[0] if k in ("cns", "ik_chain", "space") else "", y))
            n = y
        return out
    vals = list(per.values())
    worst = max(per, key=per.get) if per else None
    hist = defaultdict(int)
    for v in vals:
        hist[v] += 1
    return {"max": max(vals) if vals else 0, "median": statistics.median(vals) if vals else 0,
            "over4": sum(1 for v in vals if v > 4), "n_deform": len(vals), "hist": dict(sorted(hist.items())),
            "worst_bone": worst, "worst_path": path(worst) if worst else [], "cycles": len(cyc), "cycle_detail": cyc_detail,
            "per_bone": per, "n_edges": dict((k, sum(1 for e in E if e[2] == k)) for k in
                                              ("parent", "cns", "ik_chain", "space", "drv_bone", "drv_prop"))}
