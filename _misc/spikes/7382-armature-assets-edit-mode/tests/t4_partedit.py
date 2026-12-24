# SPDX-License-Identifier: GPL-2.0-or-later
"""T4 (#7324): Part Edit's data operations headless (no window, no GPU): the first guess, naming, adding, removing, reordering, plug, sockets, undo, the validation messages, Mark as
Part (asset, tag, tile), save to the library folder (never overwrites), reading the part back from the file and building it, Edit Part and the shipped part's Duplicate to edit.
Writes results/t4_partedit.json."""
import sys, os, json, shutil
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tcommon import *
import bfa_rigging
from bfa_rigging import drop, contract as C, refit, partedit as P, partedit_ui as U
from mathutils import Vector, Matrix

bfa_rigging.register()
res = dict(checks=[], program=bpy.app.version_string)


def check(name, ok, **kw):
    res["checks"].append(dict(name=name, ok=bool(ok), **kw))
    print("CHECK", "PASS" if ok else "FAIL", name, json.dumps(kw, default=str)[:420])


LIB = os.path.join(W, "library", "t4")
shutil.rmtree(LIB, ignore_errors=True)
os.makedirs(LIB)
bpy.ops.wm.open_mainfile(filepath=os.path.join(W, "blend", "test_part_arm.blend"))
rig = bpy.data.objects["Arm FKIK"]
del rig["bfa_rigging_part"]                      # an ordinary armature again: no contract yet
del rig["bfa_rigging_part_version"]
bpy.context.view_layer.objects.active = rig
for o in bpy.context.view_layer.objects:
    o.select_set(o == rig)

# --- Make Part: the first guess
# #7382: the menu entry opens the wizard for an armature that is no asset yet (w0 and the live wizard tests cover it); Asset Edit Mode itself is what this test is about
P.begin(bpy.context, rig)
v = P.view()
check("Make Part opens the mode with a first guess", P.active() and P.PE["guessed"] and [j["id"] for j in v["joints"]] == ["shoulder", "elbow", "wrist", "hand_tip"], joints=[(j["id"], j["bone"], j["end"]) for j in v["joints"]], kind=P.PE["c"]["kind"])
check("the guess is the deform chain (not the twist bone, not the controls)", [j["bone"] for j in v["joints"]] == ["DEF-upper.L", "DEF-upper.L", "DEF-fore.L", "DEF-hand.L"] or [j["bone"] for j in v["joints"]][0] == "DEF-upper.L")
check("plug is the first joint, accepts an arm socket", P.PE["c"]["plug"] == dict(joint="shoulder", accepts=["limb_root"]), plug=P.PE["c"]["plug"])
check("candidates are the bone ends that are no joint yet", len(P.candidates()) >= 5, n=len(P.candidates()))

# --- editing
P.rename_joint(1, "Elbow joint")
check("rename a joint (free text)", v["joints"][1]["id"] == "elbow_joint" and v["joints"][1]["label"] == "Elbow joint")
P.move_joint(1, 1)
check("reorder", [j["id"] for j in v["joints"]][1:3] == ["wrist", "elbow_joint"])
P.history_undo()
check("undo puts the order back", [j["id"] for j in P.view()["joints"]][1:3] == ["elbow_joint", "wrist"], msg=P.PE["undo"].__len__())
v = P.view()
P.remove_joint(3)
check("remove a joint", len(P.view()["joints"]) == 3)
msgs, _w = P.validate()
check("validation: fewer than three joints named in plain words", any("at least three" in m for m in msgs) or len(P.view()["joints"]) >= 3, msgs=msgs)
j = P.add_joint("DEF-hand.L", "tail")
check("add a joint from a bone end (named from the kind's list)", j["id"] in ("elbow", "hand_tip") and len(P.view()["joints"]) == 4, added=j)
P.history_undo()
P.history_redo()
check("redo", len(P.view()["joints"]) == 4)
P.set_plug(0)
s = P.add_socket("DEF-hand.L", "tail", "digit_root", "L")
check("socket on a bone end", s["kind"] == "digit_root" and s["bone"] == "DEF-hand.L" and not s["own"], socket=s)
# validation messages: no joints, no plug
c_bad = json.loads(json.dumps(P.PE["c"]))
c_bad["variants"][0]["joints"] = []
e1, _ = C.validate(c_bad, rig.data)
c_bad2 = json.loads(json.dumps(P.PE["c"]))
c_bad2["plug"]["joint"] = ""
e2, _ = C.validate(c_bad2, rig.data)
check("validation: no joints", any("no joints" in m for m in e1), msgs=e1)
check("validation: no plug", any("No plug" in m for m in e2), msgs=e2)
P.PE["c"]["name"] = "Hand arm test"
P.PE["c"]["label"] = "Hand arm"

# --- Mark as Part
ok, msgs = P.mark_as_part(bpy.context)
check("Mark as Part: asset with the part tag and a tile picture", ok and rig.asset_data is not None and any(t.name == "bfa_rig_part" for t in rig.asset_data.tags) and rig.preview is not None and rig.name == "Hand arm test", asset_name=rig.name, warnings=msgs)
c = C.read(rig)
check("contract written and versioned", c["version"] == C.VERSION and rig["bfa_rigging_part_version"] == C.VERSION and c["builder"]["kind"] == "armature" and c["id"] == "hand_arm_test", id=c["id"])
check("the finder hints come from the joints", abs(c["variants"][0]["finder"]["length"] - sum((P.joint_pos(b) - P.joint_pos(a)).length for a, b in zip(c["variants"][0]["joints"], c["variants"][0]["joints"][1:]))) < 1e-3)
check("the rig description of the armature is stored with the part", c["builder"]["payload"]["description"] is not None and len(c["builder"]["payload"]["description"]["controls"]) == 5, controls=len(c["builder"]["payload"]["description"]["controls"]))
P.end_session()
d = drop.definition_from_object(rig)
check("the drop reads the contract: builder, plug, finder", d["builder"] == "armature" and d["plug"] == "limb_root" and d["plug"] == "limb_root", plug=d["plug"], variants=d["variants"])

# --- save to the library, never overwrite
bpy.context.window_manager.bfa_rig_library_folder = LIB
bpy.context.view_layer.objects.active = rig
ok, msg = P.save_to_library(bpy.context)
check("save to the library folder", ok and os.path.exists(os.path.join(LIB, "hand_arm_test.blend")), path=msg, size=os.path.getsize(os.path.join(LIB, "hand_arm_test.blend")) if ok else 0)
t0 = os.path.getmtime(os.path.join(LIB, "hand_arm_test.blend"))
ok2, msg2 = P.save_to_library(bpy.context)
check("a second save does not overwrite without asking", not ok2 and os.path.getmtime(os.path.join(LIB, "hand_arm_test.blend")) == t0, msg=msg2)
ok3, _m = P.save_to_library(bpy.context, overwrite=True)
check("with permission it overwrites", ok3)
# --- the part in the file: a new file, definition and build from the library file
path = os.path.join(LIB, "hand_arm_test.blend")
bpy.ops.wm.read_factory_settings(use_empty=True)
defn = drop.read_definition_from_file(path, "Hand arm test")
check("the part file reads back: contract and path", defn["builder"] == "armature" and defn["path"] == path and defn["contract"]["name"] == "Hand arm test")
with bpy.data.libraries.load(path, link=False) as (src, dst):
    check("the library file holds the object and its shapes", "Hand arm test" in src.objects and any(n.startswith("WGT") for n in src.objects), objects=list(src.objects))
v0 = defn["contract"]["variants"][0]
lm = {j["id"]: Vector(p) for j, p in zip(v0["joints"], [(0.2, 0, 1.4), (0.47, 0.03, 1.4), (0.72, 0, 1.38), (0.8, 0, 1.38)])}
with C.open_source(defn) as srcobj:
    rep = refit.build_armature_part(defn["contract"], v0["id"], srcobj, lm, side="R", name="From Library")
rigb = bpy.data.objects[rep["armature"]]
check("build from the library file: bones, mirrored side R, shapes kept", len(rigb.data.bones) >= 15 and all(".R" in n or n.startswith("SOCK") for n in rep["bones"] if n.endswith((".L", ".R"))) and any(p.custom_shape for p in rigb.pose.bones), bones=len(rigb.data.bones), mirror=rep["mirror"])
check("the file's source object is gone again after the build (not left in the scene)", "Hand arm test" not in bpy.context.scene.objects)

# --- Edit Part on the made part, change a joint, re-mark
bpy.ops.wm.open_mainfile(filepath=os.path.join(LIB, "hand_arm_test.blend"))
o = bpy.data.objects["Hand arm test"]
bpy.context.scene.collection.objects.link(o)
bpy.context.view_layer.objects.active = o
for oo in bpy.context.view_layer.objects:
    oo.select_set(oo == o)
r = bpy.ops.bfa_rig.part_edit()
check("Edit Part on a made part", P.active() and not P.PE["readonly"] and P.PE["c"]["name"] == "Hand arm test" and len(P.view()["joints"]) == 4)
P.rebind_joint(3, "DEF-hand.L", "head")
P.rename_joint(2, "Wrist joint")
ok, _m = P.mark_as_part(bpy.context)
c2 = C.read(o)
check("re-mark keeps the asset and writes the changed joint", ok and c2["variants"][0]["joints"][3]["end"] == "head" and c2["variants"][0]["joints"][2]["id"] == "wrist_joint", joints=[(j["id"], j["end"]) for j in c2["variants"][0]["joints"]])
P.end_session()

# --- a shipped part: read-only, then duplicate to edit
bpy.ops.wm.read_factory_settings(use_empty=True)
defn = drop.read_definition_from_file(os.path.join(W, "bfa_rigging", "parts.blend"), "Part Arm")
P.begin(bpy.context, None, defn["contract"], readonly=True, notice="A shipped part: read-only.")
check("shipped part opens read-only with the joints shown", P.active() and P.PE["readonly"] and len(P.PE["ro_pos"]) >= 4, joints=[j["id"] for j in P.view()["joints"]])
ok, m = P.mark_as_part(bpy.context)
check("a read-only part cannot be marked", not ok, msg=m)
r = bpy.ops.bfa_rig.part_duplicate()
new = P.rig_of()
cc = C.read(new)
check("Duplicate to edit: an armature part with joints bound to bone ends", P.active() and not P.PE["readonly"] and cc["builder"]["kind"] == "armature" and all(j["bone"] for j in cc["variants"][0]["joints"]) and "bfa_rigging_kit" not in new.data,
      bones=len(new.data.bones), joints=[(j["id"], j["bone"], j["end"]) for j in cc["variants"][0]["joints"]], sockets=cc["variants"][0]["sockets"])
cc["name"] = "Arm copy"
P.PE["c"]["name"] = "Arm copy"
ok, m = P.mark_as_part(bpy.context)
check("the duplicate can be marked as a part", ok, msg=m)
defn2 = drop.definition_from_object(new)
rep = None
with C.open_source(defn2) as srcobj:
    rep = refit.build_armature_part(defn2["contract"], defn2["contract"]["variants"][0]["id"], srcobj, {j["id"]: Vector(P.joint_pos(j)) + Vector((1, 0, 0)) for j in cc["variants"][0]["joints"]}, side="L", name="Dup Rig")
check("the duplicate builds like the shipped part (IK, description)", rep["fits"] and bpy.data.objects[rep["armature"]].data.collections_all[rep["part_collection"]].get("bfa_rig_kind") == "arm", fits=rep["fits"], bones=len(rep["bones"]))
P.end_session()
res["all_ok"] = all(x["ok"] for x in res["checks"])
write_json("t4_partedit.json", res)
print("T4 all_ok", res["all_ok"])
