import bpy, sys, json, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rigload
info = rigload.open_rig("cartoon")
rig = rigload.find_armature(None)
out = dict(rig=rig.name, collections=[], bones={}, actions=[], objs=[], props={}, drivers=[])
for c in rig.data.collections_all:
    out["collections"].append(dict(name=c.name, visible=c.is_visible, visible_ancestors=c.is_visible_effectively, parent=c.parent.name if c.parent else None, n=len(c.bones), sel=getattr(c,"is_solo",None)))
for pb in rig.pose.bones:
    b = pb.bone
    cons = []
    for c in pb.constraints:
        d = dict(name=c.name, type=c.type, infl=c.influence, mute=c.mute)
        for a in ("target","subtarget","pole_target","pole_subtarget","chain_count","owner_space","target_space","use_stretch"):
            if hasattr(c, a):
                v = getattr(c, a)
                d[a] = v.name if hasattr(v, "name") else (v if isinstance(v,(int,float,str,bool,type(None))) else str(v))
        cons.append(d)
    out["bones"][pb.name] = dict(parent=b.parent.name if b.parent else None, deform=b.use_deform, hide=b.hide, hide_select=b.hide_select,
        collections=[c.name for c in b.collections], shape=pb.custom_shape.name if pb.custom_shape else None, rotmode=pb.rotation_mode,
        lock_rot=list(pb.lock_rotation), lock_loc=list(pb.lock_location), lock_scale=list(pb.lock_scale), lock_ik=[pb.lock_ik_x, pb.lock_ik_y, pb.lock_ik_z],
        constraints=cons, props={k: (pb[k] if isinstance(pb[k], (int,float,str)) else "?") for k in pb.keys() if not k.startswith("_")},
        color=b.color.palette, pcolor=pb.color.palette, connected=b.use_connect, head=list(b.head_local), tail=list(b.tail_local), length=b.length,
        ik_stretch=pb.ik_stretch, use_ik_limit=[pb.use_ik_limit_x,pb.use_ik_limit_y,pb.use_ik_limit_z])
for a in bpy.data.actions:
    fcs = []
    try:
        from_fc = list(a.fcurves)
    except Exception:
        from_fc = []
        for l in a.layers:
            for s in l.strips:
                for bag in getattr(s,"channelbags",[]): from_fc += list(bag.fcurves)
    out["actions"].append(dict(name=a.name, nfc=len(from_fc), bones=sorted({fc.data_path.split('"')[1] for fc in from_fc if fc.data_path.startswith("pose.bones")}), users=a.users))
out["anim_action"] = rig.animation_data.action.name if rig.animation_data and rig.animation_data.action else None
for o in bpy.data.objects:
    out["objs"].append(dict(name=o.name, type=o.type, parent=o.parent.name if o.parent else None, hide_vp=o.hide_viewport, hide_get=o.hide_get() if o.name in bpy.context.view_layer.objects else None, modifiers=[m.type for m in o.modifiers]))
out["props"] = {k: (rig[k] if isinstance(rig[k],(int,float,str)) else "?") for k in rig.keys()}
out["arm_props"] = {k: (rig.data[k] if isinstance(rig.data[k],(int,float,str)) else "?") for k in rig.data.keys()}
out["pose_position"] = rig.data.pose_position
out["mode"] = rig.mode
for fc in (rig.animation_data.drivers if rig.animation_data else []):
    out["drivers"].append(dict(path=fc.data_path, idx=fc.array_index, type=fc.driver.type, expr=fc.driver.expression, vars=[(v.name, v.type, [(t.id.name if t.id else None, t.data_path, t.bone_target, t.transform_type) for t in v.targets]) for v in fc.driver.variables]))
json.dump(out, open("D:/bfa_spikes_work/7171-measure/per_rig/cartoon/results/live_dump.json","w"), indent=1, default=str)
print("DUMPED", len(out["bones"]), "bones", len(out["drivers"]), "drivers")
