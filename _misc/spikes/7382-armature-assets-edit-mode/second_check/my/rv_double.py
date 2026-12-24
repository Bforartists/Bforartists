"""What a drop does with an asset that has two joints on one spot (unpatched code). -- <root>"""
import sys, os, json, traceback
ROOT = sys.argv[-1]; sys.dont_write_bytecode = True; sys.path[:0] = [ROOT, os.path.join(ROOT, "tests")]
import bpy; from mathutils import Vector
import headless_views as HV, intree_swap; intree_swap.swap(quiet=True)
import bfa_rigging
from bfa_rigging import wizard as Z, contract as C, partedit as P, drop
H = os.path.dirname(os.path.abspath(__file__)); bfa_rigging.register(); X = bpy.context
for tag, pick in (("normal", (0, 1, 2, 3)), ("elbow=wrist", (0, 1, 1, 3)), ("wrist=tip", (0, 1, 2, 2))):
    try:
        bpy.ops.wm.open_mainfile(filepath=os.path.join(H, "rigs", "two_arms.blend")); i = json.load(open(os.path.join(H, "rigs", "two_arms.json")))
        rig = bpy.data.objects[i["rig"]]; T = [Vector(t) for t in i["truth"]]; X.view_layer.objects.active = rig; rig.select_set(True)
        Z.begin(X, rig); Z.set_template("arm"); o = Z.places()
        for k, q in enumerate(pick): Z.set_joint(k, *o[min(range(len(o)), key=lambda n: (o[n][2] - T[q]).length)][:2])
        ok, msgs = Z.save(X); print("DOUBLE", tag, "saved", ok, msgs)
        P.done(X) if P.active() else None
        if not ok: continue
        c = C.read(rig)
        for x in bpy.data.objects: x.hide_viewport = True
        with bpy.data.libraries.load(os.path.join(ROOT, "blend", "mesh__biped_light.blend"), link=False) as (s, d): d.objects = ["BIPED Light"]
        body = d.objects[0]; X.scene.collection.objects.link(body); X.view_layer.update()
        ref = {k: body.matrix_world @ Vector(v) for k, v in json.load(open(os.path.join(ROOT, "blend", "ref_light.json")))["L"].items() if v}
        defn = drop.definition_from_object(rig) if hasattr(drop, "definition_from_object") else C.definition(rig)
        aim = (ref["elbow"] + ref["shoulder"]) / 2; bpy.ops.bfa_rig.armature_assets_add(); tgt = X.object
        v = HV.MatView("front", aim, True, dist=4.0); o_, d_ = v.ray_at(v.project(aim))
        st = drop.make_state(X.evaluated_depsgraph_get(), X.scene, defn, c["variants"][0]["id"], o_, d_, sockets=[], allowed={body.name}); st["attach"] = None
        print("DOUBLE", tag, "kind", st["kind"], st.get("reason"))
        if st["kind"] != "ok": continue
        J = [q[1] for q in st["tube"]["joints"]]; print("DOUBLE", tag, "joints", [[round(a, 3) for a in p] for p in J])
        rep = drop.build_from_state(X, st, defn); bpy.ops.object.mode_set(mode='OBJECT')
        print("DOUBLE", tag, "lengths mm", {n: round(tgt.data.bones[n].length * 1000) for n in rep["deform_bones"] if n in tgt.data.bones})
        nm = rep.get("name_map") or {}; M = tgt.matrix_world
        print("DOUBLE", tag, "built vs placed mm", [round((M @ (tgt.data.bones[nm[j["bone"]]].head_local if j["end"] == "head" else tgt.data.bones[nm[j["bone"]]].tail_local) - Vector(p)).length * 1000, 1) for j, p in zip(c["variants"][0]["joints"], J)])
    except Exception: print("DOUBLE", tag, "ERROR", traceback.format_exc()[-500:])
