"""Rig measuring harness (generic, no engine names, no bone-name rules).

Run inside Blender / Bforartists, background mode, scripts NOT auto-executed:

  <blender> -b --factory-startup <rig.blend> --python-exit-code 1 --python harness.py -- \
      <config.json> <out.json> [--work <dir>] [--plain-blender <exe>] [--keep-files]
      [--only A,B,C,D,E,F]

Dump mode (used internally for the plain Blender check):

  <blender> -b --factory-startup <saved.blend> --python harness.py -- --dump <armature> <frames,csv> <out.json>

Everything that depends on the rig (which armature, which controls to move, which
properties switch a mode) comes from the JSON config. See HARNESS_REPORT.md.
"""
import bpy
import sys
import os
import re
import json
import math
import time
import ast
import gc
import hashlib
import statistics
import subprocess
import datetime
import platform
from collections import Counter, defaultdict
from mathutils import Quaternion, Matrix, Euler, Vector

HARNESS_VERSION = "2.0 (review fixes, see review_method/REVIEW.md)"
N_FRAME_STEPS = 200
N_DRAG_STEPS = 200
N_WARMUP = 30
REF_BONES = 20
# v2 block timing: one perf_counter around many steps, several blocks, first block dropped (cache building)
BLOCK_FRAME_STEPS = 1000
BLOCK_DRAG_STEPS = 500
N_BLOCKS = 5
REF_BIG = 200

# ---------------------------------------------------------------------------------------------
# small helpers
# ---------------------------------------------------------------------------------------------


def percentile(vals, p):
    s = sorted(vals)
    k = max(0, min(len(s) - 1, math.ceil(p * len(s)) - 1))
    return s[k]


def stats_ms(vals):
    return {
        "n": len(vals),
        "median_ms": round(statistics.median(vals), 4),
        "p90_ms": round(percentile(vals, 0.9), 4),
        "min_ms": round(min(vals), 4),
        "max_ms": round(max(vals), 4),
    }


BONE_PATH_RE = re.compile(r'(?:^|\.)(?:pose\.)?bones\["((?:[^"\\]|\\.)*)"\]')


def bone_from_path(path):
    m = BONE_PATH_RE.search(path or "")
    if not m:
        return None
    return m.group(1).replace('\\"', '"').replace("\\\\", "\\")


def get_rig(name):
    ob = bpy.data.objects.get(name)
    if ob is None or ob.type != 'ARMATURE':
        raise RuntimeError("armature object not found: %r" % name)
    return ob


def axis_index(a):
    if isinstance(a, int):
        return a
    return {"X": 0, "Y": 1, "Z": 2, "W": 3}[str(a).upper()]


# v2: the pose stored in the file is the base pose. Some rigs keep set-up values in pose channels (non-identity
# location/rotation/scale of helper bones); v1 zeroed every channel, which changes those rigs before measuring.
SAVED_POSE = {}


def save_file_pose(rig):
    for pb in rig.pose.bones:
        SAVED_POSE[(rig.name, pb.name)] = (tuple(pb.location), tuple(pb.rotation_quaternion), tuple(pb.rotation_euler),
                                           tuple(pb.rotation_axis_angle), tuple(pb.scale))


def _saved(rig, pb):
    return SAVED_POSE.get((rig.name, pb.name), ((0, 0, 0), (1, 0, 0, 0), (0, 0, 0), (0, 0, 1, 0), (1, 1, 1)))


def non_rest_saved_pose(rig):
    out = []
    for pb in rig.pose.bones:
        l, q, e, aa, s = _saved(rig, pb)
        if (Vector(l).length > 1e-6 or Quaternion(q).angle > 1e-6 or Euler(e).to_quaternion().angle > 1e-6
                or abs(aa[0]) > 1e-6 or (Vector(s) - Vector((1, 1, 1))).length > 1e-6):
            out.append(pb.name)
    return out


def reset_pose(rig):
    """back to the pose stored in the file (identity for rigs that store none)"""
    for pb in rig.pose.bones:
        l, q, e, aa, s = _saved(rig, pb)
        pb.location = l
        pb.rotation_quaternion = q
        pb.rotation_euler = e
        pb.rotation_axis_angle = aa
        pb.scale = s


def apply_control(rig, spec, factor):
    """Set one control channel to (value stored in the file) + factor * amount."""
    pb = rig.pose.bones[spec["bone"]]
    l0, q0, e0, aa0, s0 = _saved(rig, pb)
    ch = spec.get("channel", "rotation")
    ax = axis_index(spec.get("axis", 0))
    if ch == "rotation":
        ang = math.radians(spec.get("amount", 25.0)) * factor
        mode = pb.rotation_mode
        if mode == 'QUATERNION':
            v = [0, 0, 0]
            v[ax] = 1
            pb.rotation_quaternion = Quaternion(q0) @ Quaternion(v, ang)
        elif mode == 'AXIS_ANGLE':
            v = [0, 0, 0]
            v[ax] = 1
            q = Quaternion(aa0[1:], aa0[0]) @ Quaternion(v, ang)
            axis, a = q.to_axis_angle()
            pb.rotation_axis_angle = (a, axis[0], axis[1], axis[2])
        else:
            e = list(e0)
            e[ax] = e0[ax] + ang
            pb.rotation_euler = e
    elif ch == "location":
        loc = list(l0)
        loc[ax] = l0[ax] + spec.get("amount", 0.05) * factor
        pb.location = loc
    elif ch == "scale":
        sc = list(s0)
        sc[ax] = s0[ax] * (1.0 + spec.get("amount", 0.2) * factor)
        pb.scale = sc
    else:
        raise RuntimeError("unknown channel " + ch)


def channel_locked(rig, spec):
    """True when the animator cannot move this channel in the viewport (transform lock)."""
    pb = rig.pose.bones[spec["bone"]]
    ch = spec.get("channel", "rotation")
    ax = axis_index(spec.get("axis", 0))
    if ch == "rotation":
        return bool(pb.lock_rotation[ax]) if ax < 3 else bool(pb.lock_rotation_w)
    if ch == "location":
        return bool(pb.lock_location[ax])
    return bool(pb.lock_scale[ax])


def key_control(rig, spec, frame):
    pb = rig.pose.bones[spec["bone"]]
    ch = spec.get("channel", "rotation")
    if ch == "rotation":
        prop = {"QUATERNION": "rotation_quaternion", "AXIS_ANGLE": "rotation_axis_angle"}.get(
            pb.rotation_mode, "rotation_euler")
    else:
        prop = {"location": "location", "scale": "scale"}[ch]
    pb.keyframe_insert(data_path=prop, frame=frame, group=pb.name)


def set_by_path(rig, path, value):
    """Set a property given by an RNA path from the armature object, e.g.
    pose.bones["x"]["IK_FK"] (custom property) or pose.bones["x"].influence."""
    old = None
    if path.endswith('"]') or path.endswith("']"):
        i = path.rfind("[")
        parent = rig.path_resolve(path[:i])
        key = ast.literal_eval(path[i + 1:-1])
        old = parent[key]
        parent[key] = value
        rig.update_tag()  # custom properties do not tag the dependency graph by themselves
    else:
        p, _, attr = path.rpartition(".")
        parent = rig.path_resolve(p) if p else rig
        old = getattr(parent, attr)
        setattr(parent, attr, value)
    return old


def depsgraph():
    return bpy.context.evaluated_depsgraph_get()


def update():
    bpy.context.view_layer.update()


def deform_names(rig):
    return [b.name for b in rig.data.bones if b.use_deform]


def deform_matrices(rig, names):
    ev = rig.evaluated_get(depsgraph())
    mw = ev.matrix_world
    out = {}
    for n in names:
        m = mw @ ev.pose.bones[n].matrix
        out[n] = [m[r][c] for r in range(4) for c in range(4)]
    return out


def quat_angle_deg(qa, qb):
    a = qa.rotation_difference(qb).angle  # in [0, 2*pi): q and -q are the same rotation
    return math.degrees(min(a, 2.0 * math.pi - a))


def mat_from_list(l):
    return Matrix([l[0:4], l[4:8], l[8:12], l[12:16]])


def compare_matrices(a, b, unit_scale=1.0):
    """a, b: {bone: 16 floats}. returns max translation diff (mm), max rotation diff (deg),
    max scale diff (relative) over bones."""
    mt = mr = ms = 0.0
    worst = None
    for n, la in a.items():
        if n not in b:
            continue
        ma, mb = mat_from_list(la), mat_from_list(b[n])
        dt = (ma.translation - mb.translation).length * 1000.0 * unit_scale
        qa = ma.to_3x3().normalized().to_quaternion()
        qb = mb.to_3x3().normalized().to_quaternion()
        dr = quat_angle_deg(qa, qb)
        sa, sb = ma.to_scale(), mb.to_scale()
        ds = max(abs(sa[i] - sb[i]) / max(abs(sa[i]), 1e-9) for i in range(3))
        if dt > mt:
            mt = dt
            worst = n
        mr = max(mr, dr)
        ms = max(ms, ds)
    missing = [n for n in a if n not in b]
    return {"max_translation_mm": mt, "max_rotation_deg": mr, "max_scale_rel": ms,
            "worst_bone": worst, "bones_missing_after": missing}


# ---------------------------------------------------------------------------------------------
# A. size
# ---------------------------------------------------------------------------------------------

def all_driver_fcurves(rig):
    out = []
    for idb in (rig, rig.data):
        ad = idb.animation_data
        if ad:
            for fc in ad.drivers:
                out.append((idb, fc))
    return out


def measure_size(rig, cfg):
    arm = rig.data
    pbs = rig.pose.bones
    res = {}
    res["bones"] = len(arm.bones)
    res["deform_bones"] = sum(1 for b in arm.bones if b.use_deform)
    res["bendy_bones_segments_gt1"] = sum(1 for b in arm.bones if b.bbone_segments > 1)
    cons = Counter()
    bones_with_cons = 0
    for pb in pbs:
        if pb.constraints:
            bones_with_cons += 1
        for c in pb.constraints:
            cons[c.type] += 1
    res["constraints_total"] = sum(cons.values())
    res["constraints_by_type"] = dict(sorted(cons.items(), key=lambda kv: -kv[1]))
    res["bones_with_constraints"] = bones_with_cons

    drv = all_driver_fcurves(rig)
    update()
    d = {"total": len(drv), "on_object": 0, "on_armature_data": 0,
         "by_driver_type": Counter(), "simple_expression_or_builtin": 0,
         "python_expression_needs_script": 0, "invalid_with_scripts_disabled": 0,
         "with_fcurve_modifiers": 0, "variable_types": Counter(), "variables_total": 0}
    py_expr = []
    for idb, fc in drv:
        dr = fc.driver
        d["on_object" if idb is rig else "on_armature_data"] += 1
        d["by_driver_type"][dr.type] += 1
        if dr.type == 'SCRIPTED' and not dr.is_simple_expression:
            d["python_expression_needs_script"] += 1
            py_expr.append(dr.expression)
        else:
            d["simple_expression_or_builtin"] += 1
        if not dr.is_valid:
            d["invalid_with_scripts_disabled"] += 1
        if len(fc.modifiers):
            d["with_fcurve_modifiers"] += 1
        for v in dr.variables:
            d["variable_types"][v.type] += 1
            d["variables_total"] += 1
    d["by_driver_type"] = dict(d["by_driver_type"])
    d["variable_types"] = dict(d["variable_types"])
    d["python_expressions_sample"] = sorted(set(py_expr))[:10]
    res["drivers"] = d

    # drivers on other datablocks in the file (not the armature object / its data)
    others = []
    for idb in bpy.data.user_map().keys():
        if idb is rig or idb is arm:
            continue
        ad = getattr(idb, "animation_data", None)
        if ad and len(ad.drivers):
            others.append({"id": idb.name, "type": type(idb).__name__, "drivers": len(ad.drivers)})
    res["drivers_on_other_datablocks"] = others

    pb_props = sum(len(pb.keys()) for pb in pbs)
    res["custom_properties_on_bones"] = {
        "pose_bone_properties": pb_props,
        "pose_bones_with_properties": sum(1 for pb in pbs if len(pb.keys())),
        "bone_data_properties": sum(len(b.keys()) for b in arm.bones),
    }
    res["bone_collections"] = len(arm.collections_all)
    shapes = {pb.custom_shape.name for pb in pbs if pb.custom_shape}
    res["widget_objects"] = len(shapes)
    res["bones_with_custom_shape"] = sum(1 for pb in pbs if pb.custom_shape)
    res["text_blocks_in_file"] = [{"name": t.name, "chars": len(t.as_string()), "use_module": t.use_module}
                                  for t in bpy.data.texts]
    res["text_blocks_count"] = len(bpy.data.texts)
    res["ik_constraints"] = cons.get("IK", 0)
    ad = rig.animation_data
    res["rig_nla_tracks"] = len(ad.nla_tracks) if ad else 0
    res["action_constraints"] = cons.get("ACTION", 0)
    res["actions_in_file"] = len(bpy.data.actions)
    return res


# ---------------------------------------------------------------------------------------------
# B. dependency depth
# ---------------------------------------------------------------------------------------------

STRICT_KINDS = {"parent", "constraint", "driver", "driver_prop"}
FULL_KINDS = STRICT_KINDS | {"ik_chain", "bbone_handle"}


def build_graph(rig):
    """edges[(x, y)] = set(kinds): bone x depends on bone y."""
    arm = rig.data
    names = {b.name for b in arm.bones}
    edges = defaultdict(set)
    external = Counter()

    def add(x, y, kind):
        if x in names and y in names:
            edges[(x, y)].add(kind)

    for b in arm.bones:
        if b.parent:
            add(b.name, b.parent.name, "parent")
        for side in ("start", "end"):
            if getattr(b, "bbone_handle_type_" + side) != 'NONE':
                h = getattr(b, "bbone_custom_handle_" + side)
                if h:
                    add(b.name, h.name, "bbone_handle")

    def target_bone(obj, sub):
        if obj is None:
            return None
        if obj == rig:
            return sub if sub else None
        external[type(obj).__name__] += 1
        return None

    for pb in rig.pose.bones:
        x = pb.name
        for c in pb.constraints:
            pairs = []
            if c.type == 'ARMATURE':
                for t in c.targets:
                    pairs.append((t.target, t.subtarget))
            else:
                if hasattr(c, "target"):
                    pairs.append((c.target, getattr(c, "subtarget", "")))
                if hasattr(c, "pole_target"):
                    pairs.append((c.pole_target, getattr(c, "pole_subtarget", "")))
            for (o, s) in pairs:
                y = target_bone(o, s)
                if y:
                    add(x, y, "constraint")
                    if c.type == 'IK':
                        # bones above the tip in the IK chain are solved with the same target
                        n = c.chain_count
                        cur = pb.parent
                        k = 1
                        while cur is not None and (n == 0 or k < n):
                            add(cur.name, y, "ik_chain")
                            cur = cur.parent
                            k += 1

    # drivers
    unowned = 0
    for idb, fc in all_driver_fcurves(rig):
        owner = bone_from_path(fc.data_path)
        if owner is None or owner not in names:
            unowned += 1
            continue
        for v in fc.driver.variables:
            for t in v.targets:
                if v.type == 'SINGLE_PROP':
                    if t.id is rig or t.id is rig.data:
                        y = bone_from_path(t.data_path)
                        if y:
                            add(owner, y, "driver_prop")
                    elif t.id is not None:
                        external[type(t.id).__name__] += 1
                elif v.type in ('TRANSFORMS', 'ROTATION_DIFF', 'LOC_DIFF'):
                    if t.id is rig and t.bone_target:
                        add(owner, t.bone_target, "driver")
                    elif t.id is not None and t.id is not rig:
                        external[type(t.id).__name__] += 1
    return names, edges, {"external_references": dict(external), "drivers_without_bone_owner": unowned}


def tarjan_scc(nodes, adj):
    """iterative Tarjan. returns list of components (lists of nodes), dependencies first."""
    index = {}
    low = {}
    onstack = set()
    stack = []
    comps = []
    counter = [0]
    for root in nodes:
        if root in index:
            continue
        work = [(root, iter(adj.get(root, ())))]
        index[root] = low[root] = counter[0]
        counter[0] += 1
        stack.append(root)
        onstack.add(root)
        while work:
            v, it = work[-1]
            adv = False
            for w in it:
                if w not in index:
                    index[w] = low[w] = counter[0]
                    counter[0] += 1
                    stack.append(w)
                    onstack.add(w)
                    work.append((w, iter(adj.get(w, ()))))
                    adv = True
                    break
                elif w in onstack:
                    low[v] = min(low[v], index[w])
            if adv:
                continue
            work.pop()
            if work:
                u = work[-1][0]
                low[u] = min(low[u], low[v])
            if low[v] == index[v]:
                comp = []
                while True:
                    w = stack.pop()
                    onstack.discard(w)
                    comp.append(w)
                    if w == v:
                        break
                comps.append(comp)
    return comps


def analyze_chains(names, edge_kind, deform):
    """edge_kind: {(x, y): 'parent' | 'nonparent'}. Longest dependency chain per deform bone
    (counted in bones, the deform bone itself included). Cycles are contracted into one node."""
    adj = defaultdict(list)
    for (x, y) in edge_kind:
        adj[x].append(y)
    comps = tarjan_scc(sorted(names), adj)
    cid = {}
    for i, comp in enumerate(comps):
        for n in comp:
            cid[n] = i
    cycles = [sorted(c) for c in comps
              if len(c) > 1 or (len(c) == 1 and (c[0], c[0]) in edge_kind)]
    # deps per component
    cdeps = defaultdict(list)
    for (x, y), k in edge_kind.items():
        if cid[x] != cid[y]:
            cdeps[cid[x]].append((cid[y], x, y, k))
    depth = {}
    best = {}
    for i in range(len(comps)):  # comps are emitted dependencies first
        d, b = 1, None
        for (j, x, y, k) in cdeps.get(i, ()):
            cand = depth[j] + 1
            if cand > d or (cand == d and b is not None and k == 'nonparent' and b[3] == 'parent'):
                d, b = cand, (j, x, y, k)
        depth[i] = d
        best[i] = b
    per = {}
    for n in deform:
        c = cid[n]
        path = [n]
        kinds = Counter()
        through_cycle = len(comps[c]) > 1
        cur = c
        while best.get(cur):
            j, x, y, k = best[cur]
            kinds[k] += 1
            path.append(y)
            if len(comps[j]) > 1:
                through_cycle = True
            cur = j
        per[n] = {"chain_bones": depth[c], "parent_edges": kinds["parent"],
                  "non_parent_edges": kinds["nonparent"], "path": path,
                  "through_cycle": through_cycle}
    vals = [v["chain_bones"] for v in per.values()] or [0]
    top = max(per, key=lambda n: (per[n]["chain_bones"], per[n]["non_parent_edges"])) if per else None
    hist = Counter(vals)
    return {
        "deform_bones": len(per),
        "max_chain_bones": max(vals),
        "max_chain_edges": max(vals) - 1,
        "median_chain_bones": statistics.median(vals),
        "mean_chain_bones": round(statistics.mean(vals), 3),
        "longest_chain_example": {"deform_bone": top, **(per[top] if top else {})},
        "histogram_chain_bones": {str(k): hist[k] for k in sorted(hist)},
        "deform_bones_whose_chain_passes_a_cycle": sum(1 for v in per.values() if v["through_cycle"]),
        "cycles_found": len(cycles),
        "cycles": [c[:12] + (["...(%d more)" % (len(c) - 12)] if len(c) > 12 else []) for c in cycles[:10]],
    }


def measure_depth(rig):
    names, edges, info = build_graph(rig)
    deform = [b.name for b in rig.data.bones if b.use_deform]
    res = {"definition": DEPTH_DEFINITION, **info}
    for label, kinds, leaf in (("strict", STRICT_KINDS, False), ("full", FULL_KINDS, False),
                               ("strict_property_reads_are_leaves", STRICT_KINDS, True)):
        ek_all = {}
        ek_np = {}
        counts = Counter()
        nodes = set(names)
        for (x, y), ks in edges.items():
            ks = ks & kinds
            if not ks:
                continue
            for k in ks:
                counts["driver" if k == "driver_prop" else k] += 1
            if leaf and "driver_prop" in ks:
                # a driver reading a bone's custom property depends on that value, not on the bone's
                # parents/constraints: end the chain at a leaf node for that bone
                leafname = y + "@property"
                nodes.add(leafname)
                ek_all[(x, leafname)] = "nonparent"
                ek_np[(x, leafname)] = "nonparent"
                ks = ks - {"driver_prop"}
                if not ks:
                    continue
            ek_all[(x, y)] = "parent" if "parent" in ks else "nonparent"
            if ks - {"parent"}:
                ek_np[(x, y)] = "nonparent"
        res[label] = {
            "edge_counts_by_kind": dict(counts),
            "edges_distinct_pairs": len(ek_all),
            "all_edges": analyze_chains(nodes, ek_all, deform),
            "non_parent_edges_only__DO_NOT_USE_for_levels": analyze_chains(nodes, ek_np, deform),
        }
    # v2: the view to use for the "four levels deep" rule. Parent hops are free, every constraint / driver hop
    # counts 1 and the path continues through the bone it reaches (v1's non-parent view deleted parent edges, so a
    # chain stopped at the first parent link and every rig came out at 2).
    res["levels_parents_free"] = levels_parents_free(names, edges, deform, with_ik_chain=True)
    res["levels_parents_free_no_ik_chain"] = levels_parents_free(names, edges, deform, with_ik_chain=False)
    return res


def levels_parents_free(names, edges, deform, with_ik_chain=True):
    """Longest weighted path per deform bone: parent edge 0, constraint/driver (and IK-chain) edge 1.
    A driver reading a bone's custom property is one hop that ends there (a property has no dependencies)."""
    kinds_ok = STRICT_KINDS | ({"ik_chain"} if with_ik_chain else set())
    adj = defaultdict(list)
    nodes = set(names)
    for (x, y), ks in edges.items():
        ks = ks & kinds_ok
        if not ks:
            continue
        if "driver_prop" in ks:
            leaf = y + "@property"
            nodes.add(leaf)
            adj[x].append((leaf, 1, "driver_prop"))
            ks = ks - {"driver_prop"}
            if not ks:
                continue
        np_kinds = ks - {"parent"}
        adj[x].append((y, 1 if np_kinds else 0, sorted(np_kinds)[0] if np_kinds else "parent"))
    comps = tarjan_scc(sorted(nodes), {k: [w for w, _, _ in v] for k, v in adj.items()})
    cid = {n: i for i, c in enumerate(comps) for n in c}
    best, nxt = {}, {}
    for i, comp in enumerate(comps):  # dependencies first
        b, bn = 0, None
        for n in comp:
            for w, wt, k in adj.get(n, ()):
                j = cid[w]
                if j != i and best[j] + wt > b:
                    b, bn = best[j] + wt, (n, w, k, j)
        best[i], nxt[i] = b, bn
    per = {}
    for d in deform:
        i = cid[d]
        path = [d]
        cur = i
        while nxt.get(cur):
            n, w, k, j = nxt[cur]
            path.append("-%s-> %s" % (k, w))
            cur = j
        per[d] = (best[i], path)
    vals = [v[0] for v in per.values()] or [0]
    top = max(per, key=lambda n: per[n][0]) if per else None
    hist = Counter(vals)
    return {"max_hops": max(vals), "median_hops": statistics.median(vals),
            "histogram_hops": {str(k): hist[k] for k in sorted(hist)},
            "deform_bones_over_4_hops": sum(1 for v in vals if v > 4),
            "longest_example": {"deform_bone": top, "path": per[top][1] if top else []},
            "cycles_contracted": sum(1 for c in comps if len(c) > 1)}


def depsgraph_serial_ops(rig, work):
    """Blender's own operation graph (Depsgraph.debug_relations_graphviz), restricted to the rig object and its
    armature data. Longest chain ending at a deform bone's BONE_DONE, counted in
      constraint_ik_driver_ops : BONE_CONSTRAINTS, POSE_IK_SOLVER, POSE_SPLINE_IK_SOLVER, DRIVER operations
      bone_eval_ops            : the above plus BONE_POSE_PARENT and BONE_SEGMENTS
    These are evaluation steps that must run one after the other."""
    os.makedirs(work, exist_ok=True)
    dot = os.path.join(work, "depsgraph_%d.dot" % os.getpid())
    depsgraph().debug_relations_graphviz(filepath=dot)
    deform = {b.name for b in rig.data.bones if b.use_deform}
    node_re = re.compile(r'^"(\d+)" \[.*?label="([^"]*)"')
    edge_re = re.compile(r'^"(\d+)" -> "(\d+)"')
    ids = {"ID_REF : OB" + rig.name, "ID_REF : AR" + rig.data.name}
    stack, pending, ops, dedges = [], False, {}, []
    with open(dot, encoding="utf-8", errors="replace") as f:
        for line in f:
            line = line.rstrip("\n")
            if line.startswith("subgraph cluster_"):
                stack.append("")
                pending = True
                continue
            if pending and line.startswith("graph ["):
                m = re.search(r'label="([^"]*)"', line)
                stack[-1] = m.group(1) if m else ""
                pending = False
                continue
            if line == "}":
                if stack:
                    stack.pop()
                continue
            m = edge_re.match(line)
            if m:
                dedges.append((m.group(1), m.group(2)))
                continue
            m = node_re.match(line)
            if m and m.group(2):
                idl = next((s for s in stack if s.startswith("ID_REF : ")), "")
                if idl.split(" (orig:")[0].rstrip() in ids:
                    mb = re.match(r"\[Bone Component\] '(.*)' :", stack[-1] if stack else "")
                    ops[m.group(1)] = (m.group(2).split("(")[0], mb.group(1) if mb else None, m.group(2))
    try:
        os.remove(dot)
    except OSError:
        pass
    deps = defaultdict(list)
    for a, b in dedges:
        if a in ops and b in ops:
            deps[b].append(a)
    CD = {"BONE_CONSTRAINTS", "POSE_IK_SOLVER", "POSE_SPLINE_IK_SOLVER", "DRIVER"}
    EV = CD | {"BONE_POSE_PARENT", "BONE_SEGMENTS"}

    def run(counted):
        memo, onpath, cyc = {}, set(), [0]

        def f(n):
            if n in memo:
                return memo[n]
            if n in onpath:
                cyc[0] += 1
                return (0, None)
            onpath.add(n)
            best = (0, None)
            for p in deps.get(n, ()):
                r = f(p)
                if r[0] > best[0]:
                    best = r
            onpath.discard(n)
            w = 1 if ops[n][0] in counted else 0
            memo[n] = (best[0] + w, (n, best[1]) if w else best[1])
            return memo[n]
        old = sys.getrecursionlimit()
        sys.setrecursionlimit(max(old, 200000))
        per = {}
        for nid, (opn, bone, lab) in ops.items():
            if opn == "BONE_DONE" and bone in deform:
                per[bone] = f(nid)
        sys.setrecursionlimit(old)
        if not per:
            return {"max_ops": None}
        vals = [v[0] for v in per.values()]
        top = max(per, key=lambda k: per[k][0])
        chain, cur = [], per[top][1]
        while cur:
            nid, cur = cur
            chain.append(ops[nid][2] + (" @" + ops[nid][1] if ops[nid][1] else ""))
        return {"max_ops": max(vals), "median_ops": statistics.median(vals), "example_deform_bone": top,
                "example_chain_last_first": chain[:40], "cycle_hits": cyc[0]}
    return {"ops_in_rig": len(ops), "constraint_ik_driver_ops": run(CD), "bone_eval_ops": run(EV)}


DEPTH_DEFINITION = (
    "Graph nodes are the armature's bones. Edge X->Y means 'X depends on Y'. Strict edges: "
    "(1) Y is the parent of X; (2) Y is the target/subtarget or pole target/subtarget of a constraint on X "
    "(Armature constraint: any of its targets); (3) Y owns a variable of a driver whose data path is on X "
    "(its pose bone, a constraint of it, or a bone property), either as bone_target of a Transforms/Rotation Diff/"
    "Location Diff variable or as the bone in a single-property data path (custom property or channel read). Full edges add: (4) the bones above the tip "
    "of an IK constraint chain depend on the IK target/pole too; (5) custom bendy-bone handles. Targets that are not "
    "this armature (other objects) and object-level (no bone) references are not edges and are counted as external. "
    "'all_edges': for each deform bone D the longest path D -> ... -> root along dependency edges, counted in bones "
    "(D included; edges = bones - 1); split into parent edges and non-parent edges along that path (a pair that is both "
    "parent and constraint counts as parent; ties prefer the path with more non-parent edges). "
    "'non_parent_edges_only': same, but the graph keeps only constraint/driver (and, for 'full', ik_chain/bbone_handle) "
    "edges, i.e. the levels of constraint and driver dependency, parent links ignored. Cycles (strongly connected groups) "
    "are reported and contracted to one node for the path length. The third view 'strict_property_reads_are_leaves' is "
    "'strict' except that a driver reading a property of bone Y ends its chain at Y (it does not inherit Y's own "
    "parent/constraint chain), which is closer to how Blender orders the evaluation. "
    "v2: 'non_parent_edges_only' deletes parent edges, so any chain stops at the first parent link; it is kept "
    "for comparison with v1 only. The view for the four-level rule is 'levels_parents_free': every edge is kept, "
    "parent edges weigh 0, constraint/driver/IK-chain edges weigh 1, a custom-property read is one hop to a leaf; "
    "the number is the most constraint/driver hops between a deform bone and anything it depends on. "
    "'depsgraph_serial_ops' reads Blender's own operation graph and counts constraint-stack, IK-solver and driver "
    "operations that must run one after the other before a deform bone is done."
)

# ---------------------------------------------------------------------------------------------
# C. evaluation cost
# ---------------------------------------------------------------------------------------------


def bound_meshes(rig, cfg):
    names = cfg.get("meshes")
    if names:
        return [bpy.data.objects[n] for n in names]
    out = []
    for ob in bpy.data.objects:
        if ob.type != 'MESH':
            continue
        if ob.parent is rig or any(m.type == 'ARMATURE' and m.object is rig for m in ob.modifiers):
            if ob.name in bpy.context.view_layer.objects:
                out.append(ob)
    return out


def keep_set(rig):
    """objects that must stay evaluated: the rig, its parents, object targets of its constraints/drivers."""
    keep = {rig}
    p = rig.parent
    while p:
        keep.add(p)
        p = p.parent
    for pb in rig.pose.bones:
        for c in pb.constraints:
            for attr in ("target", "pole_target"):
                o = getattr(c, attr, None)
                if o:
                    keep.add(o)
            if c.type == 'ARMATURE':
                for t in c.targets:
                    if t.target:
                        keep.add(t.target)
    for idb, fc in all_driver_fcurves(rig):
        for v in fc.driver.variables:
            for t in v.targets:
                if isinstance(t.id, bpy.types.Object):
                    keep.add(t.id)
    return keep


class Isolation:
    """hide everything but the rig (and optionally its meshes) from the depsgraph."""

    def __init__(self, rig, meshes):
        self.rig, self.meshes = rig, meshes
        self.keep = keep_set(rig)
        self.saved = {ob: ob.hide_viewport for ob in bpy.context.view_layer.objects}

    def set(self, with_meshes):
        mset = set(self.meshes)
        for ob in self.saved:
            vis = ob in self.keep or (with_meshes and ob in mset)
            ob.hide_viewport = not vis
        update()

    def restore(self):
        for ob, h in self.saved.items():
            ob.hide_viewport = h
        update()


def make_reference(n_bones=REF_BONES):
    """Plain chain of REF_BONES bones, no constraints, no drivers, own scene."""
    arm = bpy.data.armatures.new("HARNESS_REF")
    ob = bpy.data.objects.new("HARNESS_REF", arm)
    cur_scene = bpy.context.scene
    cur_scene.collection.objects.link(ob)
    vl = bpy.context.view_layer
    prev_active = vl.objects.active
    vl.objects.active = ob
    bpy.ops.object.mode_set(mode='EDIT')
    prev = None
    for i in range(n_bones):
        eb = arm.edit_bones.new("ref%02d" % i)
        eb.head = (0, 0, 0.1 * i)
        eb.tail = (0, 0, 0.1 * (i + 1))
        if prev:
            eb.parent = prev
            eb.use_connect = True
        prev = eb
    bpy.ops.object.mode_set(mode='OBJECT')
    cur_scene.collection.objects.unlink(ob)
    vl.objects.active = prev_active
    sc = bpy.data.scenes.new("HARNESS_REF_SCENE")
    sc.collection.objects.link(ob)
    return sc, ob


def time_frame_steps(scene, frames):
    ts = []
    for f in frames:
        t = time.perf_counter()
        scene.frame_set(f)
        ts.append((time.perf_counter() - t) * 1000.0)
    return ts


def time_drag_steps(view_layer, setter, n):
    ts = []
    for i in range(n):
        setter(i % 2)
        t = time.perf_counter()
        view_layer.update()
        ts.append((time.perf_counter() - t) * 1000.0)
    return ts


def frame_sequence(n, f0, f1):
    span = f1 - f0
    return [f0 + (i % span) for i in range(n)]


def block_ms(step, n):
    """mean time of one step over a block of n steps, one perf_counter pair around the whole block"""
    gc.collect()
    gc.disable()
    t = time.perf_counter()
    for i in range(n):
        step(i)
    dt = time.perf_counter() - t
    gc.enable()
    return dt * 1000.0 / n


def blocks_ms(step, n):
    block_ms(step, n)  # first block dropped: evaluation caches and copies are built here
    vals = [block_ms(step, n) for _ in range(N_BLOCKS)]
    med = statistics.median(vals)
    return {"median_ms": round(med, 5), "min_ms": round(min(vals), 5), "max_ms": round(max(vals), 5),
            "spread_percent": round((max(vals) - min(vals)) / med * 100.0, 1) if med else None,
            "blocks_ms": [round(v, 5) for v in vals], "steps_per_block": n}


def key_all_bones(ob, frames=(1, 21)):
    """key location, rotation and scale of every pose bone (at its current value) on the given frames"""
    for f in frames:
        for pb in ob.pose.bones:
            pb.keyframe_insert("location", frame=f, group=pb.name)
            rp = {"QUATERNION": "rotation_quaternion", "AXIS_ANGLE": "rotation_axis_angle"}.get(
                pb.rotation_mode, "rotation_euler")
            pb.keyframe_insert(rp, frame=f, group=pb.name)
            pb.keyframe_insert("scale", frame=f, group=pb.name)


def measure_reference(label, n_bones=REF_BIG):
    """plain chain, no constraints, no drivers, every bone keyed; block timing"""
    sc, ob = make_reference(n_bones)
    ob.animation_data_create()
    ob.animation_data.action = bpy.data.actions.new("HARNESS_REF_ACTION")
    key_all_bones(ob)
    for i in range(n_bones):
        sp = {"bone": "ref%02d" % i, "channel": "rotation", "axis": 0, "amount": 8.0}
        apply_control(ob, sp, 1.0)
        key_control(ob, sp, 21)
    vl = sc.view_layers[0]
    fs = blocks_ms(lambda i: sc.frame_set(1 + i % 20), BLOCK_FRAME_STEPS)

    def full(i):
        ob.update_tag()
        vl.update()
    fr = blocks_ms(full, BLOCK_DRAG_STEPS)
    act = ob.animation_data.action
    ob.animation_data.action = None
    bpy.data.actions.remove(act)
    return {"label": label, "bones": n_bones, "frame_step_all_bones_keyed": fs, "full_reevaluation_step": fr}


def empty_scene_frame_step():
    sc = bpy.data.scenes.new("HARNESS_EMPTY")
    r = blocks_ms(lambda i: sc.frame_set(1 + i % 20), BLOCK_FRAME_STEPS)
    bpy.data.scenes.remove(sc)
    return r


# nudge test: which deform bones move when a control is moved
def controls_effect(rig, controls, dnames):
    reset_pose(rig)
    update()
    base = deform_matrices(rig, dnames)
    out = []
    for sp in controls:
        apply_control(rig, sp, 1.0)
        update()
        cur = deform_matrices(rig, dnames)
        moved = 0
        maxmm = 0.0
        for n in dnames:
            a, b = mat_from_list(base[n]), mat_from_list(cur[n])
            dmm = (a.translation - b.translation).length * 1000.0
            drot = quat_angle_deg(a.to_3x3().normalized().to_quaternion(),
                                  b.to_3x3().normalized().to_quaternion())
            if dmm > 0.1 or drot > 0.01:
                moved += 1
            maxmm = max(maxmm, dmm)
        out.append({"bone": sp["bone"], "channel": sp.get("channel", "rotation"),
                    "deform_bones_moved": moved, "max_deform_translation_mm": round(maxmm, 3)})
        apply_control(rig, sp, 0.0)
        update()
    return out


def measure_cost(rig, cfg, dnames):
    """v2: block timing; config-independent rows (every bone keyed, full re-evaluation) next to the
    config rows; meshes timed as in the file and with only their Armature modifiers on."""
    scene = bpy.context.scene
    vl = bpy.context.view_layer
    meshes = bound_meshes(rig, cfg)
    res = {"machine_note": "one desktop PC, other programs running; compare within one run, report the spread",
           "threads": {"scene_render_threads": scene.render.threads, "threads_mode": scene.render.threads_mode,
                       "command_line": [a for a in sys.argv if a in ("-t", "--threads")]},
           "block_frame_steps": BLOCK_FRAME_STEPS, "block_drag_steps": BLOCK_DRAG_STEPS, "blocks": N_BLOCKS,
           "meshes_used": [{"name": m.name, "vertices": len(m.data.vertices),
                            "shape_keys": len(m.data.shape_keys.key_blocks) if m.data.shape_keys else 0,
                            "modifiers": [{"type": md.type, "viewport": md.show_viewport,
                                           "levels": getattr(md, "levels", None),
                                           "preserve_volume": getattr(md, "use_deform_preserve_volume", None)}
                                          for md in m.modifiers]} for m in meshes]}
    iso = Isolation(rig, meshes)
    prev_action = rig.animation_data.action if rig.animation_data else None
    if rig.animation_data is None:
        rig.animation_data_create()
    nla_mute = [(t, t.mute) for t in rig.animation_data.nla_tracks]
    for t, _ in nla_mute:
        t.mute = True
    res["empty_scene_frame_step"] = empty_scene_frame_step()
    ref_before = measure_reference("before")
    modifiers_saved = {(m.name, md.name): md.show_viewport for m in meshes for md in m.modifiers}

    def mesh_mods(armature_only):
        for m in meshes:
            for md in m.modifiers:
                md.show_viewport = (md.type == 'ARMATURE') if armature_only else modifiers_saved[(m.name, md.name)]

    variants = cfg["variants"]
    vres = []
    for var in variants:
        controls = var["controls"]
        if cfg.get("n_controls"):
            controls = controls[:cfg["n_controls"]]
        saved_props = []
        for s in var.get("set", []):
            saved_props.append((s["path"], set_by_path(rig, s["path"], s["value"])))
        reset_pose(rig)
        update()
        v = {"name": var["name"], "controls_keyed": len(controls)}
        v["controls_effect"] = controls_effect(rig, controls, dnames)
        v["controls_without_effect"] = [c["bone"] for c in v["controls_effect"] if c["deform_bones_moved"] == 0]
        v["controls_locked_in_ui"] = ["%s %s %s" % (c["bone"], c.get("channel", "rotation"), c.get("axis", 0))
                                      for c in controls if channel_locked(rig, c)]
        dspec = controls[var.get("drag", 0)]

        for mode in ("armature_only", "with_meshes", "with_meshes_armature_modifier_only"):
            iso.set(with_meshes=(mode != "armature_only"))
            mesh_mods(mode == "with_meshes_armature_modifier_only")
            reset_pose(rig)
            rig.animation_data.action = None
            update()
            m = {"objects_in_depsgraph": sorted(o.name for o in depsgraph().objects
                                                if o.type in ('MESH', 'ARMATURE'))}

            def drag(i, dspec=dspec):
                apply_control(rig, dspec, float(i % 2))
                vl.update()
            m["drag_step"] = blocks_ms(drag, BLOCK_DRAG_STEPS)
            reset_pose(rig)
            update()
            if mode == "armature_only":
                def full(i):
                    rig.update_tag()
                    vl.update()
                # IK cost depends on the pose (a nearly straight limb at rest solves fast): time the whole-rig
                # re-evaluation in the posed state (all config controls at their amount) and at the file pose
                for sp in controls:
                    apply_control(rig, sp, 1.0)
                update()
                m["full_reevaluation_step"] = blocks_ms(full, BLOCK_DRAG_STEPS)
                reset_pose(rig)
                update()
                m["full_reevaluation_step_file_pose"] = blocks_ms(full, BLOCK_DRAG_STEPS)
                # config controls keyed only (v1 row; depends on the config)
                act = bpy.data.actions.new("HARNESS_cfg_" + var["name"])
                rig.animation_data.action = act
                for fr, fac in ((1, 0.0), (21, 1.0)):
                    for sp in controls:
                        apply_control(rig, sp, fac)
                        key_control(rig, sp, fr)
                m["frame_step_config_keyed"] = blocks_ms(lambda i: scene.frame_set(1 + i % 20), BLOCK_FRAME_STEPS)
                rig.animation_data.action = None
                bpy.data.actions.remove(act)
                reset_pose(rig)
            # every bone keyed (how animators key a rig), the config motion on top
            act = bpy.data.actions.new("HARNESS_all_" + var["name"] + "_" + mode)
            rig.animation_data.action = act
            key_all_bones(rig)
            for sp in controls:
                apply_control(rig, sp, 1.0)
                key_control(rig, sp, 21)
            reset_pose(rig)
            m["frame_step_all_bones_keyed"] = blocks_ms(lambda i: scene.frame_set(1 + i % 20), BLOCK_FRAME_STEPS)
            if mode != "armature_only" and meshes:
                def verts(f):
                    scene.frame_set(f)
                    ev = meshes[0].evaluated_get(depsgraph())
                    me = ev.to_mesh()
                    pts = [vv.co.copy() for vv in me.vertices]
                    ev.to_mesh_clear()
                    return pts
                a, b = verts(1), verts(21)
                n = min(len(a), len(b))
                m["mesh_check"] = {
                    "evaluated_vertices": len(a),
                    "max_vertex_move_between_frame_1_and_21_mm": round(
                        max(((a[i] - b[i]).length for i in range(n)), default=0) * 1000.0, 3)}
            rig.animation_data.action = None
            bpy.data.actions.remove(act)
            reset_pose(rig)
            v[mode] = m
        mesh_mods(False)
        for path, old in saved_props:
            set_by_path(rig, path, old)
        vres.append(v)
    iso.restore()
    for t, mu in nla_mute:
        t.mute = mu
    rig.animation_data.action = prev_action
    reset_pose(rig)
    update()
    ref_after = measure_reference("after")
    rf = (ref_before["frame_step_all_bones_keyed"]["median_ms"] + ref_after["frame_step_all_bones_keyed"]["median_ms"]) / 2
    rr = (ref_before["full_reevaluation_step"]["median_ms"] + ref_after["full_reevaluation_step"]["median_ms"]) / 2

    def drift(a, b):
        return round(abs(a - b) / ((a + b) / 2) * 100.0, 1)
    res["reference_chain"] = {
        "description": "plain chain of %d bones, no constraints, no drivers, every bone keyed, own scene" % REF_BIG,
        "before": ref_before, "after": ref_after,
        "mean_frame_step_ms": round(rf, 5), "mean_full_reevaluation_ms": round(rr, 5),
        "drift_between_before_and_after_percent": {
            "frame_step": drift(ref_before["frame_step_all_bones_keyed"]["median_ms"],
                                ref_after["frame_step_all_bones_keyed"]["median_ms"]),
            "full_reevaluation": drift(ref_before["full_reevaluation_step"]["median_ms"],
                                       ref_after["full_reevaluation_step"]["median_ms"]),
            "note": "over 10 percent: the machine load changed during the run; repeat it"}}
    for v in vres:
        a = v["armature_only"]
        a["ratio_to_reference_%d_bone_chain" % REF_BIG] = {
            "frame_step_all_bones_keyed": round(a["frame_step_all_bones_keyed"]["median_ms"] / rf, 3),
            "full_reevaluation_step": round(a["full_reevaluation_step"]["median_ms"] / rr, 3)}
    res["variants"] = vres
    return res


# ---------------------------------------------------------------------------------------------
# D. no script in the file
# ---------------------------------------------------------------------------------------------

def read_driven(fc_owner, fc):
    ev = fc_owner.evaluated_get(depsgraph())
    v = ev.path_resolve(fc.data_path)
    if fc.array_index >= 0 and hasattr(v, "__len__") and not isinstance(v, str):
        v = v[fc.array_index]
    return float(v)


def transform_holder(rig, tgt):
    if tgt.id is None:
        return None
    if tgt.id is rig and tgt.bone_target and tgt.bone_target in rig.pose.bones:
        return rig.pose.bones[tgt.bone_target]
    if isinstance(tgt.id, bpy.types.Object):
        return tgt.id
    return None


def snapshot_transform(h):
    return (tuple(h.location), tuple(h.rotation_quaternion), tuple(h.rotation_euler),
            tuple(h.rotation_axis_angle), tuple(h.scale))


def restore_transform(h, s):
    h.location, h.rotation_quaternion, h.rotation_euler, h.rotation_axis_angle, h.scale = s


def perturb_transform(h, ttype):
    ax = {"X": 0, "Y": 1, "Z": 2}.get(ttype[-1], 0)
    if ttype.startswith("LOC"):
        loc = list(h.location)
        loc[ax] += 0.1
        h.location = loc
    elif ttype.startswith("ROT"):
        if h.rotation_mode == 'QUATERNION':
            v = [0, 0, 0]
            v[ax if ttype[-1] in "XYZ" else 0] = 1
            h.rotation_quaternion = Quaternion(v, 0.4) @ h.rotation_quaternion
        elif h.rotation_mode == 'AXIS_ANGLE':
            h.rotation_axis_angle = (0.4, 1, 0, 0)
        else:
            e = list(h.rotation_euler)
            e[ax if ttype[-1] in "XYZ" else 0] += 0.4
            h.rotation_euler = e
    elif ttype.startswith("SCALE"):
        s = list(h.scale)
        if ttype == "SCALE_AVG":
            s = [x * 1.3 for x in s]
        else:
            s[ax] *= 1.3
        h.scale = s


def test_drivers(rig):
    """for every driver: does changing one of its inputs change its output? (scripts not executed)"""
    update()
    results = []
    counts = Counter()
    for idb, fc in all_driver_fcurves(rig):
        dr = fc.driver
        owner = "object" if idb is rig else "armature_data"
        entry = {"owner": owner, "data_path": fc.data_path, "index": fc.array_index,
                 "type": dr.type, "expression": dr.expression if dr.type == 'SCRIPTED' else None,
                 "simple": dr.is_simple_expression if dr.type == 'SCRIPTED' else True,
                 "is_valid": dr.is_valid}
        try:
            base = read_driven(idb, fc)
        except Exception as e:
            entry["status"] = "unreadable_output"
            entry["error"] = str(e)[:100]
            counts[entry["status"]] += 1
            results.append(entry)
            continue
        entry["value"] = base
        tested = 0
        responded = False
        for v in dr.variables:
            for t in v.targets[:(2 if v.type in ('ROTATION_DIFF', 'LOC_DIFF') else 1)]:
                try:
                    if v.type == 'SINGLE_PROP' and t.id is not None:
                        dp = t.data_path
                        if dp.endswith('"]') or dp.endswith("']"):
                            i = dp.rfind("[")
                            parent = t.id.path_resolve(dp[:i])
                            key = ast.literal_eval(dp[i + 1:-1])
                            cur = parent[key]
                            setter = lambda val, parent=parent, key=key, tid=t.id: (
                                parent.__setitem__(key, val), tid.update_tag())
                        else:
                            p, _, attr = dp.rpartition(".")
                            parent = t.id.path_resolve(p) if p else t.id
                            cur = getattr(parent, attr)
                            setter = lambda val, parent=parent, attr=attr: setattr(parent, attr, val)
                        if isinstance(cur, (list, tuple)) or hasattr(cur, "__len__"):
                            continue
                        curf = float(cur)
                        cands = [x for x in (1.0, 0.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0, 9.0, 0.5, curf + 1.0, curf - 1.0)
                                 if abs(x - curf) > 1e-9]
                        tested += 1
                        for cv in cands:
                            if isinstance(cur, bool):
                                cv = cv > 0.5
                            elif isinstance(cur, int):
                                cv = int(cv)
                            setter(cv)
                            update()
                            out = read_driven(idb, fc)
                            setter(cur)
                            if abs(out - base) > 1e-7:
                                responded = True
                                break
                        setter(cur)
                        update()
                    elif v.type in ('TRANSFORMS', 'ROTATION_DIFF', 'LOC_DIFF'):
                        h = transform_holder(rig, t)
                        if h is None:
                            continue
                        snap = snapshot_transform(h)
                        tested += 1
                        types = [v.targets[0].transform_type] if v.type == 'TRANSFORMS' else \
                            ["ROT_X", "LOC_X", "ROT_Y", "LOC_Y"]
                        for tt in types:
                            perturb_transform(h, tt)
                            update()
                            out = read_driven(idb, fc)
                            restore_transform(h, snap)
                            if abs(out - base) > 1e-7:
                                responded = True
                                break
                        restore_transform(h, snap)
                        update()
                except Exception as e:
                    entry.setdefault("errors", []).append(str(e)[:100])
                if responded:
                    break
            if responded:
                break
        entry["status"] = "responds" if responded else ("no_response" if tested else "untestable")
        counts[entry["status"]] += 1
        results.append(entry)
    update()
    # v2: one verdict per driver. 'responds' alone is not enough: a driver can respond to one input while another
    # variable is unresolved (path to a property group that only exists while an add-on is registered).
    verdicts = Counter()
    for (idb, fc), r in zip(all_driver_fcurves(rig), results):
        dr = fc.driver
        unresolved = 0
        for v in dr.variables:
            for t in v.targets[:(2 if v.type in ('ROTATION_DIFF', 'LOC_DIFF') else 1)]:
                if t.id is None:
                    unresolved += 1
                elif v.type == 'SINGLE_PROP':
                    try:
                        t.id.path_resolve(t.data_path)
                    except Exception:
                        unresolved += 1
                elif t.bone_target and isinstance(t.id, bpy.types.Object) and t.id.type == 'ARMATURE' \
                        and t.bone_target not in t.id.pose.bones:
                    unresolved += 1
        r["unresolved_variables"] = unresolved
        if r["status"] == "unreadable_output":
            vd = "broken_driven_property_missing"
        elif dr.type == 'SCRIPTED' and not dr.is_simple_expression:
            vd = "needs_python"
        elif unresolved or not dr.is_valid:
            vd = "broken_unresolved_input" if unresolved else "broken_invalid"
        elif r["status"] == "responds":
            vd = "works_without_scripts"
        elif r["status"] == "no_response":
            vd = "no_response"
        else:
            vd = "untestable"
        r["verdict"] = vd
        verdicts[vd] += 1
    bad = [r for r in results if r["verdict"] != "works_without_scripts"]
    return {"verdicts": dict(verdicts), "summary": dict(counts), "total_drivers": len(results),
            "works_without_scripts": verdicts.get("works_without_scripts", 0),
            "note": "verdict works_without_scripts = valid, all inputs resolve, no Python, and changing an input "
                    "changed the driven value with scripts disabled. It does not prove the value is the one the "
                    "engine's add-on would produce (an add-on handler may also write the inputs): compare a posed "
                    "frame with the add-on enabled and disabled for that. status is the raw response test.",
            "not_working": bad[:40], "not_working_count": len(bad)}


UI_ATTRS = ("bl_idname", "bl_label", "bl_space_type", "bl_region_type", "bl_category", "bl_context", "bl_parent_id")


def scan_texts():
    out = []
    for txt in bpy.data.texts:
        src = txt.as_string()
        entry = {"name": txt.name, "lines": src.count("\n") + 1, "use_module": txt.use_module}
        try:
            tree = ast.parse(src)
        except SyntaxError as e:
            entry["error"] = "syntax error: %s" % e
            out.append(entry)
            continue
        classes = []
        for node in ast.walk(tree):
            if isinstance(node, ast.ClassDef):
                bases = [ast.unparse(b) for b in node.bases]
                kind = "other"
                for k in ("Operator", "Panel", "Menu", "Header", "PropertyGroup", "UIList", "AddonPreferences"):
                    if any(b.endswith(k) for b in bases):
                        kind = k.lower()
                        break
                attrs = {}
                for st in node.body:
                    if isinstance(st, ast.Assign) and len(st.targets) == 1 and isinstance(st.targets[0], ast.Name) \
                            and st.targets[0].id in UI_ATTRS:
                        attrs[st.targets[0].id] = ast.unparse(st.value)[:80]
                classes.append({"class": node.name, "kind": kind, "bases": bases, **attrs})
        kinds = Counter(c["kind"] for c in classes)
        seg = src
        entry["classes_by_kind"] = dict(kinds)
        entry["classes"] = classes[:120]
        entry["registers_driver_namespace_functions"] = "driver_namespace" in src
        entry["registers_handlers"] = "app.handlers" in src
        entry["defines_register_function"] = any(isinstance(n, ast.FunctionDef) and n.name == "register"
                                                 for n in ast.walk(tree))
        out.append(entry)
    return out


# ---------------------------------------------------------------------------------------------
# E / F. save-load and plain Blender
# ---------------------------------------------------------------------------------------------

def pose_and_key_for_roundtrip(rig, controls, frames):
    reset_pose(rig)
    if rig.animation_data is None:
        rig.animation_data_create()
    act = bpy.data.actions.new("HARNESS_ROUNDTRIP")
    rig.animation_data.action = act
    facs = {frames[0]: 0.5, frames[1]: 1.0}
    for fr in frames[:2]:
        for sp in controls:
            apply_control(rig, sp, facs[fr])
            key_control(rig, sp, fr)
    return act


def dump_matrices(armature, frames, outpath):
    rig = get_rig(armature)
    dn = deform_names(rig)
    sc = bpy.context.scene
    data = {"blender": bpy.app.version_string, "hash": bpy.app.build_hash.decode(), "frames": {}}
    for f in frames:
        sc.frame_set(f)
        data["frames"][str(f)] = deform_matrices(rig, dn)
    json.dump(data, open(outpath, "w"))


def roundtrip(cfg, work, plain_exe, keep):
    rig = get_rig(cfg["armature"])
    dn = deform_names(rig)
    sc = bpy.context.scene
    unit = sc.unit_settings.scale_length
    res = {"variants": []}
    saved_files = []
    for var in cfg["variants"]:
        controls = var["controls"]
        saved_props = []
        for s in var.get("set", []):
            saved_props.append((s["path"], set_by_path(rig, s["path"], s["value"])))
        frames = [1, 11]
        check_frames = [1, 6, 11]
        pose_and_key_for_roundtrip(rig, controls, frames)
        before = {}
        for f in check_frames:
            sc.frame_set(f)
            before[f] = deform_matrices(rig, dn)
        fp = os.path.join(work, "%s__%s__roundtrip.blend" % (cfg["id"], var["name"]))
        os.makedirs(work, exist_ok=True)
        bpy.ops.wm.save_as_mainfile(filepath=fp, copy=True, compress=True)
        saved_files.append(fp)
        # clean our changes in the live session
        rig.animation_data.action = None
        reset_pose(rig)
        for path, old in saved_props:
            set_by_path(rig, path, old)
        v = {"name": var["name"], "file_size_kb": round(os.path.getsize(fp) / 1024.0, 1),
             "frames_compared": check_frames}
        saved_meta = {"armature": cfg["armature"], "deform_names": dn, "unit": unit, "before": before, "fp": fp}
        res["variants"].append((v, saved_meta))
    # reload each and compare (this replaces the session data, so it must come last)
    out_variants = []
    for v, meta in res["variants"]:
        bpy.ops.wm.open_mainfile(filepath=meta["fp"])
        rig2 = get_rig(meta["armature"])
        sc2 = bpy.context.scene
        worst = {"max_translation_mm": 0.0, "max_rotation_deg": 0.0, "max_scale_rel": 0.0}
        after = {}
        for f in v["frames_compared"]:
            sc2.frame_set(f)
            after[f] = deform_matrices(rig2, meta["deform_names"])
            c = compare_matrices(meta["before"][f], after[f], meta["unit"])
            for k in worst:
                worst[k] = max(worst[k], c[k])
            if c["bones_missing_after"]:
                v["bones_missing_after_load"] = c["bones_missing_after"]
        v["same_session_vs_reloaded"] = {k: round(x, 6) for k, x in worst.items()}
        v["action_present_after_reload"] = bool(rig2.animation_data and rig2.animation_data.action)
        # plain Blender
        if plain_exe:
            pv = run_plain(plain_exe, meta, v, work)
            v["plain_blender"] = pv
        out_variants.append(v)
        if not keep:
            try:
                os.remove(meta["fp"])
            except OSError:
                pass
    return {"variants": out_variants,
            "method": "pose controls (0.5 and 1.0 of the config amount) keyed at frames 1 and 11, matrices of all deform "
                      "bones (world space) recorded at frames 1, 6, 11, file saved, reloaded, matrices recorded again "
                      "and compared; the saved file is also evaluated by the plain Blender binary if given."}


def run_plain(exe, meta, v, work):
    out = os.path.join(work, "plain_dump.json")
    env = dict(os.environ)
    env["BLENDER_USER_RESOURCES"] = os.path.join(work, "userres_plain")
    os.makedirs(env["BLENDER_USER_RESOURCES"], exist_ok=True)
    cmd = [exe, "-b", "--factory-startup", meta["fp"], "--python-exit-code", "1", "--python",
           os.path.abspath(__file__), "--", "--dump", meta["armature"],
           ",".join(str(f) for f in v["frames_compared"]), out]
    if os.path.exists(out):
        os.remove(out)
    try:
        r = subprocess.run(cmd, env=env, capture_output=True, text=True, timeout=300)
    except Exception as e:
        return {"error": str(e)}
    if r.returncode != 0 or not os.path.exists(out):
        return {"error": "plain run failed rc=%s" % r.returncode, "stderr_tail": r.stderr[-300:]}
    d = json.load(open(out))
    worst = {"max_translation_mm": 0.0, "max_rotation_deg": 0.0, "max_scale_rel": 0.0}
    for f in v["frames_compared"]:
        c = compare_matrices(meta["before"][f], d["frames"][str(f)], meta["unit"])
        for k in worst:
            worst[k] = max(worst[k], c[k])
    os.remove(out)
    return {"binary_version": d["blender"], "hash": d["hash"],
            **{k: round(x, 6) for k, x in worst.items()}}


# ---------------------------------------------------------------------------------------------
# main
# ---------------------------------------------------------------------------------------------

def main(argv):
    if argv and argv[0] == "--dump":
        dump_matrices(argv[1], [int(x) for x in argv[2].split(",")], argv[3])
        return
    cfg_path, out_path = argv[0], argv[1]
    work = os.path.join(os.path.dirname(os.path.abspath(out_path)), "..", "work")
    plain = None
    keep = False
    only = set("ABCDEF")
    i = 2
    while i < len(argv):
        if argv[i] == "--work":
            work = argv[i + 1]
            i += 1
        elif argv[i] == "--plain-blender":
            plain = argv[i + 1]
            i += 1
        elif argv[i] == "--keep-files":
            keep = True
        elif argv[i] == "--only":
            only = set(argv[i + 1].replace(",", ""))
            i += 1
        i += 1
    work = os.path.abspath(work)
    cfg = json.load(open(cfg_path))
    rig = get_rig(cfg["armature"])
    save_file_pose(rig)
    dn = deform_names(rig)
    result = {
        "harness_version": HARNESS_VERSION,
        "harness_sha256": hashlib.sha256(open(os.path.abspath(__file__), "rb").read()).hexdigest(),
        "id": cfg["id"], "armature": cfg["armature"],
        "when": datetime.datetime.now().isoformat(timespec="seconds"),
        "blender": bpy.app.version_string, "build_hash": bpy.app.build_hash.decode(),
        "machine": "one desktop PC, other programs running (%s)" % platform.platform(),
        "scripts_auto_execute": bpy.context.preferences.filepaths.use_scripts_auto_execute,
        "config": cfg,
    }
    t0 = time.time()
    if "A" in only:
        result["A_size"] = measure_size(rig, cfg)
    nonrest = non_rest_saved_pose(rig)
    result["bones_with_non_rest_pose_in_file"] = {"count": len(nonrest), "sample": nonrest[:20],
                                                  "note": "v2 keeps these values as the base pose"}
    if "B" in only:
        result["B_depth"] = measure_depth(rig)
        result["B_depth"]["depsgraph_serial_ops"] = depsgraph_serial_ops(rig, work)
        lp = result["B_depth"]["levels_parents_free"]
        dg = result["B_depth"]["depsgraph_serial_ops"]["constraint_ik_driver_ops"]
        result["B_levels_summary"] = {
            "constraint_driver_hops_parents_free_max": lp["max_hops"],
            "constraint_driver_hops_parents_free_median": lp["median_hops"],
            "deform_bones_over_4_hops": lp["deform_bones_over_4_hops"],
            "depsgraph_serial_constraint_ik_driver_ops_max": dg.get("max_ops"),
            "depsgraph_serial_constraint_ik_driver_ops_median": dg.get("median_ops"),
            "evaluation_order_bones_edges_max": result["B_depth"]["strict_property_reads_are_leaves"]["all_edges"]["max_chain_edges"],
            "use": "the four-level rule is read on constraint_driver_hops_parents_free_max (see REVIEW.md)"}
    if "D" in only:
        result["D_no_script"] = {"driver_tests": test_drivers(rig), "text_blocks": scan_texts()}
    if "C" in only:
        result["C_cost"] = measure_cost(rig, cfg, dn)
    if "E" in only or "F" in only:
        result["E_F_roundtrip"] = roundtrip(cfg, work, plain if "F" in only else None, keep)
    result["run_seconds"] = round(time.time() - t0, 1)
    json.dump(result, open(out_path, "w"), indent=1, default=str)
    print("HARNESS DONE", out_path)


if __name__ == "__main__":
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    main(args)
