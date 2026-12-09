"""Reviewer's own depth count (definition B of the harness review): parent links free; each constraint target / pole
target = 1 hop; an IK constraint makes every bone of its chain depend on target and pole (1 hop); a driver on a bone
= 1 hop to each bone its variables read (a custom-property read is a leaf: 1 hop, path ends). Also writes a structure
dump.  usage: depth.py <out.json> [--noshape]"""
import bpy, re, json, sys, os, statistics
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rv import *

A = args(); out = A[0]; noshape = "--noshape" in A
rig = rig_obj(); pb = rig.pose.bones
edges = {b.name: [] for b in pb}          # bone -> [(target, weight, label)]
for b in pb:
    if b.parent:
        edges[b.name].append((b.parent.name, 0, "parent"))
    for c in b.constraints:
        if c.mute:
            continue
        for at, ot in (("subtarget", "target"), ("pole_subtarget", "pole_target")):
            if getattr(c, at, "") and getattr(c, ot, None) == rig:
                edges[b.name].append((getattr(c, at), 1, f"{c.type}:{c.name}"))
        if c.type == "IK" and c.subtarget:
            cur = b.parent; n = c.chain_count or 999; i = 1
            while cur and i < n:
                edges[cur.name].append((c.subtarget, 1, f"IK-chain({b.name})"))
                if c.pole_subtarget:
                    edges[cur.name].append((c.pole_subtarget, 1, f"IK-chain-pole({b.name})"))
                cur = cur.parent; i += 1
drv_info = []
if rig.animation_data:
    for fc in rig.animation_data.drivers:
        m = re.match(r'pose\.bones\["([^"]+)"\]\.?(.*)', fc.data_path)
        if not m:
            continue
        owner, prop = m.group(1), m.group(2)
        shape = prop.startswith("custom_shape")
        drv_info.append({"owner": owner, "prop": prop, "expr": fc.driver.expression, "type": fc.driver.type,
                         "vars": [(v.type, [(t.data_path, t.bone_target) for t in v.targets]) for v in fc.driver.variables]})
        if noshape and shape:
            continue
        for v in fc.driver.variables:
            for t in v.targets:
                if t.id != rig:
                    continue
                if v.type == "SINGLE_PROP":
                    mm = re.match(r'pose\.bones\["([^"]+)"\](.*)', t.data_path or "")
                    if mm:
                        leaf = mm.group(2).startswith('["')   # custom property: leaf
                        edges[owner].append(("PROP:" + mm.group(1) + mm.group(2) if leaf else mm.group(1), 1, "driver:" + prop))
                elif t.bone_target:
                    edges[owner].append((t.bone_target, 1, "driver:" + prop))

memo = {}
def longest(n, stack=()):
    if n.startswith("PROP:"):
        return 0, [n]
    if n in memo:
        return memo[n]
    if n in stack:
        raise RuntimeError("cycle " + n)
    best = (0, [n])
    for t, w, lab in edges.get(n, []):
        d, p = longest(t, stack + (n,))
        if d + w > best[0] or (d + w == best[0] and len(p) + 1 > len(best[1])):
            best = (d + w, [n, f"-{lab}->"] + p)
    memo[n] = best
    return best

D = deform(rig)
per = {n: longest(n) for n in D}
hops = [per[n][0] for n in D]
hist = {}
for h in hops:
    hist[h] = hist.get(h, 0) + 1
deepest = max(D, key=lambda n: per[n][0])
res = {"file": bpy.data.filepath, "noshape": noshape, "bones": len(pb), "deform": len(D),
       "constraints": sum(len(b.constraints) for b in pb), "drivers": len(drv_info),
       "drivers_shape": sum(1 for d in drv_info if d["prop"].startswith("custom_shape")),
       "hops_max": max(hops), "hops_median": statistics.median(hops), "hist": dict(sorted(hist.items())),
       "over4": sum(1 for h in hops if h > 4),
       "per_deform": {n: per[n][0] for n in D}, "deepest": deepest, "path": per[deepest][1],
       "paths_over4": {n: per[n][1] for n in D if per[n][0] > 4}}
if "--struct" in A:
    res["struct"] = {b.name: {"parent": b.parent.name if b.parent else None, "deform": b.bone.use_deform,
                              "coll": [c.name for c in b.bone.collections], "rot": b.rotation_mode,
                              "inherit_rot": b.bone.use_inherit_rotation, "connect": b.bone.use_connect,
                              "cons": [(c.type, c.name, getattr(c, "subtarget", ""), round(c.influence, 3),
                                        getattr(c, "owner_space", ""), getattr(c, "target_space", "")) for c in b.constraints]}
                     for b in pb}
    res["drivers_list"] = drv_info
dump(res, out)
print("DEPTH", res["bones"], res["deform"], res["hops_max"], res["hops_median"], res["hist"], " -> ".join(map(str, res["path"])))
