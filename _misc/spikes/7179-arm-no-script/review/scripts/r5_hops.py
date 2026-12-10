"""Review R5: own hop count, written from the rule text only (parent link 0; constraint target 1, incl. every Armature
target and the pole; IK: every bone of the chain depends on target and pole with 1; driver on a bone's channel or
constraint reading a bone transform 1; a driver reading a custom property 1 to a leaf).
  <program> -b -Y --factory-startup <file> --python r5_hops.py -- <out.json>
"""
import bpy, sys, json, re, statistics
OUT = sys.argv[sys.argv.index("--") + 1]
rig = [o for o in bpy.data.objects if o.type == 'ARMATURE'][0]
names = [b.name for b in rig.data.bones]
edges = {n: [] for n in names}
for p in rig.pose.bones:
    if p.parent:
        edges[p.name].append((p.parent.name, 0, "parent"))
    for c in p.constraints:
        subs = []
        if c.type == 'ARMATURE':
            subs = [t.subtarget for t in c.targets if t.target == rig]
        else:
            if getattr(c, "target", None) == rig and getattr(c, "subtarget", ""):
                subs.append(c.subtarget)
            if getattr(c, "pole_target", None) == rig and getattr(c, "pole_subtarget", ""):
                subs.append(c.pole_subtarget)
        owners = [p.name]
        if c.type == 'IK':
            q = p.parent
            while q is not None and len(owners) < (c.chain_count or 999):
                owners.append(q.name)
                q = q.parent
        for o in owners:
            for s in subs:
                edges[o].append((s, 1, c.type + ":" + c.name))
pat = re.compile(r'^pose\.bones\["([^"]+)"\]')
for fc in rig.animation_data.drivers if rig.animation_data else []:
    m = pat.match(fc.data_path)
    if not m:
        continue
    for v in fc.driver.variables:
        t = v.targets[0]
        mm = pat.match(t.data_path or "")
        if v.type == 'SINGLE_PROP' and mm and t.data_path[mm.end():].startswith('["'):
            edges[m.group(1)].append(("PROP " + t.data_path, 1, "driver reads property"))
        elif v.type == 'SINGLE_PROP' and mm:
            edges[m.group(1)].append((mm.group(1), 1, "driver reads transform"))
        elif v.type != 'SINGLE_PROP' and t.bone_target:
            edges[m.group(1)].append((t.bone_target, 1, "driver " + v.type))
memo = {}


def depth(n, seen=()):
    if n.startswith("PROP "):
        return 0, [n]
    if n in memo:
        return memo[n]
    assert n not in seen, "cycle at " + n
    best = (0, [n])
    for t, w, k in edges[n]:
        d, path = depth(t, seen + (n,))
        if d + w > best[0]:
            best = (d + w, [n, "(%s +%d)" % (k, w)] + path)
    memo[n] = best
    return best


per = {b.name: depth(b.name) for b in rig.data.bones if b.use_deform}
vals = [v[0] for v in per.values()]
worst = max(per, key=lambda k: per[k][0])
res = {"file": bpy.path.basename(bpy.data.filepath), "max": max(vals), "median": statistics.median(vals), "over_4": sum(v > 4 for v in vals),
       "deform": len(vals), "per_deform": {k: v[0] for k, v in per.items()}, "worst_path": " ".join(per[worst][1])}
json.dump(res, open(OUT, "w"), indent=1)
print("R5", res["file"], "max", res["max"], "median", res["median"], "over4", res["over_4"], res["per_deform"])
print("R5 worst", res["worst_path"])
