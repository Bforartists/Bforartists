import bpy, sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rigload
key = rigload.args()[0]
rigload.open_rig(key)
rig = rigload.find_armature(rigload.RIGS[key].get("arm"))
out = dict(rig=rig.name, matrix_world=[list(r) for r in rig.matrix_world], loc=list(rig.location), scale=list(rig.scale))
out["armatures"] = [(o.name, o.hide_viewport, o.hide_get() if o.name in bpy.context.view_layer.objects else None, list(o.location), [c.name for c in o.users_collection]) for o in bpy.data.objects if o.type == 'ARMATURE']
out["collections"] = [dict(name=c.name, vis=c.is_visible, vis_anc=c.is_visible_ancestors if hasattr(c, 'is_visible_ancestors') else None, nbones=len(c.bones), parent=c.parent.name if c.parent else None) for c in rig.data.collections_all]
out["actions"] = [(a.name, a.users) for a in bpy.data.actions]
out["anim"] = dict(obj=bool(rig.animation_data and rig.animation_data.action), obj_action=(rig.animation_data.action.name if rig.animation_data and rig.animation_data.action else None))
out["objprops"] = {k: str(rig[k])[:80] for k in rig.keys()}
out["armprops"] = {k: str(rig.data[k])[:80] for k in rig.data.keys()}
out["pose_position"] = rig.data.pose_position
out["rig_scale_pose"] = None
out["mesh"] = [(o.name, o.parent.name if o.parent else None, [m.type for m in o.modifiers], len(o.data.vertices), list(o.location)) for o in bpy.data.objects if o.type == 'MESH']
bones = []
for p in rig.pose.bones:
    b = p.bone
    bones.append(dict(name=p.name, parent=b.parent.name if b.parent else None, deform=b.use_deform, hide=b.hide, hide_select=b.hide_select,
                      colls=[c.name for c in b.collections], collvis=[c.is_visible for c in b.collections], shape=p.custom_shape.name if p.custom_shape else None,
                      lockr=list(p.lock_rotation), lockl=list(p.lock_location), locks=list(p.lock_scale), rmode=p.rotation_mode, connect=b.use_connect, inherit_rot=b.use_inherit_rotation, inherit_scale=b.inherit_scale,
                      head=[round(x, 4) for x in b.head_local], tail=[round(x, 4) for x in b.tail_local], roll_len=round(b.length, 4),
                      cons=[(c.type, c.name, round(c.influence, 3), getattr(c, 'subtarget', None), getattr(c, 'target', None) and c.target.name) for c in p.constraints],
                      props={k: (v if isinstance(v, (int, float, str)) else str(v)[:30]) for k, v in p.items() if k != '_RNA_UI'},
                      loc=[round(x, 4) for x in p.location], rotq=[round(x, 4) for x in p.rotation_quaternion], rote=[round(x, 4) for x in p.rotation_euler], sc=[round(x, 4) for x in p.scale]))
out["bones"] = bones
json.dump(out, open("D:/bfa_spikes_work/7171-measure/per_rig/bodymech/results/explore_%s.json" % key, "w"), indent=1, default=str)
print("done", len(bones))
