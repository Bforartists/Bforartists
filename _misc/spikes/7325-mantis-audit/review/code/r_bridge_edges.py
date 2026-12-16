# SPDX-License-Identifier: GPL-3.0-or-later
# Review of #7325, item 5 (headless part): edge cases of the bridge that the builder's tests did not reach.
#   A. name collision: an armature already named like the new rig ("<mesh> Rig") that the drop did not attach to (a kit rig built bones-only
#      does not deform the mesh, so the drop sees no rig) - does the graph build execute INTO it?
#   B. Apply with the elbow put on the shoulder-wrist line (a straight arm) - what is left of the part when the graph run fails half way?
#   C. the pole distance of the graph against the size of the mesh object (scale 1 and 2): is it scale-free?
#   run.sh <core> r_bridge_edges.py -- <out.json> [patched]      (patched: the bridge copy of the review's code_patched folder)
import os, sys, json, time, traceback, math
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import bpy
from mathutils import Vector, Matrix
import rboot

args = sys.argv[sys.argv.index("--") + 1:]
OUT = args[0]
PATCHED = len(args) > 1 and args[1] == "patched"
rboot.enable()
SRC = os.path.join(rboot.REVIEW, "code_patched") if PATCHED else os.path.join(rboot.AUDIT, "bridge")
sys.path.insert(0, SRC)
LIGHT = os.path.join(rboot.AUDIT, "blend", "src", "mesh__biped_light.blend")
R = {"core": bpy.app.version_string, "source": "review code_patched" if PATCHED else "builder bridge"}


def fresh():
    bpy.ops.wm.open_mainfile(filepath=LIGHT, load_ui=False)
    import bfa_rigging
    from bfa_rigging import build as B, graphbuild
    body = bpy.data.objects["BIPED Light"]
    ref = json.load(open(os.path.join(rboot.AUDIT, "blend", "src", "ref_light.json")))
    J = {k: body.matrix_world @ Vector(v) for k, v in ref["L"].items() if v}
    return B, graphbuild, body, {k: J[k] for k in ("shoulder", "elbow", "wrist", "hand_tip")}


def try_build(B, graphbuild, lm, body, name):
    rec = graphbuild.graph_recipe_for({"part": "arm"})
    try:
        rep = B.build_part(rec, lm, armature=None, side="L", mesh=body, variant="arm", seed=7325, mask_radius=0.15, name=name)
        return rep, None
    except Exception:
        return None, traceback.format_exc()[-400:]


# ---------------------------------------------------------------- A. name collision
B, graphbuild, body, lm = fresh()
R["body_scale"] = list(body.matrix_world.to_scale())
arm = bpy.data.armatures.new("ExistingRig"); ex = bpy.data.objects.new("BIPED Light Rig", arm)
bpy.context.scene.collection.objects.link(ex)
bpy.context.view_layer.objects.active = ex
bpy.ops.object.mode_set(mode='EDIT')
for i, nm in enumerate(("root", "spine", "chest")):
    e = arm.edit_bones.new(nm); e.head, e.tail = (0, 0, 0.9 + 0.2 * i), (0, 0, 1.1 + 0.2 * i)
bpy.ops.object.mode_set(mode='OBJECT')
arm["bfa_rig_version"] = 1
c = arm.collections.new("Spine"); c["bfa_rig_kind"] = "spine"
before = sorted(b.name for b in arm.bones)
rep, err = try_build(B, graphbuild, lm, body, "BIPED Light Rig")
obj = bpy.data.objects.get("BIPED Light Rig")
R["A_name_collision"] = dict(existing_bones_before=before, error=err,
                             built_into=(rep or {}).get("armature"), object_same=obj == ex if obj else None,
                             bones_after=sorted(b.name for b in obj.data.bones) if obj else None,
                             existing_spine_bones_left=[n for n in before if obj and n in obj.data.bones],
                             armature_objects=[o.name for o in bpy.data.objects if o.type == 'ARMATURE'])

# ---------------------------------------------------------------- B. Apply with a straight arm
B, graphbuild, body, lm = fresh()
rep, err = try_build(B, graphbuild, lm, body, "BIPED Light Rig")
rig = bpy.data.objects[rep["armature"]]
coll = rig.data.collections_all["Arm.L"]
n0 = len(rig.data.bones)
tags0 = sum(1 for b in rig.data.bones if "bfa_rig_id" in b)
lm2 = dict(lm)
lm2["elbow"] = lm["shoulder"].lerp(lm["wrist"], 0.5)          # exactly on the line: the artist straightened the arm with the elbow handle
t0 = time.perf_counter()
try:
    rr = B.rebuild_part(rig, coll, lm2)
    err = None
except Exception:
    err = traceback.format_exc()[-500:]
rig = bpy.data.objects.get(rep["armature"])
R["B_straight_arm_apply"] = dict(error=err, bones_before=n0, bones_after=len(rig.data.bones), bone_names_after=[b.name for b in rig.data.bones],
                                 kit_ids_before=tags0, kit_ids_after=sum(1 for b in rig.data.bones if "bfa_rig_id" in b),
                                 part_collection_left="Arm.L" in rig.data.collections_all, hold_bone="DEF-hold" in rig.data.bones,
                                 mesh_groups_without_bone=[g.name for g in body.vertex_groups if g.name not in rig.data.bones],
                                 drivers=len(rig.animation_data.drivers) if rig.animation_data else 0, mode=rig.mode)
# nearly straight: 1 mm off the line
B, graphbuild, body, lm = fresh()
rep, err = try_build(B, graphbuild, lm, body, "BIPED Light Rig")
rig = bpy.data.objects[rep["armature"]]
coll = rig.data.collections_all["Arm.L"]
mid = lm["shoulder"].lerp(lm["wrist"], 0.5)
lm3 = dict(lm); lm3["elbow"] = mid + (lm["elbow"] - mid).normalized() * 0.001
try:
    B.rebuild_part(rig, coll, lm3)
    err = None
except Exception:
    err = traceback.format_exc()[-300:]
rig = bpy.data.objects.get(rep["armature"])
A_ = rig.data
pole_d = (A_.bones["ik_arm_pole.L"].head_local - A_.bones["DEF-forearm.L"].head_local).length * rig.matrix_world.to_scale()[0] if "ik_arm_pole.L" in A_.bones else None
R["B2_elbow_1mm_off_line"] = dict(error=err, bones_after=len(A_.bones), pole_to_elbow_mm=round(1000 * pole_d, 4) if pole_d is not None else None)

# ---------------------------------------------------------------- C. pole distance against the mesh object's scale


def pole_ratio(scale):
    B, graphbuild, body, lm = fresh()
    pivot = body.matrix_world.translation.copy()
    body.scale = body.scale * scale
    bpy.context.view_layer.update()
    # the same joints relative to the mesh: scale them about the object's origin
    lm_s = {k: pivot + (v - pivot) * scale for k, v in lm.items()}
    rep, err = try_build(B, graphbuild, lm_s, body, "BIPED Light Rig")
    if err:
        return dict(error=err)
    rig = bpy.data.objects[rep["armature"]]
    Mw = rig.matrix_world
    el = Mw @ rig.data.bones["DEF-forearm.L"].head_local
    po = Mw @ rig.data.bones["ik_arm_pole.L"].head_local
    sh = Mw @ rig.data.bones["DEF-upper_arm.L"].head_local
    wr = Mw @ rig.data.bones["DEF-hand.L"].head_local
    L = (el - sh).length + (wr - el).length
    return dict(object_scale=list(body.scale), limb_mm=round(1000 * L, 1), pole_to_elbow_mm=round(1000 * (po - el).length, 1), pole_over_limb=round((po - el).length / L, 4))


R["C_pole_vs_scale"] = {"x1": pole_ratio(1.0), "x2": pole_ratio(2.0), "x0.5": pole_ratio(0.5)}

# ---------------------------------------------------------------- D. Apply on a graph part whose armature also holds a bone the graph does not own
B, graphbuild, body, lm = fresh()
rep, err = try_build(B, graphbuild, lm, body, "BIPED Light Rig")
rig = bpy.data.objects[rep["armature"]]
bpy.context.view_layer.objects.active = rig
bpy.ops.object.mode_set(mode='EDIT')
e = rig.data.edit_bones.new("prop_socket"); e.head, e.tail = (0.6, 0, 1.0), (0.6, 0, 1.1)
bpy.ops.object.mode_set(mode='OBJECT')
coll = rig.data.collections_all["Arm.L"]
lm4 = dict(lm); lm4["elbow"] = lm["elbow"] + Vector((0, 0, -0.03))
try:
    B.rebuild_part(rig, coll, lm4)
    err = None
except Exception as ex:
    err = str(ex)[:300]
rig = bpy.data.objects[rep["armature"]]
R["D_apply_with_foreign_bone"] = dict(error=err, foreign_bone_kept="prop_socket" in rig.data.bones, bones=len(rig.data.bones))
json.dump(R, open(OUT, "w"), indent=1, default=str)
print("EDGES DONE")
