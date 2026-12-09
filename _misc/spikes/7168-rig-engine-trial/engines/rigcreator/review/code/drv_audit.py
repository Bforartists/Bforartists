# Audit drivers of every armature object in the open file: driven path resolves? variable paths resolve?
# args: <out.json>
import bpy, sys, json, re
out_path = sys.argv[sys.argv.index("--") + 1:][0]
res = {"file": bpy.data.filepath, "group_registered": hasattr(bpy.types.Object, "RGC_Armature_GrupsProps"), "armatures": {}}
def stored_group(o):
    try:
        g = o["RGC_Armature_GrupsProps"]
        return {k: (v if isinstance(v, (int, float, str)) else str(v)) for k, v in g[0].items()}
    except Exception:
        return None
for o in bpy.data.objects:
    if o.type != 'ARMATURE': continue
    ad = o.animation_data; drv = list(ad.drivers) if ad else []
    r = {"bones": len(o.data.bones), "drivers": len(drv), "driven_missing": [], "var_unresolved": 0, "is_valid": 0}
    for fc in drv:
        try: o.path_resolve(fc.data_path)
        except Exception: r["driven_missing"].append(fc.data_path)
        if fc.is_valid: r["is_valid"] += 1
        bad = False
        for v in fc.driver.variables:
            for t in v.targets:
                if t.id is None: continue
                try: t.id.path_resolve(t.data_path)
                except Exception: bad = True
        r["var_unresolved"] += bad
    r["driven_missing_n"] = len(r["driven_missing"])
    # where do the named constraints really sit?
    pb = o.pose.bones; where = {}
    for p in r["driven_missing"]:
        m = re.match(r'pose\.bones\["([^"]+)"\]\.constraints\["([^"]+)"\]', p)
        if not m: continue
        b, c = m.groups()
        where[b + " / " + c] = {"bone_exists": b in pb, "bone_constraints": [x.name for x in pb[b].constraints] if b in pb else None,
                                "bones_with_that_constraint_name_and_similar_name": [x.name for x in pb if x.name.startswith(b.split(".")[0]) and c in x.constraints][:6]}
    r["missing_detail"] = where
    r["stored_group"] = stored_group(o)
    st = {}
    for bn in ("rot_arm_L.001", "rot_leg_L.001", "ik_arm_L.002", "ik_leg_L.002", "ROOT_POLEARM_L", "ROOT_POLELEG_L"):
        if bn in pb: st[bn] = [(c.name, c.type, round(c.influence, 3), getattr(c, "use_stretch", None)) for c in pb[bn].constraints]
    r["constraint_state"] = st
    res["armatures"][o.name] = r
res["collections"] = [c.name for c in bpy.data.collections][:40]
json.dump(res, open(out_path, "w"), indent=1)
for k, v in res["armatures"].items():
    print("ARM", k, v["bones"], "drivers", v["drivers"], "driven_missing", v["driven_missing_n"], "var_unresolved", v["var_unresolved"], "valid", v["is_valid"])
