"""Reviewer helpers (Rigify engine review). Own code: depth (hops, parents free), counts, keying, comparisons.
Only depsgraph_serial_ops (Blender's own operation graph, D1) is borrowed from the frozen harness_v2 as a cross-check."""
import bpy, re, os, sys, json, math, statistics, importlib.util
from collections import defaultdict, Counter
from mathutils import Matrix, Quaternion, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
REVIEW = os.path.dirname(HERE)
HARNESS = r"<work>/method/harness_v2.py"
SPLIT = r"<rigs>/"

_H = None


def harness():
    global _H
    if _H is None:
        spec = importlib.util.spec_from_file_location("hv2", HARNESS)
        _H = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(_H)
    return _H


def enable_rigify():
    import addon_utils
    addon_utils.enable("rigify", default_set=True, persistent=False)


def update():
    bpy.context.view_layer.update()


# ------------------------------------------------------------------ depth (definition B, own implementation)
RE_PB = re.compile(r'^pose\.bones\["((?:[^"\\]|\\.)*)"\](.*)$')
RE_DB = re.compile(r'^bones\["((?:[^"\\]|\\.)*)"\](.*)$')


def dep_graph(rig):
    """x -> {y: (weight, kind)}. parent 0; constraint target / IK chain / driver input 1.
    A driver input that is a custom property of bone Y ends at the leaf 'Y@prop'."""
    E = defaultdict(dict)

    def add(x, y, w, kind):
        old = E[x].get(y)
        if old is None or w > old[0]:
            E[x][y] = (w, kind)

    bones = rig.data.bones
    for b in bones:
        if b.parent:
            add(b.name, b.parent.name, 0, "parent")
    for pb in rig.pose.bones:
        for c in pb.constraints:
            tg = []
            if c.type == 'ARMATURE':
                tg += [t.subtarget for t in c.targets if t.target is rig and t.subtarget]
            else:
                if getattr(c, "target", None) is rig and getattr(c, "subtarget", ""):
                    tg.append(c.subtarget)
                if getattr(c, "pole_target", None) is rig and getattr(c, "pole_subtarget", ""):
                    tg.append(c.pole_subtarget)
            if getattr(c, "space_object", None) is rig and getattr(c, "space_subtarget", ""):
                tg.append(c.space_subtarget)
            tg = [t for t in tg if t in bones]
            if c.type in ('IK', 'SPLINE_IK'):
                chain = [pb.name]
                p = pb.parent
                n = c.chain_count if c.type == 'IK' else c.chain_count
                while p is not None and (n == 0 or len(chain) < n):
                    chain.append(p.name)
                    p = p.parent
                for cb in chain:
                    for t in tg:
                        add(cb, t, 1, "ik:" + c.name + ("" if cb == pb.name else "(chain)"))
            else:
                for t in tg:
                    add(pb.name, t, 1, c.type)
    for owner, rx in ((rig, RE_PB), (rig.data, RE_DB)):
        ad = owner.animation_data
        if not ad:
            continue
        for fc in ad.drivers:
            m = rx.match(fc.data_path)
            if not m:
                continue
            x = m.group(1)
            if x not in bones:
                continue
            for v in fc.driver.variables:
                n = 1 if v.type == 'SINGLE_PROP' else (2 if v.type in ('ROTATION_DIFF', 'LOC_DIFF') else 1)
                for t in list(v.targets)[:n]:
                    if v.type == 'SINGLE_PROP':
                        if t.id not in (rig, rig.data):
                            continue
                        mm = RE_PB.match(t.data_path) or RE_DB.match(t.data_path)
                        if not mm or mm.group(1) not in bones:
                            continue
                        y, rest = mm.group(1), mm.group(2)
                        if rest.startswith('["'):
                            add(x, y + "@prop", 1, "driver_prop")
                        else:
                            add(x, y, 1, "driver_channel")
                    else:
                        if t.id is rig and t.bone_target in bones:
                            add(x, t.bone_target, 1, "driver_transform")
    return E


def hops(rig):
    E = dep_graph(rig)
    memo, onpath, cyc = {}, set(), [0]
    sys.setrecursionlimit(100000)

    def f(n):
        if n in memo:
            return memo[n]
        if n in onpath:
            cyc[0] += 1
            return (0, [])
        onpath.add(n)
        best = (0, [])
        for y, (w, k) in E.get(n, {}).items():
            r = f(y)
            if r[0] + w > best[0] or (r[0] + w == best[0] and not best[1]):
                best = (r[0] + w, [(n, k, w, y)] + r[1])
        onpath.discard(n)
        memo[n] = best
        return best

    deform = [b.name for b in rig.data.bones if b.use_deform]
    per = {d: f(d) for d in deform}
    vals = [v[0] for v in per.values()] or [0]
    top = max(per, key=lambda d: per[d][0]) if per else None
    path = []
    if top:
        for (x, k, w, y) in per[top][1]:
            if w:
                path.append("%s -[%s]-> %s" % (x, k, y))
    return {"max": max(vals), "median": statistics.median(vals), "over_4": sum(1 for v in vals if v > 4),
            "deform": len(vals), "histogram": dict(sorted(Counter(vals).items())),
            "deepest_bone": top, "deepest_path_counted_hops": path, "cycle_hits": cyc[0],
            "per_bone": {d: per[d][0] for d in deform}}


def d1_ops(rig, work):
    try:
        r = harness().depsgraph_serial_ops(rig, work)
        return {"max": r["constraint_ik_driver_ops"].get("max_ops"), "median": r["constraint_ik_driver_ops"].get("median_ops"),
                "ops_in_rig": r.get("ops_in_rig")}
    except Exception as e:
        return {"error": repr(e)[:200]}


# ------------------------------------------------------------------ size
def prefix(n):
    for p in ("DEF-", "MCH-", "ORG-", "VIS_"):
        if n.startswith(p):
            return p.rstrip("-_")
    return "control"


def size(rig):
    bones = rig.data.bones
    by = Counter(prefix(b.name) for b in bones)
    cons = Counter()
    for pb in rig.pose.bones:
        for c in pb.constraints:
            cons[c.type] += 1
    ndrv = sum(len(o.animation_data.drivers) for o in (rig, rig.data) if o.animation_data)
    props = sum(1 for pb in rig.pose.bones for k in pb.keys() if not k.startswith("_") and k != "rigify_parameters"
                and k != "rigify_type")
    deform = [b for b in bones if b.use_deform]
    return {"bones": len(bones), "deform": len(deform), "bendy_deform": sum(1 for b in deform if b.bbone_segments > 1),
            "by_purpose": dict(by), "constraints": sum(cons.values()), "constraints_by_type": dict(cons.most_common()),
            "drivers": ndrv, "custom_props": props,
            "controls": sorted(b.name for b in bones if prefix(b.name) == "control")}


# ------------------------------------------------------------------ pose helpers
def deform_world(rig, names=None, rename=None):
    dg = bpy.context.evaluated_depsgraph_get()
    ev = rig.evaluated_get(dg)
    out = {}
    for b in rig.data.bones:
        if not b.use_deform:
            continue
        m = ev.matrix_world @ ev.pose.bones[b.name].matrix
        out[b.name] = m.copy()
    return out


def cmp_deform(a, b, name_map=None):
    """a, b: {name: Matrix}. name_map maps names in a to names in b. returns mm, deg, unmatched"""
    mt = mr = 0.0
    miss = []
    for n, ma in a.items():
        nb = (name_map or {}).get(n, n)
        mb = b.get(nb)
        if mb is None:
            miss.append(n)
            continue
        mt = max(mt, (ma.translation - mb.translation).length * 1000.0)
        qa, qb = ma.to_quaternion(), mb.to_quaternion()
        ang = qa.rotation_difference(qb).angle
        mr = max(mr, math.degrees(min(ang, 2 * math.pi - ang)))
    return {"mm": round(mt, 3), "deg": round(mr, 3), "unmatched": miss}


def bound_meshes(rig):
    return [o for o in bpy.data.objects if o.type == 'MESH' and
            any(m.type == 'ARMATURE' and m.object is rig for m in o.modifiers)]


def mesh_world(rig):
    dg = bpy.context.evaluated_depsgraph_get()
    out = {}
    for o in bound_meshes(rig):
        eo = o.evaluated_get(dg)
        me = eo.to_mesh()
        out[o.name] = [eo.matrix_world @ v.co for v in me.vertices]
        eo.to_mesh_clear()
    return out


def cmp_mesh(a, b):
    w = 0.0
    for k, va in a.items():
        vb = b.get(k)
        if vb is None or len(vb) != len(va):
            return 9e9
        for p, q in zip(va, vb):
            w = max(w, (p - q).length * 1000.0)
    return round(w, 3)


def snapshot(rig, frames=(1, 11, 21)):
    s = {}
    for f in frames:
        bpy.context.scene.frame_set(f)
        s[f] = (deform_world(rig), mesh_world(rig))
    return s


def cmp_snap(a, b, name_map=None):
    mm = deg = mesh = 0.0
    miss = set()
    for f in a:
        c = cmp_deform(a[f][0], b[f][0], name_map)
        mm, deg = max(mm, c["mm"]), max(deg, c["deg"])
        miss |= set(c["unmatched"])
        mesh = max(mesh, cmp_mesh(a[f][1], b[f][1]))
    return {"deform_mm": round(mm, 3), "deform_deg": round(deg, 3), "mesh_mm": round(mesh, 3),
            "deform_bones_unmatched": sorted(miss)}


def rot_prop(pb):
    return {"QUATERNION": "rotation_quaternion", "AXIS_ANGLE": "rotation_axis_angle"}.get(pb.rotation_mode, "rotation_euler")


def apply_spec(rig, spec, fac):
    pb = rig.pose.bones[spec["bone"]]
    ch = spec.get("channel", "rotation")
    ax = "XYZ".index(spec.get("axis", "X")) if isinstance(spec.get("axis", "X"), str) else spec["axis"]
    if ch == "rotation":
        ang = math.radians(spec.get("amount", 25.0)) * fac
        if pb.rotation_mode == 'QUATERNION':
            v = [0, 0, 0]; v[ax] = 1
            pb.rotation_quaternion = Quaternion(v, ang)
        elif pb.rotation_mode == 'AXIS_ANGLE':
            v = [0, 0, 0]; v[ax] = 1
            a, axis = Quaternion(v, ang).to_axis_angle()[1], Quaternion(v, ang).to_axis_angle()[0]
            pb.rotation_axis_angle = (a, axis[0], axis[1], axis[2])
        else:
            e = [0, 0, 0]; e[ax] = ang
            pb.rotation_euler = e
        return rot_prop(pb)
    if ch == "location":
        l = [0, 0, 0]; l[ax] = spec.get("amount", 0.05) * fac
        pb.location = l
        return "location"
    raise RuntimeError(ch)


def set_path(rig, path, value):
    i = path.rfind("[")
    if path.endswith('"]'):
        holder = rig.path_resolve(path[:i])
        holder[path[i + 2:-2]] = value
    else:
        p, _, a = path.rpartition(".")
        setattr(rig.path_resolve(p), a, value)
    rig.update_tag()


def key_motion(rig, var, key_switches=True):
    """controls at frames 1 (rest) and 21 (full amount); switch properties set, keyed or not"""
    for pb in rig.pose.bones:
        pb.location = (0, 0, 0); pb.rotation_quaternion = (1, 0, 0, 0); pb.rotation_euler = (0, 0, 0)
        pb.scale = (1, 1, 1)
    for s in var.get("set", []):
        set_path(rig, s["path"], s["value"])
    for fr, fac in ((1, 0.0), (21, 1.0)):
        for sp in var["controls"]:
            prop = apply_spec(rig, sp, fac)
            rig.pose.bones[sp["bone"]].keyframe_insert(data_path=prop, frame=fr, group=sp["bone"])
        if key_switches:
            for s in var.get("set", []):
                rig.keyframe_insert(data_path=s["path"], frame=fr)
    return rig.animation_data.action


def fcurves_of(act):
    out = []
    for l in act.layers:
        for s in l.strips:
            for cb in s.channelbags:
                out.extend(cb.fcurves)
    return out


def resolve_stats(rig, act):
    n = ok = 0
    bad = []
    for fc in fcurves_of(act):
        n += 1
        try:
            rig.path_resolve(fc.data_path)
            ok += 1
        except Exception:
            bad.append(fc.data_path)
    return {"fcurves": n, "resolve": ok, "unresolved": bad[:8]}


def press(meta):
    import time
    vl = bpy.context.view_layer
    if bpy.context.object and bpy.context.object.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    for o in vl.objects:
        o.select_set(False)
    meta.hide_viewport = False
    meta.hide_set(False)
    vl.objects.active = meta
    meta.select_set(True)
    t = time.perf_counter()
    r = bpy.ops.pose.rigify_generate()
    return str(r), round((time.perf_counter() - t) * 1000.0, 1)


def weights(rig):
    out = {}
    for o in bound_meshes(rig):
        nm = {g.index: g.name for g in o.vertex_groups}
        out[o.name] = {(v.index, nm[g.group]): round(g.weight, 6) for v in o.data.vertices for g in v.groups}
    return out


def dump(obj, path):
    with open(path, "w") as f:
        json.dump(obj, f, indent=1, default=str)
