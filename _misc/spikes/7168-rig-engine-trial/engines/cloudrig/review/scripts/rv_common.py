"""Reviewer's shared helpers (CloudRig review). Own code, no harness import."""
import bpy, sys, json, math, re, os, time
from mathutils import Vector, Matrix

REVIEW = "<work>/engines/cloudrig/review"


def args():
    return sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []


def enable_addon():
    import addon_utils
    addon_utils.enable("bl_ext.user_default.cloudrig", default_set=True, persistent=False)
    return "bl_ext.user_default.cloudrig" in bpy.context.preferences.addons


def rna_dump(ptr, depth=0, only_nondefault=True):
    """Dump an RNA pointer property group to a dict (non-default values only)."""
    out = {}
    if ptr is None or depth > 4:
        return out
    for p in ptr.bl_rna.properties:
        k = p.identifier
        if k in ("rna_type", "name") and depth > 0 and k == "rna_type":
            continue
        if k == "rna_type":
            continue
        try:
            v = getattr(ptr, k)
        except Exception:
            continue
        if p.type == 'POINTER':
            if p.fixed_type and issubclass(type(v), bpy.types.PropertyGroup) if v is not None else False:
                d = rna_dump(v, depth + 1, only_nondefault)
                if d:
                    out[k] = d
            elif v is not None and hasattr(v, "name"):
                out[k] = "ID:" + v.name
            continue
        if p.type == 'COLLECTION':
            items = []
            for it in v:
                items.append(rna_dump(it, depth + 1, False))
            if items:
                out[k] = items
            continue
        try:
            if getattr(p, "is_array", False) and p.array_length > 0:
                val = list(v)
                dflt = list(p.default_array)
            else:
                val = v
                dflt = p.default
        except Exception:
            val, dflt = v, None
        if (not only_nondefault) or val != dflt:
            if isinstance(val, float):
                val = round(val, 5)
            out[k] = val
    return out


def deform_names(R):
    return [b.name for b in R.data.bones if b.use_deform]


def world_mats(R, names):
    mw = R.matrix_world
    return {n: (mw @ R.pose.bones[n].matrix).copy() for n in names}


def cmp_mats(a, b):
    t = r = 0.0
    for n in a:
        if n not in b:
            continue
        A, B = a[n], b[n]
        t = max(t, (A.translation - B.translation).length * 1000.0)
        qa = A.to_quaternion(); qb = B.to_quaternion()
        d = qa.rotation_difference(qb).angle
        r = max(r, math.degrees(min(d, 2 * math.pi - d)))
    return round(t, 4), round(r, 4)


def all_drivers(R):
    out = []
    for idb in (R, R.data):
        if idb.animation_data:
            out += [(idb, fc) for fc in idb.animation_data.drivers]
    return out


BONE_RE = re.compile(r'pose\.bones\["([^"]+)"\]')
BONE_RE2 = re.compile(r'bones\["([^"]+)"\]')


def owner_bone(path):
    m = BONE_RE.match(path) or BONE_RE2.match(path)
    return m.group(1) if m else None


def var_reads(R, var):
    """Return list of (kind, bone) a driver variable reads. kind: 'bone' (transform) or 'prop' (custom property)."""
    out = []
    for t in var.targets[: (2 if var.type in ('LOC_DIFF', 'ROTATION_DIFF') else 1)]:
        if var.type in ('TRANSFORMS', 'LOC_DIFF', 'ROTATION_DIFF'):
            if t.id == R and t.bone_target:
                out.append(("bone", t.bone_target))
            elif t.id is not None and t.id != R:
                out.append(("ext", t.id.name))
        elif var.type in ('SINGLE_PROP', 'CONTEXT_PROP'):
            p = t.data_path or ""
            m = BONE_RE.match(p) or BONE_RE2.match(p)
            if m:
                rest = p[m.end():]
                if rest.startswith('["'):
                    out.append(("prop", m.group(1) + rest))
                else:
                    out.append(("bone", m.group(1)))
            elif p:
                out.append(("prop", p))
    return out


def dep_graph(R, handles_as_hop=False):
    """Bone dependency graph. edges[b] = list of (dep, weight, kind). parent weight 0, constraint/driver/IK 1.
    property reads go to a leaf node 'PROP:<path>' with weight 1."""
    pb = R.pose.bones
    E = {b.name: [] for b in R.data.bones}
    for b in R.data.bones:
        if b.parent:
            E[b.name].append((b.parent.name, 0, "parent"))
        for h, nm in ((b.bbone_custom_handle_start, "handle_start"), (b.bbone_custom_handle_end, "handle_end")):
            if h is not None and b.bbone_segments > 1:
                E[b.name].append((h.name, 1 if handles_as_hop else 0, nm))
    for p in pb:
        for c in p.constraints:
            if c.mute or (hasattr(c, "enabled") and not c.enabled):
                continue
            tg = []
            if c.type == 'ARMATURE':
                for t in c.targets:
                    if t.target == R and t.subtarget:
                        tg.append(t.subtarget)
            else:
                if getattr(c, "target", None) == R and getattr(c, "subtarget", ""):
                    tg.append(c.subtarget)
                if c.type == 'IK' and getattr(c, "pole_target", None) == R and c.pole_subtarget:
                    tg.append(c.pole_subtarget)
            for t in tg:
                if t in E:
                    E[p.name].append((t, 1, "con:%s:%s" % (c.type, c.name)))
            if c.type == 'IK' and tg:
                n = c.chain_count or 999
                x = p.parent
                k = 1
                while x is not None and k < n:
                    for t in tg:
                        E[x.name].append((t, 1, "ikchain:" + p.name))
                    x = x.parent
                    k += 1
    for idb, fc in all_drivers(R):
        ob = owner_bone(fc.data_path)
        if ob is None or ob not in E:
            continue
        for v in fc.driver.variables:
            for kind, x in var_reads(R, v):
                if kind == "bone" and x in E and x != ob:
                    E[ob].append((x, 1, "drv:%s[%d]" % (fc.data_path.split('.')[-1], fc.array_index)))
                elif kind == "prop":
                    leaf = "PROP:" + x
                    E.setdefault(leaf, [])
                    E[ob].append((leaf, 1, "drvprop:%s" % fc.data_path.split('.')[-1]))
    return E


def longest(E, start):
    """Longest weighted path from start through E (DAG; cycles reported). returns (hops, path, cycle_flag)."""
    memo = {}
    onstack = set()
    cyc = [False]

    def go(n):
        if n in memo:
            return memo[n]
        if n in onstack:
            cyc[0] = True
            return (0, [n])
        onstack.add(n)
        best = (0, [n])
        for d, w, k in E.get(n, []):
            h, p = go(d)
            if h + w > best[0] or (h + w == best[0] and len(p) + 1 > len(best[1])):
                best = (h + w, [n, "-%s->" % k] + p)
        onstack.discard(n)
        memo[n] = best
        return best
    h, p = go(start)
    return h, p, cyc[0]


def depth_report(R, handles_as_hop=False):
    E = dep_graph(R, handles_as_hop)
    res = {}
    cyc = False
    for n in deform_names(R):
        h, p, c = longest(E, n)
        cyc |= c
        res[n] = (h, p)
    hs = sorted(v[0] for v in res.values())
    med = (hs[len(hs) // 2] + hs[(len(hs) - 1) // 2]) / 2 if hs else 0
    deepest = max(res, key=lambda k: res[k][0]) if res else None
    return {"max": hs[-1] if hs else 0, "median": med, "over4": sum(1 for x in hs if x > 4), "n_deform": len(hs),
            "hist": {str(k): hs.count(k) for k in sorted(set(hs))}, "cycles": cyc,
            "deepest": deepest, "deepest_path": res[deepest][1] if deepest else None}


def size_report(R):
    drv = all_drivers(R)
    nprop = ntrans = 0
    groups = {}
    for idb, fc in drv:
        reads = [k for v in fc.driver.variables for k, _ in var_reads(R, v)]
        if "bone" in reads:
            ntrans += 1
        else:
            nprop += 1
        key = fc.data_path.split('.')[-1].split('[')[0]
        if 'constraints[' in fc.data_path:
            key = "constraint." + key
        groups[key] = groups.get(key, 0) + 1
    cons = {}
    for p in R.pose.bones:
        for c in p.constraints:
            cons[c.type] = cons.get(c.type, 0) + 1
    return {"bones": len(R.data.bones), "deform": sum(b.use_deform for b in R.data.bones),
            "bendy_deform": sum(1 for b in R.data.bones if b.use_deform and b.bbone_segments > 1),
            "constraints": sum(cons.values()), "constraint_types": dict(sorted(cons.items(), key=lambda x: -x[1])),
            "drivers": len(drv), "drivers_reading_bone_transform": ntrans, "drivers_reading_props_only": nprop,
            "driver_targets": dict(sorted(groups.items(), key=lambda x: -x[1])),
            "python_expr": sum(1 for _, fc in drv if fc.driver.type == 'SCRIPTED' and not fc.driver.is_simple_expression),
            "texts": [t.name for t in bpy.data.texts]}


def press_generate(meta):
    vl = bpy.context.view_layer
    if bpy.context.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    for o in vl.objects:
        o.select_set(False)
    meta.hide_viewport = False
    meta.hide_set(False)
    vl.objects.active = meta
    meta.select_set(True)
    t = time.perf_counter()
    r = bpy.ops.pose.cloudrig_generate()
    ms = (time.perf_counter() - t) * 1000.0
    if bpy.context.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    return r, ms


def logs(meta):
    out = []
    for l in meta.cloudrig.generator.logs:
        out.append({"name": l.name, "short": l.description_short, "desc": l.description, "base": l.base_bone_name,
                    "trouble": l.trouble_bone, "note": l.note, "icon": l.icon})
    return out


def find_meta(prefix="CMETA"):
    return next(o for o in bpy.data.objects if o.type == 'ARMATURE' and o.name.startswith(prefix))


def find_rig(prefix="CLOUD RIG"):
    return next(o for o in bpy.data.objects if o.type == 'ARMATURE' and o.name.startswith(prefix))


def dump(obj, path):
    with open(path, "w") as f:
        json.dump(obj, f, indent=1, default=str)
