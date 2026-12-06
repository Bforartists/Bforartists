"""Review 3 (woodendoll): independent probe of inventory, drivers / IK-FK switch, feet, FK controllability, scale, pole targets.
Run: bforartists.exe -b --factory-startup --disable-autoexec --python rv3_probe.py -- <out.json>
Opens the working copy p2/work/woodendoll.blend through p2/rigio.py (nothing saved)."""
import bpy, sys, os, json, math
import numpy as np
from mathutils import Quaternion, Vector
HERE = os.path.dirname(os.path.abspath(__file__)); P2 = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, P2); sys.path.insert(0, os.path.dirname(P2))
import rigio
rigio.RIGS["woodendoll"] = dict(path=os.path.join(P2, "work", "woodendoll.blend"), kind="blend")
out = sys.argv[sys.argv.index("--") + 1]
R = {}
R["open"] = rigio.open_rig("woodendoll")
rig = rigio.find_armature(); pb = rig.pose.bones; bones = rig.data.bones; vl = bpy.context.view_layer
R["armatures"] = [o.name for o in bpy.data.objects if o.type == 'ARMATURE']
R["bones"] = len(bones); R["deform"] = sum(b.use_deform for b in bones)
ct = {}
for p in pb:
    for c in p.constraints: ct[c.type] = ct.get(c.type, 0) + 1
R["constraints_by_type"] = ct; R["constraints"] = sum(ct.values())
R["ik"] = [dict(bone=p.name, target=c.subtarget, pole=c.pole_subtarget, pole_exists=(c.pole_subtarget in bones) if c.pole_subtarget else None, chain=c.chain_count,
                infl=c.influence, mute=c.mute, use_tail=c.use_tail) for p in pb for c in p.constraints if c.type == 'IK']
R["limit_loc"] = [dict(bone=p.name, space=c.owner_space, x=(c.use_min_x, c.min_x, c.use_max_x, c.max_x), y=(c.use_min_y, c.min_y, c.use_max_y, c.max_y), z=(c.use_min_z, c.min_z, c.use_max_z, c.max_z))
                  for p in pb for c in p.constraints if c.type == 'LIMIT_LOCATION']
drv = []
for owner in (rig, rig.data):
    if not owner.animation_data: continue
    for f in owner.animation_data.drivers:
        d = f.driver
        drv.append(dict(owner=owner.name, path=f.data_path, type=d.type, expr=d.expression, valid=d.is_valid,
                        vars=[(v.name, v.type, [(t.bone_target, t.transform_type, t.transform_space) for t in v.targets]) for v in d.variables],
                        keys=[tuple(k.co) for k in f.keyframe_points], mods=[m.type for m in f.modifiers]))
R["drivers"] = drv
R["meshes"] = []
for o in bpy.data.objects:
    if o.type != 'MESH': continue
    R["meshes"].append(dict(name=o.name, verts=len(o.data.vertices), mods=[(m.type, getattr(m, "object", None) and m.object.name) for m in o.modifiers],
                            parent=o.parent.name if o.parent else None, parent_type=o.parent_type, parent_bone=o.parent_bone, visible=o.visible_get(), in_scene=o.name in bpy.context.scene.objects))
R["obj"] = dict(scale=tuple(rig.scale), loc=tuple(rig.location), rot=tuple(rig.rotation_euler), parent=rig.parent.name if rig.parent else None)
# file pose (before any reset)
fp = {}
for p in pb:
    if max(abs(x) for x in p.location) > 1e-6 or abs(p.rotation_quaternion[0] - 1) > 1e-6 or max(abs(x - 1) for x in p.scale) > 1e-6 or max(abs(x) for x in p.rotation_euler) > 1e-6:
        fp[p.name] = dict(loc=tuple(round(x, 4) for x in p.location), q=tuple(round(x, 4) for x in p.rotation_quaternion), mode=p.rotation_mode)
R["file_pose_nonrest"] = fp
def ev():
    rig.update_tag(); vl.update()
    return rig.evaluated_get(bpy.context.evaluated_depsgraph_get())
e = ev()
R["file_switch_values"] = {n: tuple(pb[n].location) for n in ("Bone", "Bone.008")}
R["file_ik_influence_evaluated"] = {"%s/%s" % (p.name, c.name): round(c.influence, 4) for p in e.pose.bones for c in p.constraints if c.type == 'IK'}
# reset to rest
for p in pb:
    p.location = (0, 0, 0); p.rotation_quaternion = (1, 0, 0, 0); p.rotation_euler = (0, 0, 0); p.scale = (1, 1, 1)
sw = {}
for x in (-1.0, -0.5, 0.0, 0.5, 1.0, 2.0):
    for n in ("Bone", "Bone.008"): pb[n].location = (x, 0, 0)
    e = ev()
    sw[str(x)] = dict(infl={"%s/%s" % (p.name, c.name): round(c.influence, 4) for p in e.pose.bones for c in p.constraints if c.type == 'IK'},
                      evaluated_switch_loc={n: tuple(round(v, 4) for v in e.pose.bones[n].location) for n in ("Bone", "Bone.008")},
                      evaluated_switch_matrix_x={n: round(e.pose.bones[n].matrix[0][3] - e.pose.bones[n].bone.matrix_local[0][3], 4) for n in ("Bone", "Bone.008")})
R["switch_sweep"] = sw
for n in ("Bone", "Bone.008"): pb[n].location = (0, 0, 0)
# world height at rest: joints and the evaluated character mesh
e = ev(); Mw = np.array(rig.matrix_world)
zs = [(Mw @ np.append(np.array(b.head_local), 1))[2] for b in bones] + [(Mw @ np.append(np.array(b.tail_local), 1))[2] for b in bones if b.use_deform]
R["deform_bones_world_z_range_m"] = (float(min(zs)), float(max(zs)))
dg = bpy.context.evaluated_depsgraph_get()
for o in bpy.data.objects:
    if o.type == 'MESH' and o.name == "Doll char":
        me = o.evaluated_get(dg).to_mesh(); M = np.array(o.matrix_world)
        a = np.zeros(len(me.vertices) * 3); me.vertices.foreach_get("co", a); a = a.reshape(-1, 3); w = (M[:3, :3] @ a.T).T + M[:3, 3]
        R["doll_char_world_bbox_m"] = dict(min=w.min(0).tolist(), max=w.max(0).tolist(), height=float(w[:, 2].max() - w[:, 2].min()))
        o.evaluated_get(dg).to_mesh_clear()
        # vertex groups that carry weight
        vg = {g.index: g.name for g in o.vertex_groups}; cnt = {}
        for v in o.data.vertices:
            for g in v.groups:
                if g.weight > 0.01: cnt[vg[g.group]] = cnt.get(vg[g.group], 0) + 1
        R["doll_char_weighted_groups"] = cnt
        R["doll_char_groups_not_deform_bones"] = [n for n in cnt if n not in bones or not bones[n].use_deform]

# FK controllability: from rest (switches at 0), rotate each control by 25 deg about its local X and Z; how much does its deform bone really turn?
def bone_world_rot(e, n):
    return np.array(e.pose.bones[n].matrix)[:3, :3]
CT = ["waist.001", "body", "chest", "neck", "Head", "shoulder.L", "arm.L", "forearm.L", "palm.L", "lap.L", "leg.L", "foot.L", "Toe.L",
      "shoulder.R.001", "arm.R.001", "forearm.R.001", "palm.R.001", "lap.R.001", "leg.R.001", "foot.R", "toe.R"]
def fk_test(tag):
    res = {}
    e0 = ev(); base = {n: bone_world_rot(e0, n) for n in CT}
    for n in CT:
        got = []
        for ax in (0, 2):
            q = [math.cos(math.radians(12.5)), 0, 0, 0]; q[1 + ax] = math.sin(math.radians(12.5))
            pb[n].rotation_quaternion = q; e1 = ev()
            Rd = bone_world_rot(e1, n) @ base[n].T
            ang = math.degrees(math.acos(max(-1, min(1, (np.trace(Rd) - 1) / 2))))
            got.append(round(ang, 2))
            pb[n].rotation_quaternion = (1, 0, 0, 0)
        res[n] = got
    ev(); return res
R["fk_turn_deg_of_25_switch0"] = fk_test("0")
for n in ("Bone", "Bone.008"): pb[n].location = (-1.0, 0, 0)
R["fk_turn_deg_of_25_switch_minus1"] = fk_test("-1")
for n in ("Bone", "Bone.008"): pb[n].location = (1.0, 0, 0)
R["fk_turn_deg_of_25_switch_plus1"] = fk_test("+1")
for n in ("Bone", "Bone.008"): pb[n].location = (0, 0, 0)
# feet through their own controls: move/rotate footcontrol.L, footroll.L; does foot.L turn / move?
e0 = ev(); f0 = np.array(e0.pose.bones["foot.L"].matrix); t0 = np.array(e0.pose.bones["Toe.L"].matrix)
fc = {}
for n in ("footcontrol.L", "footroll.L", "toeroll.L", "heelroll.L", "IKfoot.L", "Bone.013"):
    if n not in pb: continue
    q = [math.cos(math.radians(12.5)), math.sin(math.radians(12.5)), 0, 0]
    pb[n].rotation_quaternion = q; e1 = ev(); f1 = np.array(e1.pose.bones["foot.L"].matrix)
    Rd = f1[:3, :3] @ f0[:3, :3].T
    fc[n] = dict(foot_turn_deg=round(math.degrees(math.acos(max(-1, min(1, (np.trace(Rd) - 1) / 2)))), 2), foot_head_move=round(float(np.linalg.norm(f1[:3, 3] - f0[:3, 3])), 4))
    pb[n].rotation_quaternion = (1, 0, 0, 0)
R["feet_via_foot_controls_rotX25"] = fc
ev()
json.dump(R, open(out, "w"), indent=1, default=str)
print("PROBE done", out)
