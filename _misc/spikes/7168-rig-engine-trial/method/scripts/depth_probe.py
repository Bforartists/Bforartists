"""Independent dependency-depth probe (reviewer's own code, not the harness).

  bforartists -b --factory-startup <file> --python depth_probe.py -- <armature> <out.json> <tmp.dot>

Definitions computed (all per deform bone, report max and median):
  A  'parents dropped'   : graph of constraint/driver edges only, parent edges deleted, longest path in edges
                           (what the frozen harness calls non_parent_edges_only / strict).
  B  'parents free'      : all edges kept, parent edges weigh 0, constraint / driver / IK-chain edges weigh 1;
                           longest weighted path = number of constraint or driver hops on the worst chain,
                           where reaching a bone through its parent costs nothing. A driver that reads a bone's
                           custom property is one hop and ends there (a property is set by hand, it has no
                           dependencies of its own).
  B0 same as B but without the IK-chain edges (only the tip bone of an IK chain depends on the target).
  C  'evaluation order, bones' : all edges weigh 1 (parent too), property reads are leaves; longest path in edges.
  D  'Blender depsgraph' : the real operation graph Blender built for this file (debug_relations_graphviz),
                           restricted to operations of the rig object and its armature data.
                           D_cd  = longest chain counted in constraint-stack, IK-solver and driver operations only
                           D_ops = longest chain counted in bone evaluation operations
                                   (BONE_POSE_PARENT, BONE_CONSTRAINTS, POSE_IK_SOLVER, DRIVER, BONE_SEGMENTS)
"""
import bpy, sys, re, json, statistics
from collections import defaultdict

argv = sys.argv[sys.argv.index("--") + 1:]
ARM, OUT, DOT = argv[0], argv[1], argv[2]
rig = bpy.data.objects[ARM]
names = [b.name for b in rig.data.bones]
nameset = set(names)
deform = [b.name for b in rig.data.bones if b.use_deform]

BONE_RE = re.compile(r'(?:^|\.)(?:pose\.)?bones\["((?:[^"\\]|\\.)*)"\]')


def bone_of(path):
    m = BONE_RE.search(path or "")
    return m.group(1) if m else None


# ---- edges: x depends on y ---------------------------------------------------------------
edges = []  # (x, y, kind) kind in parent, constraint, ik_chain, driver_bone, driver_prop
for b in rig.data.bones:
    if b.parent:
        edges.append((b.name, b.parent.name, "parent"))
for pb in rig.pose.bones:
    for c in pb.constraints:
        tg = []
        if c.type == 'ARMATURE':
            tg = [(t.target, t.subtarget) for t in c.targets]
        else:
            if hasattr(c, "target"):
                tg.append((c.target, getattr(c, "subtarget", "")))
            if hasattr(c, "pole_target"):
                tg.append((c.pole_target, getattr(c, "pole_subtarget", "")))
        for o, s in tg:
            if o is rig and s in nameset:
                edges.append((pb.name, s, "constraint"))
                if c.type == 'IK':
                    cur, k = pb.parent, 1
                    while cur is not None and (c.chain_count == 0 or k < c.chain_count):
                        edges.append((cur.name, s, "ik_chain"))
                        cur, k = cur.parent, k + 1
for idb in (rig, rig.data):
    ad = idb.animation_data
    if not ad:
        continue
    for fc in ad.drivers:
        owner = bone_of(fc.data_path)
        if owner not in nameset:
            continue
        for v in fc.driver.variables:
            for t in v.targets:
                if v.type == 'SINGLE_PROP' and t.id in (rig, rig.data):
                    y = bone_of(t.data_path)
                    if y in nameset:
                        # a custom property read ['x'] at the end of the path, or a transform channel read
                        kind = "driver_prop" if t.data_path.rstrip().endswith('"]') and '"][' in t.data_path else "driver_bone"
                        edges.append((owner, y, kind))
                elif v.type in ('TRANSFORMS', 'ROTATION_DIFF', 'LOC_DIFF') and t.id is rig and t.bone_target in nameset:
                    edges.append((owner, t.bone_target, "driver_bone"))


def longest(weight_of, leaf_props=True, use_kinds=None):
    """weighted longest path from each node down its dependencies. SCCs contracted (weight inside = 0)."""
    adj = defaultdict(list)
    nodes = set(nameset)
    for x, y, k in edges:
        if use_kinds is not None and k not in use_kinds:
            continue
        w = weight_of(k)
        if w is None:
            continue
        if k == "driver_prop" and leaf_props:
            leaf = y + "@prop"
            nodes.add(leaf)
            adj[x].append((leaf, w, k))
        else:
            adj[x].append((y, w, k))
    # Tarjan (recursive is fine at these sizes, raise limit)
    sys.setrecursionlimit(100000)
    index, low, on, st, comp = {}, {}, set(), [], {}
    cnt = [0]
    comps = []

    def sc(v):
        index[v] = low[v] = cnt[0]; cnt[0] += 1; st.append(v); on.add(v)
        for w, _, _ in adj.get(v, ()):
            if w not in index:
                sc(w); low[v] = min(low[v], low[w])
            elif w in on:
                low[v] = min(low[v], index[w])
        if low[v] == index[v]:
            c = []
            while True:
                w = st.pop(); on.discard(w); c.append(w)
                if w == v:
                    break
            comps.append(c)
    for n in sorted(nodes):
        if n not in index:
            sc(n)
    for i, c in enumerate(comps):
        for n in c:
            comp[n] = i
    best = {}
    nxt = {}
    for i, c in enumerate(comps):  # dependencies first
        b, bn = 0, None
        for n in c:
            for w, wt, k in adj.get(n, ()):
                j = comp[w]
                if j == i:
                    continue
                cand = best[j] + wt
                if cand > b:
                    b, bn = cand, (n, w, k, j)
        best[i] = b
        nxt[i] = bn
    per = {}
    for d in deform:
        i = comp[d]
        path = [d]
        cur = i
        while nxt.get(cur):
            n, w, k, j = nxt[cur]
            path.append("-%s-> %s" % (k, w))
            cur = j
        per[d] = (best[i], path)
    vals = [v[0] for v in per.values()]
    top = max(per, key=lambda n: per[n][0])
    return {"max": max(vals), "median": statistics.median(vals), "example_deform": top,
            "example_path": per[top][1], "cycles": [sorted(c)[:6] for c in comps if len(c) > 1]}


res = {"armature": ARM, "bones": len(names), "deform": len(deform),
       "edge_counts": {k: sum(1 for e in edges if e[2] == k) for k in
                       ("parent", "constraint", "ik_chain", "driver_bone", "driver_prop")}}
NP = {"constraint", "driver_bone", "driver_prop"}
res["A_parents_dropped_edges"] = longest(lambda k: 1, leaf_props=False, use_kinds=NP)
res["B_parents_free_hops"] = longest(lambda k: 0 if k == "parent" else 1)
res["B0_parents_free_no_ik_chain"] = longest(lambda k: 0 if k == "parent" else 1,
                                             use_kinds={"parent"} | NP)
res["C_eval_order_bones_edges"] = longest(lambda k: 1, use_kinds={"parent"} | NP)
res["C_ik_eval_order_bones_edges_with_ik_chain"] = longest(lambda k: 1)

# ---- D: Blender's own depsgraph -------------------------------------------------------------
dg = bpy.context.evaluated_depsgraph_get()
dg.debug_relations_graphviz(filepath=DOT)
node_info = {}
stack = []  # labels of open clusters
pending_cluster = False
node_re = re.compile(r'^"(\d+)" \[.*?label="([^"]*)"')
edge_re = re.compile(r'^"(\d+)" -> "(\d+)"')
dedges = []
with open(DOT, encoding="utf-8", errors="replace") as f:
    for line in f:
        line = line.rstrip("\n")
        if line.startswith("subgraph cluster_"):
            stack.append(None)
            pending_cluster = True
            continue
        if pending_cluster and line.startswith("graph ["):
            m = re.search(r'label="([^"]*)"', line)
            stack[-1] = m.group(1) if m else ""
            pending_cluster = False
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
            node_info[m.group(1)] = (list(stack), m.group(2))

rig_ids = {"ID_REF : OB" + rig.name, "ID_REF : AR" + rig.data.name}


def owner_of(stk):
    idl = next((s for s in stk if s and s.startswith("ID_REF : ")), "")
    idname = idl.split(" (orig:")[0].rstrip()
    comp = stk[-1] if stk else ""
    return idname, comp


ops = {}
for nid, (stk, lab) in node_info.items():
    idname, comp = owner_of(stk)
    if idname in rig_ids:
        opname = lab.split("(")[0]
        m = re.match(r"\[Bone Component\] '(.*)' :", comp)
        ops[nid] = (opname, m.group(1) if m else None, lab)
CD = {"BONE_CONSTRAINTS", "POSE_IK_SOLVER", "POSE_SPLINE_IK_SOLVER", "DRIVER"}
EV = CD | {"BONE_POSE_PARENT", "BONE_SEGMENTS"}
dadj = defaultdict(list)  # dependent -> dependencies
for a, b in dedges:
    if a in ops and b in ops:
        dadj[b].append(a)


def dlongest(counted):
    sys.setrecursionlimit(100000)
    memo, onp = {}, set()
    cyc = [0]

    def f(n):
        if n in memo:
            return memo[n]
        if n in onp:
            cyc[0] += 1
            return (0, [])
        onp.add(n)
        best = (0, [])
        for p in dadj.get(n, ()):
            r = f(p)
            if r[0] > best[0]:
                best = r
        onp.discard(n)
        w = 1 if ops[n][0] in counted else 0
        out = (best[0] + w, (best[1] + [ops[n][2] + (" @" + ops[n][1] if ops[n][1] else "")]) if w else best[1])
        memo[n] = out
        return out
    per = {}
    for nid, (opn, bone, lab) in ops.items():
        if opn == "BONE_DONE" and bone in deform:
            per[bone] = f(nid)
    vals = [v[0] for v in per.values()]
    top = max(per, key=lambda k: per[k][0])
    return {"max": max(vals), "median": statistics.median(vals), "example_deform": top,
            "example_chain": per[top][1][-40:], "cycle_hits": cyc[0]}


res["D_depsgraph"] = {"ops_in_rig": len(ops),
                      "op_counts": dict(sorted(
                          {k: sum(1 for o in ops.values() if o[0] == k) for k in set(o[0] for o in ops.values())}.items())),
                      "D_cd_constraint_ik_driver_ops": dlongest(CD),
                      "D_ops_bone_eval_ops": dlongest(EV)}
json.dump(res, open(OUT, "w"), indent=1)
print("DEPTH", ARM, {k: (v["max"], v["median"]) for k, v in res.items() if isinstance(v, dict) and "max" in v},
      "D", res["D_depsgraph"]["D_cd_constraint_ik_driver_ops"]["max"], res["D_depsgraph"]["D_ops_bone_eval_ops"]["max"])
