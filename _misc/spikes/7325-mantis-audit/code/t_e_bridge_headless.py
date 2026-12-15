# SPDX-License-Identifier: GPL-3.0-or-later
# E: the bridge without a window: the kit's build_part with the graph recipe on the light biped, then adjust-style rebuild, snap operators,
# description read-back. Everything the kit does after a drop, minus the mouse.
#   run.sh <core> t_e_bridge_headless.py -- <out.json> [save.blend]
import os, sys, json, time
W = os.environ.get("MANTIS_WORK", "" + os.environ.get("RIG_WORK", ".") + "/7325_mantis_audit")
sys.path.insert(0, os.path.join(W, "bridge"))
sys.path.insert(0, os.path.join(W, "code"))
sys.dont_write_bytecode = True
import bpy
from mathutils import Vector
import mantis_boot

argv = sys.argv[sys.argv.index("--") + 1:]
OUT = argv[0]
mantis_boot.enable(verbose=False)
bpy.ops.wm.open_mainfile(filepath=os.path.join(W, "blend", "src", "mesh__biped_light.blend"))
import bfa_rigging
from bfa_rigging import build as B, graphbuild, ops as KOPS, adjust as ADJ
if 'bforartists' in bpy.app.binary_path.lower():
    bfa_rigging.register()
else:          # the kit's tool-shelf panels need the Bforartists 'Rig' category; the drop and the operators are enough here
    from bfa_rigging import drop as _d
    _d.register(); KOPS.register()
R = {"core": bpy.app.version_string, "mode": os.environ.get("BRIDGE_MODE", "graph")}
body = bpy.data.objects["BIPED Light"]
ref = json.load(open(os.path.join(W, "blend", "src", "ref_light.json")))
J = {k: body.matrix_world @ Vector(v) for k, v in ref["L"].items() if v}
MODE = os.environ.get("BRIDGE_MODE", "graph")
rec = graphbuild.graph_recipe_for({"part": "arm"}) if MODE == "graph" else B.load_recipe("arm")
R["recipe_keys"] = sorted(rec.keys())
t0 = time.perf_counter()
rep = B.build_part(rec, {k: J[k] for k in ("shoulder", "elbow", "wrist", "hand_tip")}, armature=None, side="L", mesh=body, variant="arm", seed=7325, mask_radius=0.15,
                   name="BIPED Light Rig")
R["build_total_s"] = round(time.perf_counter() - t0, 3)
R["report"] = {k: (v if k not in ("bind", "weights") else "…") for k, v in rep.items()}
R["bind"] = rep.get("bind"); R["weights"] = rep.get("weights")
rig = bpy.data.objects[rep["armature"]]
arm = rig.data
R["bones"] = [b.name for b in arm.bones]
R["joint_err_mm"] = {k: round((rig.matrix_world @ arm.bones[n].head_local - J[k]).length * 1000, 4) for k, n in (("shoulder", "DEF-upper_arm.L"), ("elbow", "DEF-forearm.L"), ("wrist", "DEF-hand.L"))}
R["tip_err_mm"] = round((rig.matrix_world @ arm.bones["DEF-hand.L"].tail_local - J["hand_tip"]).length * 1000, 4)
R["vgroups"] = [v.name for v in body.vertex_groups]
R["modifier_armature"] = [m.object.name for m in body.modifiers if m.type == 'ARMATURE']
R["parent"] = body.parent.name if body.parent else None
R["tags"] = {"bfa_rig_version": arm.get("bfa_rig_version"), "kit": arm.get("bfa_rigging_kit"),
             "collections": {c.name: sorted(k for k in c.keys()) for c in arm.collections_all if "bfa_rig_id" in c},
             "ik_hand_props": sorted(arm.bones["ik_hand.L"].keys())}
ids0 = {b.name: b.get("bfa_rig_id") for b in arm.bones}
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(W, "blend", "bridge_first_%s.blend" % os.environ.get("BRIDGE_MODE", "graph")), compress=False, copy=True)
# (the snap accuracy is measured by t_e_snap.py on the saved first build)
# --- the 7179 operators read the description: do they work on the graph rig?
bpy.context.view_layer.objects.active = rig
bpy.ops.object.mode_set(mode='POSE')
R["ops_registered"] = [n for n in dir(bpy.ops.bfa_rig)] if hasattr(bpy.ops, "bfa_rig") else None
pbs = rig.pose.bones
pb_ik = pbs["ik_hand.L"]


def tip_world(rig):
    bpy.context.view_layer.update()
    return {n: [round(x, 5) for x in (rig.matrix_world @ rig.pose.bones[n].head)] for n in ("DEF-forearm.L", "DEF-hand.L")}


# IK pose: move the hand control; switch to FK with the operator and see whether the deform bones stay
pb_ik.location = (0.03, 0.04, -0.06)
rig.update_tag(); bpy.context.view_layer.update()
before = tip_world(rig)
res_ops = {}
for opname in ("snap_fk_to_ik", "snap_ik_to_fk", "switch_to_fk", "switch_to_ik"):
    op = getattr(bpy.ops.bfa_rig, opname, None)
    if op is None:
        res_ops[opname] = "missing"
        continue
    try:
        with bpy.context.temp_override(active_object=rig, object=rig, selected_objects=[rig], active_pose_bone=pb_ik):
            r = op()
        res_ops[opname] = sorted(r)
    except Exception as e:
        res_ops[opname] = "ERR " + str(e)[:120]
    rig.update_tag(); bpy.context.view_layer.update()
    res_ops[opname + "_hand_head"] = tip_world(rig)["DEF-hand.L"]
R["ops"] = res_ops
R["ops_before_hand"] = before["DEF-hand.L"]
R["ops_after_switch_to_fk_then_ik_drift_mm"] = round((Vector(res_ops["switch_to_ik_hand_head"]) - Vector(before["DEF-hand.L"])).length * 1000, 3)
bpy.ops.object.mode_set(mode='OBJECT')
# --- key a pose, then rebuild with a moved elbow (what Adjust > Apply does)
pbn = rig.pose.bones["fk_forearm.L"]
pbn.rotation_mode = 'XYZ'
pbn.rotation_euler = (0.5, 0, 0); pbn.keyframe_insert("rotation_euler", frame=1)
pbn.rotation_euler = (0.9, 0, 0); pbn.keyframe_insert("rotation_euler", frame=20)
pb_ik.location = (0, 0, 0)
coll = arm.collections_all["Arm.L"]
anch = json.loads(coll["bfa_rigging_anchors"]) if "bfa_rigging_anchors" in coll else {}
R["anchors_stored"] = sorted(anch.keys())
lm = {k: J[k].copy() for k in ("shoulder", "elbow", "wrist", "hand_tip")}
lm["elbow"] = lm["elbow"] + Vector((0.0, 0.03, -0.02))
t0 = time.perf_counter()
rr = B.rebuild_part(rig, coll, lm)
R["rebuild_s"] = round(time.perf_counter() - t0, 3)
R["rebuild"] = {k: v for k, v in rr.items() if k != "deform_bones"}
rig = bpy.data.objects[rep["armature"]]; arm = rig.data
ids1 = {b.name: b.get("bfa_rig_id") for b in arm.bones}
R["ids_same_after_rebuild"] = ids0 == ids1
R["elbow_moved_mm"] = round((rig.matrix_world @ arm.bones["DEF-forearm.L"].head_local - lm["elbow"]).length * 1000, 4)
R["bone_names_same"] = R["bones"] == [b.name for b in arm.bones]
bpy.context.scene.frame_set(10)
R["action_frame10"] = round(rig.pose.bones["fk_forearm.L"].rotation_euler[0], 4)
R["collections_after"] = {c.name: sorted(k for k in c.keys()) for c in arm.collections_all if "bfa_rig_id" in c}
R["weights_still_there"] = {v.name: sum(1 for vv in body.data.vertices for g in vv.groups if g.group == v.index) for v in body.vertex_groups}
# --- file content: no text blocks, handlers
R["texts"] = [t.name for t in bpy.data.texts]
R["node_groups"] = [(n.name, n.bl_idname, len(n.nodes)) for n in bpy.data.node_groups]
if len(argv) > 1:
    bpy.ops.wm.save_as_mainfile(filepath=argv[1], compress=False)
json.dump(R, open(OUT, "w"), indent=1, default=str)
print("BRIDGE DONE", OUT)
