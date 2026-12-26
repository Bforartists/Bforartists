import bpy, os, json, sys
H = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); O = os.path.join(H, "out", "plain")
for n in ("single_drops", "several_drops"):
    bpy.ops.wm.open_mainfile(filepath=os.path.join(O, n + ".blend")); bpy.context.view_layer.update(); dg = bpy.context.evaluated_depsgraph_get()
    W = json.load(open(os.path.join(O, n + ".json"))); worst = 0; k = 0
    for o in bpy.context.scene.objects:
        g = {"ob " + o.name: o.evaluated_get(dg).matrix_world}
        if o.type == 'ARMATURE': g.update({"%s|%s" % (o.name, b.name): b.matrix for b in o.evaluated_get(dg).pose.bones})
        for key, M in g.items(): k += 1; worst = max(worst, max(abs(a - b) for a, b in zip([x for r in M for x in r], W[key])))
    print("RES plain", bpy.app.version_string, n, "matrices", k, "of", len(W), "largest difference", worst)
