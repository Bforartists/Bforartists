# #7179: run the guesser on the loaded file and write the proposal as JSON. Never saves the .blend. Usage: -- <out.json>
import bpy, json, sys, time, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rig_guess
out = sys.argv[sys.argv.index("--") + 1]
rigs = [o for o in bpy.data.objects if o.type == 'ARMATURE' and not o.name.startswith(("META", "CMETA"))]
rig = max(rigs, key=lambda o: len(o.data.bones))
bpy.context.view_layer.objects.active = rig
t = time.time()
before = {p.name: p.matrix.copy() for p in rig.pose.bones}
res = rig_guess.guess(rig)
res["seconds"] = round(time.time() - t, 1)
res["pose_left_changed_mm"] = round(max((p.matrix.translation - before[p.name].translation).length for p in rig.pose.bones) * 1000, 4)
res["rig_keys_left"] = sum(k.startswith("bfa_rig_") for o in [rig.data] + list(rig.data.bones) for k in o.keys()) + len([c for c in rig.data.collections_all if "bfa_rig_kind" in c])
json.dump(res, open(out, "w"), indent=1)
print("GUESS", rig.name, res["seconds"], "s", res["messages"])
for l in res["limbs"]:
    print("  ", l["side"], l["kind"], l["status"], l["confidence"], "| IK", l.get("ik_control"), "FK", l.get("fk_controls"), "pole", l.get("pole_role"), l.get("pole_control"), "sw", l.get("switch_bone"), l.get("switch_prop"), l.get("ik_value"))
