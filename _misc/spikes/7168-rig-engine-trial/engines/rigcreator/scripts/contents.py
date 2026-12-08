import bpy, sys, json, collections, re
out = sys.argv[sys.argv.index("--") + 1]
rig = [o for o in bpy.data.objects if o.type == 'ARMATURE' and o.name.startswith("RC RIG")][0]
res = {"armature": rig.name}
colls = {c.name: [b.name for b in c.bones] for c in rig.data.collections_all}
res["bone_collections"] = {k: {"bones": len(v), "visible": rig.data.collections_all[k].is_visible} for k, v in colls.items()}
FACE = ("face", "eye", "mouth", "teeth", "tongue", "brow", "base_face")
def purpose(b):
    pb = rig.pose.bones[b.name]; n = b.name.lower()
    cols = [c.name.lower() for c in b.collections]
    face = any(any(f in c for f in FACE) for c in cols) or any(f in n for f in ("mouth", "eye", "brow", "cheek", "nose", "jaw", "tongue", "teeth", "medface", "lid")) or re.search(r"(^|[_.])ear([_.]|$)", n)
    if b.use_deform: kind = "deform"
    elif pb.custom_shape is not None: kind = "control"
    else: kind = "mechanism"
    return ("face " if face else "body ") + kind
cnt = collections.Counter(); ccnt = collections.Counter()
for b in rig.data.bones:
    p = purpose(b); cnt[p] += 1; ccnt[p] += len(rig.pose.bones[b.name].constraints)
res["bones_by_purpose"] = dict(cnt); res["constraints_by_purpose"] = dict(ccnt)
res["bendy_bones"] = sum(1 for b in rig.data.bones if b.bbone_segments > 1)
names = [b.name for b in rig.data.bones]
def has(p): return sum(1 for n in names if re.search(p, n))
res["named_counts"] = {"finger_deform": sum(1 for b in rig.data.bones if b.use_deform and re.search("finger|thumb|pinky|ring|index|middle", b.name.lower())),
                       "toe_bones": has("toe|feet"), "twist_like_def_UP_DOWN": sum(1 for b in rig.data.bones if b.use_deform and re.search("_UP_|_DOWN_", b.name)),
                       "stretch_to_constraints": sum(1 for pb in rig.pose.bones for c in pb.constraints if c.type == 'STRETCH_TO'), "ik_constraints": sum(1 for pb in rig.pose.bones for c in pb.constraints if c.type == 'IK'),
                       "armature_constraints": sum(1 for pb in rig.pose.bones for c in pb.constraints if c.type == 'ARMATURE')}
dr = collections.Counter()
if rig.animation_data:
    for fc in rig.animation_data.drivers:
        m = re.search(r'bones\["([^"]+)"\]', fc.data_path); n = m.group(1) if m else "?"
        b = rig.data.bones.get(n); k = "arm" if "arm" in n else "leg" if "leg" in n else "finger" if re.search("finger|thumb|pinky|ring|index|middle", n) else "face/other"
        what = re.search(r'\.([a-z_]+)(\[\d+\])?$', fc.data_path); dr[k + ":" + (re.sub(r'.*\.', '', fc.data_path.split('"]')[-1]).strip(".") or fc.data_path.split(".")[-1])[:30]] += 1
res["drivers_by_group_and_target"] = dict(dr)
mod = [(o.name, [(m.type, m.show_viewport) for m in o.modifiers], len(o.data.vertices)) for o in bpy.data.objects if o.type == 'MESH']
res["meshes"] = mod
json.dump(res, open(out, "w"), indent=1)
print(json.dumps({k: res[k] for k in ("bones_by_purpose", "constraints_by_purpose", "bendy_bones", "named_counts")}))
