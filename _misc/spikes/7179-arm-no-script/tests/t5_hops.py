"""T5: constraint/driver hops (reviewer rule, copied from the engine trial review and adapted: output path argument only).

  <program> -b -Y --factory-startup <file> --python t5_hops.py -- <out.json> [armature name]

Definition (the harness_v2 rule "parents free"):
  bone x depends on bone y with weight
    0  if y is x's parent
    1  if a constraint on x targets y (any target slot incl. Armature target lists, pole, custom space)
    1  if x is in an IK chain (owner and chain_count-1 parents) whose IK targets / poles y
    1  if a driver on x (on its constraints, its channels or its B-Bone data) reads a transform of y
    1  to a leaf if a driver on x reads a custom property (a property is set by hand)
  hops(x) = longest weighted path starting at x. Reported per deform bone: max, median, count over 4, worst path.
Also reported: the same with B-Bone custom handles counted as 1 (variant "handles"), and an independent
cross-check: the longest chain of constraint-stack / IK / driver operations in Blender's own depsgraph is NOT
computed here (see review_method/scripts/depth_probe.py); this file only does the graph definition.
"""
import bpy, sys, json, re, statistics

argv = sys.argv[sys.argv.index("--") + 1:]
OUT = argv[0]
rig = bpy.data.objects[argv[1]] if len(argv) > 1 else [o for o in bpy.data.objects if o.type == 'ARMATURE' and
                                                       not o.name.startswith("META")][0]
pb = rig.pose.bones
BONE = re.compile(r'bones\["((?:[^"\\]|\\.)*)"\]')


def chain(p, n):
    out = []
    q = p
    while q is not None and (n == 0 or len(out) < n):
        out.append(q.name)
        q = q.parent
    return out


def build(handles):
    E = {p.name: [] for p in pb}          # x -> [(y, w, kind)]
    for p in pb:
        if p.parent:
            E[p.name].append((p.parent.name, 0, "parent"))
        for c in p.constraints:
            # muted constraints are counted: rigs mute/unmute them with drivers as a mode switch (Rigify's pole IK)
            tg = []
            if hasattr(c, "targets") and c.type == 'ARMATURE':
                tg += [(t.target, t.subtarget) for t in c.targets]
            if hasattr(c, "target") and getattr(c, "target", None) is not None:
                tg.append((c.target, getattr(c, "subtarget", "")))
            if getattr(c, "pole_target", None) is not None:
                tg.append((c.pole_target, c.pole_subtarget))
            if getattr(c, "space_object", None) is not None and getattr(c, "space_subtarget", ""):
                tg.append((c.space_object, c.space_subtarget))
            owners = [p.name]
            if c.type == 'IK':
                owners = chain(p, c.chain_count)
            for ob, sub in tg:
                if ob == rig and sub in pb:
                    for o in owners:
                        E[o].append((sub, 1, "%s:%s" % (c.type, c.name) + ("(chain)" if o != p.name else "")))
        if handles:
            b = p.bone
            for attr, ty in (("bbone_custom_handle_start", "bbone_handle_type_start"),
                             ("bbone_custom_handle_end", "bbone_handle_type_end")):
                h = getattr(b, attr)
                if b.bbone_segments > 1 and h is not None and getattr(b, ty) != 'AUTO':
                    E[p.name].append((h.name, 1, "bbone_handle"))
    nd = 0
    for ad in (rig.animation_data, rig.data.animation_data):
        if not ad:
            continue
        for fc in ad.drivers:
            m = BONE.search(fc.data_path)
            if not m or m.group(1) not in pb:
                continue
            x = m.group(1)
            nd += 1
            for v in fc.driver.variables:
                for t in v.targets:
                    if v.type == 'SINGLE_PROP':
                        mm = BONE.search(t.data_path or "")
                        if t.id == rig and mm and mm.group(1) in pb:
                            if '"]["' in t.data_path or t.data_path.rstrip().endswith('"]') and t.data_path.count('[') > 1:
                                E[x].append(("PROP:" + t.data_path, 1, "driver_prop"))
                            else:
                                E[x].append((mm.group(1), 1, "driver_transform"))
                        else:
                            E[x].append(("PROP:" + str(t.data_path), 1, "driver_other"))
                    else:
                        if t.id == rig and t.bone_target in pb:
                            E[x].append((t.bone_target, 1, "driver_" + v.type))
    return E, nd


def longest(E):
    memo, onstack = {}, set()
    cyc = []

    def f(x):
        if x.startswith("PROP:"):
            return 0, [x]
        if x in memo:
            return memo[x]
        if x in onstack:
            cyc.append(x)
            return 0, [x + "(cycle)"]
        onstack.add(x)
        best = (0, [x])
        for y, w, k in E.get(x, []):
            d, path = f(y)
            if d + w > best[0]:
                best = (d + w, [x, "-%s(%d)->" % (k, w)] + path)
        onstack.discard(x)
        memo[x] = best
        return best
    return f, cyc


res = {"armature": rig.name, "bones": len(pb), "deform": sum(1 for b in rig.data.bones if b.use_deform),
       "constraints": sum(len(p.constraints) for p in pb)}
for variant, handles in (("parents_free", False), ("parents_free_bbone_handles_count", True)):
    E, nd = build(handles)
    f, cyc = longest(E)
    per = {}
    for b in rig.data.bones:
        if b.use_deform:
            per[b.name] = f(b.name)
    vals = [v[0] for v in per.values()]
    worst = max(per.items(), key=lambda kv: kv[1][0])
    allb = max((f(p.name)[0], p.name) for p in pb)
    res[variant] = {"max": max(vals), "median": statistics.median(vals), "over4": sum(1 for v in vals if v > 4),
                    "deform_count": len(vals), "worst_bone": worst[0], "worst_path": " ".join(worst[1][1]),
                    "any_bone_max": allb, "per_deform": {k: v[0] for k, v in per.items()}, "cycles": cyc}
    res["drivers"] = nd
json.dump(res, open(OUT, "w"), indent=1)
print("HOPS", rig.name, res["bones"], res["deform"], res["constraints"], res["drivers"],
      res["parents_free"]["max"], res["parents_free"]["median"], res["parents_free"]["over4"],
      "| handles:", res["parents_free_bbone_handles_count"]["max"])
print("WORST", res["parents_free"]["worst_path"])
