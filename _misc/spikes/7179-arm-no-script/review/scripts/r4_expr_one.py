"""Review R4: one driver expression per program start (so the auto-run warning flag is fresh for each case).
  <program> -b -Y --factory-startup --python r4_expr_one.py -- <out.jsonl> <expression> <v>
Appends one JSON line: simple-expression flag, valid flag, evaluated value, auto-run warning flag and message.
"""
import bpy, sys, json
argv = sys.argv[sys.argv.index("--") + 1:]
OUT, EXPR, V = argv[0], argv[1], float(argv[2])
ob = bpy.data.objects.new("probe", None)
bpy.context.scene.collection.objects.link(ob)
ob.location = (0.25, 0.5, 0.75)
ob["v"] = V
ob["out"] = -99.0
fc = ob.driver_add('["out"]')
d = fc.driver
d.type = 'SCRIPTED'
d.expression = EXPR
var = d.variables.new()
var.name = "v"
var.type = 'SINGLE_PROP'
var.targets[0].id = ob
var.targets[0].data_path = '["v"]'
flag_before = bpy.app.autoexec_fail
bpy.context.scene.frame_set(3)
bpy.context.view_layer.update()
val = ob.evaluated_get(bpy.context.evaluated_depsgraph_get())["out"]
rec = {"program": bpy.app.version_string, "build": bpy.app.build_hash.decode(), "expression": EXPR, "v": V,
       "is_simple_expression": d.is_simple_expression, "is_valid": d.is_valid, "value": val,
       "autoexec_fail_before": flag_before, "autoexec_fail": bpy.app.autoexec_fail, "autoexec_fail_message": bpy.app.autoexec_fail_message,
       "pref_auto_run": bpy.context.preferences.filepaths.use_scripts_auto_execute}
open(OUT, "a").write(json.dumps(rec) + "\n")
print("R4", json.dumps(rec))
