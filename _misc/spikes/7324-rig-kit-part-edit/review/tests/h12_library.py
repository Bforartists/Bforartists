# SPDX-License-Identifier: GPL-2.0-or-later
"""Review H12: Mark as Part, Save to Library and Edit Part paths headless, through the add-on's own functions and operators (no window).
  (a) a part named "Arm" marked by mark_as_part: its id, and the shipped Arm's joint list after the collision sequence of H11
  (b) Save to Library: file written, the second save refused, the part read back in a new file and built; the library file changed afterwards: the old rig still adjusts
  (c) two parts with the same name; the temp tile files
  (d) leftovers: Duplicate to edit then Cancel, Edit Part on a library part then Cancel, Mark as Part on a dropped copy
  (e) register / unregister twice; a file load and a new file during Part Edit
Headless, rv_parts.blend. Library folder: review/tmp/lib_h12 (removed at the start)."""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rc import *
import shutil, glob, copy
import bfa_rigging
from bfa_rigging import contract as C, drop, limb, tube, guess, build as B, partedit as P, refit
bfa_rigging.register()
out = {}
LIB = os.path.join(R, "tmp", "lib_h12")
shutil.rmtree(LIB, ignore_errors=True)
bpy.context.window_manager.bfa_rig_library_folder = LIB
PARTS = os.path.join(os.path.dirname(bfa_rigging.__file__), "parts.blend")
TMP = os.environ.get("TEMP", "")
tiles0 = set(glob.glob(os.path.join(TMP, "bfa_rig_tile_*.png")))


def wing_contract(rig):
    c = C.guess_from_armature(rig)
    v = c["variants"][0]
    v["joints"] = [dict(id="shoulder", label="Shoulder", bone="DEF-wing_inner.L", end="head"), dict(id="wrist", label="Wrist", bone="DEF-wing_inner.L", end="tail"),
                   dict(id="tip", label="Tip", bone="DEF-wing_outer.L", end="tail")]
    c["plug"] = dict(joint="shoulder", accepts=["limb_root"])
    return c


def mark(rig, c, name):
    c = copy.deepcopy(c)
    c["name"] = c["label"] = name
    P.begin(bpy.context, rig, c)
    ok, msgs = P.mark_as_part(bpy.context)
    P.end_session(quiet=True)
    return ok, msgs


# ---------------------------------------------------------------- (a) a part named "Arm" through mark_as_part
shipped = drop.read_definition_from_file(PARTS, "Part Arm")
wing = bpy.data.objects["rv_wing"]
ok, msgs = mark(wing, wing_contract(wing), "Arm")
ca = C.read(wing)
a = dict(marked=ok, msgs=msgs, object=wing.name, id=ca["id"])
drop.read_definition_from_file(PARTS, "Part Arm")
drop.definition_from_object(wing, "local")
d3 = drop.read_definition_from_file(PARTS, "Part Arm")
a["shipped_arm_landmarks_after_sequence"] = tube.SPECS["arm"]["landmarks"]
g = guess.default_guess("arm", Vector((0, 0, 1)), Vector((1, 0, 0)), Vector((0, 0, 1)), 0.7)
lm = {n: p for n, p, _s in g["joints"]}
try:
    rep = B.build_part(d3["recipes"]["arm"], lm, side="L", variant="arm", name="Shipped after")
    a["shipped_build"] = "built: %d bones" % len(rep["bones"])
except Exception as ex:
    a["shipped_build"] = "FAILED %s: %s" % (type(ex).__name__, str(ex)[:120])
out["a_name_arm"] = a
print("A", json.dumps(a))

# ---------------------------------------------------------------- (b) Save to Library, overwrite, read back in a new file, build, change the library file, Adjust the old rig
hl = bpy.data.objects["rv_hindleg"]
ch = C.guess_from_armature(hl)
v = ch["variants"][0]
v["joints"] = [dict(id="hip", label="Hip", bone="DEF-thigh.L", end="head"), dict(id="stifle", label="Stifle", bone="DEF-thigh.L", end="tail"),
               dict(id="hock", label="Hock", bone="DEF-shin.L", end="tail"), dict(id="fetlock", label="Fetlock", bone="DEF-meta.L", end="tail"),
               dict(id="toe_tip", label="Toe tip", bone="DEF-toe.L", end="tail")]
ok, msgs = mark(hl, ch, "Hind leg")
bpy.context.view_layer.objects.active = hl
b = dict(marked=ok)
r1 = P.save_to_library(bpy.context)
r2 = P.save_to_library(bpy.context)
b["first_save"] = [r1[0], os.path.basename(r1[1])]
b["second_save_without_asking"] = list(r2)
path = r1[1]
b["file_kb"] = round(os.path.getsize(path) / 1024, 1)
# what the library file holds
with bpy.data.libraries.load(path, link=False) as (src, dst):
    b["file_objects"] = list(src.objects)
    b["file_armatures"] = list(src.armatures)
    b["file_meshes"] = list(src.meshes)
# a new file: the part from the library is read, built at other joints
bpy.ops.wm.read_factory_settings(use_empty=True)
bfa_rigging.register() if not hasattr(bpy.types, "BFA_RIG_OT_part_make") else None
drop._defs.clear()
defn = drop.read_definition_from_file(path, "Hind leg")
c2 = defn["contract"]
rest = None
with C.open_source(defn) as src:
    rj = refit.joint_rest_positions(src, c2["variants"][0])
    ids = [j["id"] for j in c2["variants"][0]["joints"]]
    lm = {k: src.matrix_world @ rj[k] * 1.2 + Vector((0.5, 0, 0)) for k in ids}
    rep = refit.build_armature_part(c2, c2["variants"][0]["id"], src, lm, side="L", name="Dog rig", frame=Matrix.Identity(4))
rig = bpy.data.objects[rep["armature"]]
b["built_in_new_file"] = dict(bones=len(rep["bones"]), objects_after=[o.name for o in bpy.data.objects], armatures=[a_.name for a_ in bpy.data.armatures],
                              orphan_armatures=[a_.name for a_ in bpy.data.armatures if a_.users == 0])
# the library file changes after the build: the part is replaced by one with a bone less (simulated by deleting the file and writing a different one)
os.remove(path)
with open(path, "wb") as fh:
    fh.write(b"not a blend file")
coll = next(cc for cc in rig.data.collections_all if "bfa_rigging_builder" in cc)
lm2 = dict(lm)
lm2["hock"] = lm["hock"] + Vector((0.0, 0.05, 0.02))
try:
    rr = refit.rebuild(rig, coll, lm2)
    nmap = json.loads(coll["bfa_rigging_namemap"])
    hock_now = rig.matrix_world @ rig.data.bones[nmap["DEF-shin.L"]].tail_local
    b["adjust_after_library_changed"] = dict(ok=True, moved=len(rr["moved"]), hock_error_mm=round((hock_now - lm2["hock"]).length * 1000, 4))
except Exception as ex:
    b["adjust_after_library_changed"] = "FAILED %s: %s" % (type(ex).__name__, str(ex)[:160])
os.remove(path)
out["b_library"] = b
print("B", json.dumps(b))

# ---------------------------------------------------------------- (c) two parts with the same name; temp tile files
bpy.ops.wm.open_mainfile(filepath=blend("rv_parts.blend"))
drop._defs.clear()
f1, n1 = bpy.data.objects["rv_finger"], bpy.data.objects["rv_neck"]
cf = C.guess_from_armature(f1)
cn = C.guess_from_armature(n1); cn["kind"] = "other"; cn["plug"] = dict(joint=cn["variants"][0]["joints"][0]["id"], accepts=["head_root"])
ok1, _m = mark(f1, cf, "Digit")
ok2, _m = mark(n1, cn, "Digit")
c = dict(first=dict(ok=ok1, object=f1.name, id=C.read(f1)["id"]), second=dict(ok=ok2, object=n1.name, id=C.read(n1)["id"]))
bpy.context.view_layer.objects.active = f1
s1 = P.save_to_library(bpy.context)
bpy.context.view_layer.objects.active = n1
s2 = P.save_to_library(bpy.context)
c["saved"] = [os.path.basename(s1[1]) if s1[0] else s1[1], os.path.basename(s2[1]) if s2[0] else s2[1]]
c["temp_tile_files_left"] = sorted(os.path.basename(x) for x in set(glob.glob(os.path.join(TMP, "bfa_rig_tile_*.png"))) - tiles0)
out["c_same_name"] = c
print("C", json.dumps(c))

# ---------------------------------------------------------------- (d) leftovers after Cancel
def census():
    return dict(objects=sorted(o.name for o in bpy.data.objects), scene=sorted(o.name for o in bpy.context.scene.objects), armatures=len(bpy.data.armatures),
                orphan_armatures=sum(1 for a_ in bpy.data.armatures if a_.users == 0), meshes=len(bpy.data.meshes))


d = {}
before = census()
defs = drop.read_definition_from_file(PARTS, "Part Arm")
P.begin(bpy.context, None, defs["contract"], readonly=True, notice="shipped")
try:
    r = bpy.ops.bfa_rig.part_duplicate()
    d["duplicate"] = list(r)
except Exception as ex:
    d["duplicate"] = "FAILED %s" % str(ex)[:120]
d["after_duplicate_active"] = P.active()
P.cancel(bpy.context)
after = census()
d["duplicate_then_cancel_new_objects"] = sorted(set(after["scene"]) - set(before["scene"]))
out["d_leftovers"] = d
print("D", json.dumps(d))

# ---------------------------------------------------------------- (e) register twice, unregister twice; load and new file during Part Edit
e = {}
try:
    bfa_rigging.unregister(); bfa_rigging.unregister()
    e["unregister_twice"] = "ok"
except Exception as ex:
    e["unregister_twice"] = "FAILED %s: %s" % (type(ex).__name__, str(ex)[:120])
try:
    bfa_rigging.register(); bfa_rigging.register()
    e["register_twice"] = "ok"
except Exception as ex:
    e["register_twice"] = "FAILED %s: %s" % (type(ex).__name__, str(ex)[:120])
kms = [k for k in bpy.context.window_manager.keyconfigs.addon.keymaps["3D View"].keymap_items if k.idname.startswith("bfa_rig.part_")] if bpy.context.window_manager.keyconfigs.addon else []
e["part_keymap_items_after_register_twice"] = len(kms)
e["load_post_handlers_named_alive"] = sum(1 for h in bpy.app.handlers.load_post if getattr(h, "__name__", "") == "_alive_handler")
bpy.ops.wm.open_mainfile(filepath=blend("rv_parts.blend"))
P.begin(bpy.context, bpy.data.objects["rv_hindleg"])
e["active_before_load"] = P.active()
bpy.ops.wm.open_mainfile(filepath=blend("rv_parts.blend"))
e["active_after_reopen_same_file"] = P.active()
e["rig_of_after_reopen"] = P.rig_of().name if P.active() and P.rig_of() else None
P.end_session(quiet=True)
P.begin(bpy.context, bpy.data.objects["rv_hindleg"])
bpy.ops.wm.read_factory_settings(use_empty=True)
e["active_after_new_file"] = P.active()
P.end_session(quiet=True)
out["e_register_load"] = e
print("E", json.dumps(e))
write_json("h12_library.json", out)
