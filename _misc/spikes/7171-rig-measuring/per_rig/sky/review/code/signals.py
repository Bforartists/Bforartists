"""Per rig: file version, the two hide flags, actions (keyed bones), selection sets, driver expressions. Read only, nothing saved.
usage (Blender): -- <rigkey>  -> review/results/signals_<key>.json"""
import bpy, sys, json
sys.path.insert(0, "D:/bfa_spikes_work/7171-measure/code")
import rigload
key = rigload.args()[0]
info = rigload.open_rig(key)
rig = rigload.find_armature(rigload.RIGS[key].get("arm"))
out = dict(key=key, rig=rig.name, open=info, file_version=list(bpy.data.version), app_version=bpy.app.version_string)
# hide flags. In this build: Bone.hide = BONE_HIDDEN_A ("not visible in Edit Mode"); PoseBone.hide = PCHAN_DRAW_HIDDEN (pose-mode hide, since file version 500.54)
rows = []
for pb in rig.pose.bones:
    b = pb.bone
    rows.append(dict(name=pb.name, bone_hide=bool(b.hide), posebone_hide=bool(pb.hide), coll_visible=(any(c.is_visible for c in b.collections) if len(b.collections) else True),
                     colls=[c.name for c in b.collections], shape=pb.custom_shape is not None, deform=b.use_deform))
out["bones"] = rows
out["n_bone_hide"] = sum(r["bone_hide"] for r in rows); out["n_posebone_hide"] = sum(r["posebone_hide"] for r in rows)
def fcs(a):
    if hasattr(a, "fcurves"):
        try: return list(a.fcurves)
        except Exception: pass
    r = []
    for l in getattr(a, "layers", []):
        for s in l.strips:
            for cb in getattr(s, "channelbags", []): r += list(cb.fcurves)
    return r
import re
RE = re.compile(r'^pose\.bones\["((?:[^"\\]|\\.)*)"\]')
acts = []
for a in bpy.data.actions:
    bones = sorted({RE.match(f.data_path).group(1) for f in fcs(a) if RE.match(f.data_path)})
    acts.append(dict(name=a.name, users=a.users, n_fcurves=len(fcs(a)), bones=bones, frame_range=list(a.frame_range)))
out["actions"] = acts
ad = rig.animation_data
out["assigned_action"] = ad.action.name if ad and ad.action else None
out["nla"] = [(t.name, [s.action.name if s.action else None for s in t.strips]) for t in ad.nla_tracks] if ad else []
ss = []
if "selection_sets" in rig.keys():
    for s in rig["selection_sets"]:
        try: ss.append(dict(name=s.get("name"), bones=[x.get("name") for x in s.get("bone_ids", [])]))
        except Exception as e: ss.append(repr(e))
out["selection_sets"] = ss
out["object_props"] = list(rig.keys())
dr = []
for owner in (rig, rig.data):
    if owner.animation_data:
        for f in owner.animation_data.drivers:
            d = f.driver
            dr.append(dict(path=f.data_path, type=d.type, expr=d.expression, simple=getattr(d, "is_simple_expression", None), valid=d.is_valid))
out["drivers"] = dr
out["n_drivers"] = len(dr); out["n_scripted_not_simple"] = sum(1 for x in dr if x["type"] == "SCRIPTED" and not x["simple"]); out["n_invalid"] = sum(1 for x in dr if not x["valid"])
json.dump(out, open("D:/bfa_spikes_work/7171-measure/per_rig/sky/review/results/signals_%s.json" % key, "w"), indent=1, default=repr)
print("SIGNALS", key, "version", out["file_version"], "bone.hide", out["n_bone_hide"], "posebone.hide", out["n_posebone_hide"], "actions", [(a["name"], len(a["bones"])) for a in acts], "selsets", [s["name"] if isinstance(s, dict) else s for s in ss], "drivers", len(dr), "scripted-not-simple", out["n_scripted_not_simple"], "invalid", out["n_invalid"])
