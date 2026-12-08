# add-on registered: does each driver respond when its group property is changed through the registered property (not the raw path)?
import bpy, json, re, collections, sys
rig = bpy.data.objects["RC RIG BIPED Light"]; g = rig.RGC_Armature_GrupsProps[0]
def ev(): bpy.context.view_layer.update(); return rig.evaluated_get(bpy.context.evaluated_depsgraph_get())
def read(path):
    try: return rig.path_resolve(path) if False else ev().path_resolve(path)
    except Exception: return None
def num(x):
    try: return float(x)
    except Exception:
        try: return [float(i) for i in x]
        except Exception: return None
res = collections.Counter(); detail = []
for fc in list(rig.animation_data.drivers):
    d = fc.driver; keys = []
    for v in d.variables:
        for t in v.targets:
            m = re.match(r"RGC_Armature_GrupsProps\[0\]\.(\w+)$", t.data_path or "")
            if m: keys.append(m.group(1))
    path = fc.data_path
    base = read(path)
    if base is None: res["driven_property_missing"] += 1; detail.append((path, "missing")); continue
    if not keys: res["no_group_variable"] += 1; detail.append((path, "no group var", [v.name + ":" + str(v.targets[0].data_path) for v in d.variables])); continue
    responded = False
    for k in set(keys):
        old = getattr(g, k); prop = g.bl_rna.properties[k]
        cands = [True, False] if prop.type == 'BOOLEAN' else [0, 1, 2, 3, 4, 5, 0.5] if prop.type in ('INT', 'FLOAT') else []
        if prop.type == 'ENUM': cands = [e.identifier for e in prop.enum_items]
        for c in cands:
            try: setattr(g, k, c)
            except Exception: continue
            rig.update_tag(); b2 = read(path)
            if num(b2) != num(base): responded = True; break
        setattr(g, k, old); rig.update_tag()
        if responded: break
    res["responds_to_registered_property" if responded else "no_response_to_any_value"] += 1
    if not responded: detail.append((path, "no response", keys, d.expression))
print(dict(res))
json.dump({"counts": dict(res), "not_responding": detail[:60]}, open(sys.argv[sys.argv.index("--") + 1], "w"), indent=1, default=str)
