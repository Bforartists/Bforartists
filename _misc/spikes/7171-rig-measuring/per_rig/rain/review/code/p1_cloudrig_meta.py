"""Live probe 1 (read only): the rig's own CloudRig metadata. rig.data dicts (ik_switches, fk_hinges, ik_parents...), rigify_layers names,
bone collections with visibility, hide drivers, and for each truth control and its _Parent twin: collections, shape, parent, children."""
import bpy, sys, json, re
sys.path.insert(0, "D:/bfa_spikes_work/7171-measure/per_rig/rain/code")
import rigload
info = rigload.open_rig("rain"); rig = rigload.find_armature(None)
OUT = "D:/bfa_spikes_work/7171-measure/per_rig/rain/review/out/"
def todict(v):
    try: return v.to_dict()
    except Exception:
        try: return v.to_list()
        except Exception: return v if isinstance(v, (int, float, str)) else str(v)
res = dict(open=info, rig=rig.name)
res["data_keys"] = {k: todict(rig.data[k]) for k in rig.data.keys()}
res["obj_keys"] = {k: str(todict(rig[k]))[:500] for k in rig.keys()}
res["collections"] = [dict(name=c.name, visible=c.is_visible, n=len(c.bones), parent=c.parent.name if c.parent else None) for c in rig.data.collections_all]
hd = []
for fc in rig.animation_data.drivers:
    if fc.data_path.endswith(".hide") or "hide" in fc.data_path:
        hd.append(dict(path=fc.data_path, expr=fc.driver.expression, vars=[(v.name, [(t.id.name if t.id else None, t.data_path, t.bone_target) for t in v.targets]) for v in fc.driver.variables]))
res["hide_drivers"] = hd
pb = rig.pose.bones
def bi(n):
    p = pb.get(n)
    if not p: return None
    b = p.bone
    return dict(colls=[(c.name, c.is_visible) for c in b.collections], hide=b.hide, shape=p.custom_shape.name if p.custom_shape else None,
                parent=b.parent.name if b.parent else None, children=[c.name for c in b.children][:12],
                cons=[(c.type, c.name, getattr(c, "subtarget", None) or [getattr(t, "subtarget", None) for t in getattr(c, "targets", [])], round(c.influence, 3)) for c in p.constraints],
                lock_rot=list(p.lock_rotation), lock_loc=list(p.lock_location), head=list(b.head_local), tail=list(b.tail_local))
names = ["MSTR-Pelvis", "MSTR-Pelvis_Parent", "MSTR-Hips", "ROOT", "ROOT_Child", "FK-Spine", "FK-Spine_Child", "FK-RibCage", "FK-Ribcage_Child", "FK-Chest", "FK-Chest_Child", "FK-Neck", "P-FK-Neck", "FK-Head", "P-FK-Head",
         "MSTR-Chest", "MSTR-Chest_Parent", "IK-CTR-Spine1", "IK-CTR-Spine2", "IK-Spine1", "IK-Spine2", "IK-Spine3", "STR-Spine1", "STR-Spine2", "STR-Spine3", "STR-Spine4", "STR-Spine5", "DEF-Spine1", "DEF-Spine2", "DEF-Spine3", "DEF-Pelvis"]
for s in "LR":
    names += [x + "." + s for x in ("MSTR-Clavicle", "FK-Upperarm", "FK-Upperarm_Parent", "HNG-Upperarm_Parent", "FK-Forearm", "FK-Hand", "IK-Hand", "IK-Hand_Parent", "IK-P-Hand_Parent", "FK-Thigh", "FK-Thigh_Parent", "HNG-Thigh", "Root_Leg", "FK-Shin", "FK-Foot", "FK-Toe", "IK-Foot", "MSTR-Foot", "MSTR-Foot_Parent", "MSTR-P-Foot_Parent", "STR-Forearm3", "DEF-Hand", "IK-Toe")]
res["bones"] = {n: bi(n) for n in names}
# every bone that has a twin "<name>_Parent"
tw = []
for p in pb:
    t = pb.get(p.name.replace(".L", "_Parent.L").replace(".R", "_Parent.R") if (p.name.endswith(".L") or p.name.endswith(".R")) else p.name + "_Parent")
    if t and t.name != p.name: tw.append((p.name, t.name, [c.name for c in p.bone.collections], [c.name for c in t.bone.collections]))
res["twins"] = tw
json.dump(res, open(OUT + "p1_cloudrig_meta.json", "w"), indent=1, default=str)
print("done", len(tw))
