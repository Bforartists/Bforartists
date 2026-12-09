"""Reviewer live probe (read only, file never saved). -- <rigkey>
Dumps: bone collections (is_visible, is_visible_effectively, is_visible_ancestors, parent, solo), per bone collections/hide/shape/deform,
every action with the bones it keys (legacy + layered API) and which action/slot the rig uses, IK constraints (owner, target, pole, chain, influence, driven?),
text blocks that look like rig UI scripts (name + whether they set collection visibility). -> review/results/probe_<rig>.json"""
import bpy, sys, os, json, re
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import rigload
key = rigload.args()[0]
info = rigload.open_rig(key)
rig = rigload.find_armature(rigload.RIGS[key].get("arm"))
arm = rig.data
out = dict(key=key, rig=rig.name, open=info)
def coll_dict(c):
    return dict(name=c.name, parent=c.parent.name if c.parent else None, is_visible=c.is_visible,
                is_visible_effectively=getattr(c, "is_visible_effectively", None), is_visible_ancestors=getattr(c, "is_visible_ancestors", None),
                is_solo=getattr(c, "is_solo", None), n_bones=len(c.bones))
out["collections"] = [coll_dict(c) for c in arm.collections_all]
out["any_solo"] = any(getattr(c, "is_solo", False) for c in arm.collections_all)
out["bones"] = {b.name: dict(colls=[c.name for c in b.collections], hide=b.hide, deform=b.use_deform, shape=rig.pose.bones[b.name].custom_shape is not None,
                             parent=b.parent.name if b.parent else None) for b in arm.bones}
RE = re.compile(r'pose\.bones\["((?:[^"\\]|\\.)*)"\]\.(location|rotation_euler|rotation_quaternion|rotation_axis_angle|scale)')
def fcurves(act):
    if hasattr(act, "fcurves") and len(getattr(act, "fcurves")): return list(act.fcurves)
    L = []
    for layer in getattr(act, "layers", []):
        for strip in layer.strips:
            for bag in getattr(strip, "channelbags", []): L += list(bag.fcurves)
    return L
acts = []
for a in bpy.data.actions:
    keyed = {}
    for fc in fcurves(a):
        m = RE.match(fc.data_path)
        if not m: continue
        n = m.group(1); kps = [kp.co[1] for kp in fc.keyframe_points]
        moving = (max(kps) - min(kps) > 1e-6) if kps else False
        e = keyed.setdefault(n, dict(channels=set(), moving=False)); e["channels"].add(m.group(2)); e["moving"] |= moving
    acts.append(dict(name=a.name, users=a.users, fake=a.use_fake_user, n_fcurves=len(fcurves(a)), slots=[s.identifier for s in getattr(a, "slots", [])],
                     keyed={n: dict(channels=sorted(v["channels"]), moving=v["moving"]) for n, v in keyed.items()}))
out["actions"] = acts
ad = rig.animation_data
out["rig_action"] = (ad.action.name if ad and ad.action else None)
out["nla"] = [(t.name, [s.action.name if s.action else None for s in t.strips]) for t in ad.nla_tracks] if ad else []
drv = set()
if ad:
    for fc in ad.drivers: drv.add(fc.data_path)
iks = []
for pb in rig.pose.bones:
    for c in pb.constraints:
        if c.type in ("IK", "SPLINE_IK"):
            path = 'pose.bones["%s"].constraints["%s"].influence' % (pb.name, c.name)
            iks.append(dict(owner=pb.name, name=c.name, type=c.type, target=c.target.name if getattr(c, "target", None) else None, subtarget=getattr(c, "subtarget", ""),
                            pole=getattr(c, "pole_subtarget", ""), chain=getattr(c, "chain_count", None), influence=c.influence, mute=c.mute, driven=path in drv,
                            use_tail=getattr(c, "use_tail", None), owner_deform=pb.bone.use_deform))
out["ik_constraints"] = iks
out["texts"] = [dict(name=t.name, lines=len(t.lines), sets_visibility=("is_visible" in t.as_string() or "layers" in t.as_string())) for t in bpy.data.texts]
R = "D:/bfa_spikes_work/7171-measure/per_rig/cartoon/review/results/"
json.dump(out, open(R + "probe_%s.json" % key, "w"), indent=1)
print("PROBE DONE", key, rig.name, "collections", len(out["collections"]), "actions", len(acts), "ik", len(iks))
