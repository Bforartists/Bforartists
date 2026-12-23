# #7179: rename every bone to a meaningless name (in memory), guess again, and compare with the guess made with
# names. Proves the guess does not lean on names. Never saves the .blend. Usage: -- <guess.json> <out.json>
import bpy, json, sys, os, random
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rig_guess
gpath, out = sys.argv[sys.argv.index("--") + 1:][:2]
ref = json.load(open(gpath))
rig = bpy.data.objects[ref["rig"]]
bpy.context.view_layer.objects.active = rig
random.seed(1)
old = [b.name for b in rig.data.bones]
ids = random.sample(range(100000, 999999), len(old))
new = {n: "b%d" % i for n, i in zip(old, ids)}
for n in old:
    rig.data.bones[n].name = new[n]       # Blender carries constraints, drivers and vertex groups along
back = {v: k for k, v in new.items()}
res = rig_guess.guess(rig)
B = lambda x: back.get(x, x) if isinstance(x, str) else x


def pick(l):
    return (l["kind"], l["side"], l["status"], [B(x) for x in l.get("fk_controls", [])], B(l.get("ik_control")),
            l.get("pole_role"), B(l.get("pole_control")), B(l.get("switch_bone")), l.get("switch_prop"), l.get("ik_value"),
            [B(x) for x in l.get("deform", [])], [B(x) for x in l.get("result", [])])


def plain(l):
    return (l["kind"], l["side"], l["status"], l.get("fk_controls", []), l.get("ik_control"), l.get("pole_role"),
            l.get("pole_control"), l.get("switch_bone"), l.get("switch_prop"), l.get("ik_value"), l.get("deform", []), l.get("result", []))


a = sorted((plain(l) for l in ref["limbs"]), key=str)
b = sorted((pick(l) for l in res["limbs"]), key=str)
diff = [{"with_names": x, "scrambled": y} for x, y in zip(a, b) if json.dumps(x) != json.dumps(y)]
json.dump({"limbs": len(a), "limbs_scrambled": len(b), "different": diff}, open(out, "w"), indent=1)
print("SCRAMBLE limbs", len(a), len(b), "different", len(diff))
