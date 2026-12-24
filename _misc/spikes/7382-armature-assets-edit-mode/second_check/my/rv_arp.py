"""ARP leg: rebuilt on its own joints (no refit) against its own bones, and which relations point outside. -- <root>"""
import sys, os, json
ROOT = sys.argv[-1]; sys.dont_write_bytecode = True; sys.path[:0] = [ROOT, os.path.join(ROOT, "tests")]
import bpy; from mathutils import Vector
import bfa_rigging
from bfa_rigging import wizard as Z, contract as C, partedit as P, drop, refit
H = os.path.dirname(os.path.abspath(__file__)); bfa_rigging.register(); X = bpy.context
def jump(r):
    r.update_tag(); X.view_layer.update()
    d = {b.name: max((r.pose.bones[b.name].head - b.head_local).length, (r.pose.bones[b.name].tail - b.tail_local).length) * 1000 for b in r.data.bones if b.use_deform}
    k = max(d, key=d.get); return round(d[k], 2), k, sum(v > 1 for v in d.values()), len(d)
for n in ("arp_leg", "cloudrig_leg", "rigify_leg"):
    bpy.ops.wm.open_mainfile(filepath=os.path.join(H, "rigs", n + ".blend")); i = json.load(open(os.path.join(H, "rigs", n + ".json"))); rig = bpy.data.objects[i["rig"]]
    X.view_layer.objects.active = rig; rig.select_set(True); print("ARP", n, "source jump", jump(rig), "bones", len(rig.data.bones), "drivers", len(rig.animation_data.drivers) if rig.animation_data else 0)
    bad = [d.data_path[:60] for d in (rig.animation_data.drivers if rig.animation_data else []) if not d.is_valid]; print("ARP invalid drivers in the source", len(bad))
    Z.begin(X, rig); Z.set_template(i["template"]); o = Z.places()
    while len(Z.WZ["joints"]) != len(i["truth"]): Z.set_bends(1 if len(i["truth"]) > len(Z.WZ["joints"]) else -1)
    for k, t in enumerate(i["truth"]): Z.set_joint(k, *o[min(range(len(o)), key=lambda q: (o[q][2] - Vector(t)).length)][:2])
    Z.WZ["name"] = "x"; print("ARP save", [str(m)[:300] for m in Z.save(X)[1]]); P.done(X) if P.active() else None
    c = C.read(rig); js = c["variants"][0]["joints"]; M = rig.matrix_world
    for tag, f in (("own size", 1.0), ("scaled 0.8", .8)):
        lm = {j["id"]: f * (M @ (rig.data.bones[j["bone"]].head_local if j["end"] == "head" else rig.data.bones[j["bone"]].tail_local)) for j in js}
        try:
            rep = refit.build_armature_part(c, c["variants"][0]["id"], rig, lm, side=None, name="Id"); print("ARP", n, tag, "built jump", jump(bpy.data.objects[rep["armature"]]))
        except Exception as e: print("ARP", n, tag, "error", repr(e)[:300])
