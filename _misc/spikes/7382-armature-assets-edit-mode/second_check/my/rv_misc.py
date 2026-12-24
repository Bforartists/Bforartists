"""Edge answers in the wizard: + after a click, same place twice, Skip with gaps, the second limb that comes along, saved warnings, save handler."""
import sys, os, json
A = sys.argv[sys.argv.index("--") + 1:]; ROOT = A[0]; sys.dont_write_bytecode = True
sys.path[:0] = [ROOT, os.path.join(ROOT, "tests")]
import bpy; from mathutils import Vector
import intree_swap; intree_swap.swap(quiet=True)
import bfa_rigging
from bfa_rigging import wizard as Z, contract as C, partedit as P, drop
H = os.path.dirname(os.path.abspath(__file__)); bfa_rigging.register(); X = bpy.context
def op(name):
    bpy.ops.wm.open_mainfile(filepath=os.path.join(H, "rigs", name + ".blend")); i = json.load(open(os.path.join(H, "rigs", name + ".json")))
    r = bpy.data.objects[i["rig"]]; X.view_layer.objects.active = r; r.select_set(True); return r, [Vector(t) for t in i["truth"]]
def at(t):
    o = Z.places(); k = min(range(len(o)), key=lambda q: (o[q][2] - t).length); return o[k][:2]
print("---- M1 + after clicks")
rig, T = op("two_arms"); Z.begin(X, rig); Z.set_template("arm")
for i, t in enumerate(T): Z.set_joint(i, *at(t))
Z.WZ["plug"] = 1; Z.toggle_socket(3); Z.WZ["step"] = 3
a = [j and j["bone"] + ":" + j["end"] for j in Z.WZ["joints"]]; s = dict(Z.WZ["sock"]); bpy.ops.bfa_rig.wizard_bends(delta=1)
print("M1 before", a, s, 1, "after +", [j and j["bone"] + ":" + j["end"] for j in Z.WZ["joints"]], Z.WZ["sock"], Z.WZ["plug"]); Z.end(X)
print("---- M2 same place twice")
rig, T = op("two_arms"); Z.begin(X, rig); Z.set_template("arm")
for i, t in enumerate((T[0], T[1], T[1], T[3])): Z.set_joint(i, *at(t))
print("M2", Z.save(X)); P.done(X) if P.active() else None
print("---- M3 skip with gaps: what is reported")
rig, T = op("gap_leg"); Z.begin(X, rig); Z.set_template("leg"); bpy.ops.bfa_rig.wizard_step(action='SKIP'); print("M3 step", Z.step(), [i for i, j in enumerate(Z.WZ["joints"]) if j is None]);
try: print("M3 save", bpy.ops.bfa_rig.wizard_save(), Z.active(), P.active())
except RuntimeError as e: print("M3 save error:", str(e).strip(), "wizard", Z.active(), "asset edit", P.active(), "template name", P.PE["c"]["name"])
print("---- M4 file save in the wizard")
rig, T = op("two_arms"); Z.begin(X, rig); Z.set_template("arm")
for i, t in enumerate(T): Z.set_joint(i, *at(t))
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(H, "results", "m4.blend"))
rig = bpy.data.objects[rig.name]
print("M4 after a save: wizard", Z.active(), "asset edit", P.active(), "contract on armature", C.has(rig), "hidden", rig.hide_get(), rig.data.pose_position)
print("---- M5 pose mode, posed rig, edit mode return")
rig, T = op("hero_arm"); bpy.ops.object.mode_set(mode='POSE'); rig.pose.bones["DEF-hand.L"].rotation_mode = 'XYZ'; rig.pose.bones["DEF-hand.L"].rotation_euler = (1, 0, 0); X.view_layer.update()
rig.data.pose_position = 'POSE'; Z.begin(X, rig); Z.set_template("arm"); Z.leave(X); P.done(X); print("M5", rig.mode, rig.data.pose_position, rig.hide_get(), [round(v, 2) for v in rig.pose.bones["DEF-hand.L"].rotation_euler])
print("---- M6 undo while in the wizard")
rig, T = op("two_arms"); bpy.ops.ed.undo_push(message="x"); Z.begin(X, rig); Z.set_template("arm"); bpy.ops.ed.undo_push(message="y"); bpy.ops.ed.undo()
rig = bpy.data.objects.get(rig.name if False else "Upper Body"); print("M6 after an undo: wizard", Z.active(), "rig", Z.rig_of(), "hidden", rig.hide_get()); Z.end(X); print("M6 end: hidden", rig.hide_get())
print("---- M7 empty and one bone")
for n in (0, 1):
    a = bpy.data.armatures.new("e"); o = bpy.data.objects.new("e", a); X.scene.collection.objects.link(o)
    for q in X.view_layer.objects: q.select_set(False)
    X.view_layer.objects.active = o
    if n: bpy.ops.object.mode_set(mode='EDIT'); e = a.edit_bones.new("b"); e.tail = (0, 0, 1); bpy.ops.object.mode_set(mode='OBJECT')
    try: print("M7", n, bpy.ops.bfa_rig.asset_edit_mode(), "wizard", Z.active(), "asset edit", P.active())
    except RuntimeError as e: print("M7", n, "error", e)
    if Z.active():
        try:
            for t in Z.ORDER: Z.WZ["step"] = 0; Z.set_template(t); print("   ", t, [j and j["bone"] for j in Z.WZ["joints"]])
        except Exception as e: print("    raise", type(e).__name__, e)
        Z.end(X)
    P.end_session(X, quiet=True)
print("---- M8 the starter armature: Asset Edit Mode straight from Edit Mode")
bpy.ops.bfa_rig.armature_assets_add(); bpy.ops.bfa_rig.asset_edit_mode(); print("M8", Z.active(), X.mode); bpy.ops.bfa_rig.mode_set(mode='EDIT'); print("M8 back", X.mode, X.object.name, Z.active(), P.active(), "starter tag kept", "bfa_rigging_starter" in X.object.data)
print("---- M9 the whole armature is the asset")
rig, T = op("two_arms"); Z.begin(X, rig); Z.set_template("arm")
for i, t in enumerate(T): Z.set_joint(i, *at(t))
Z.WZ["name"] = "Left"; print("M9 save", Z.save(X)); P.done(X)
from bfa_rigging import refit
c = C.read(rig); v = c["variants"][0]; lm = {j["id"]: t + Vector((0, 0, 0)) for j, t in zip(v["joints"], T)}
lm[v["joints"][1]["id"]] = T[1] + Vector((0, 0, -.12)); lm[v["joints"][2]["id"]] = T[2] + Vector((-.05, 0, -.3)); lm[v["joints"][3]["id"]] = T[3] + Vector((-.06, 0, -.4))
rep = refit.build_armature_part(c, v["id"], rig, lm, side="L", name="Z"); g = bpy.data.objects[rep["armature"]]
print("M9 built", {b.name: ([round(x, 2) for x in b.head_local], [round(x, 2) for x in b.tail_local]) for b in g.data.bones})
