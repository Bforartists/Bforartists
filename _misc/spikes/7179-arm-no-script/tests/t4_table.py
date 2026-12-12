"""Makes EXPRESSIONS.md from the T4 / T4b results (both programs).   python t4_table.py <results dir> <out.md>"""
import json, sys, os
R = sys.argv[1]
a = json.load(open(os.path.join(R, "expressions_bfa.json")))
b = json.load(open(os.path.join(R, "expressions_blender.json")))
ra = json.load(open(os.path.join(R, "t4b_rig_drivers_bfa.json")))
rb = json.load(open(os.path.join(R, "t4b_rig_drivers_blender.json")))
same = all(x["class"] == y["class"] and x["value"] == y["value"] and x["is_simple_expression"] == y["is_simple_expression"] for x, y in zip(a["cases"], b["cases"]))
same_t = all(x["value"] == y["value"] and x["matches"] == y["matches"] for x, y in zip(a["driver_types"], b["driver_types"]))
CL = {"simple": "works (simple expression)", "restricted_python": "works (restricted Python)", "blocked": "blocked", "wrong_value": "WRONG VALUE"}
L = []
w = L.append
w("# Driver expressions that run with script auto-run off")
w("")
w("Task #7179. Everything below was run, not recalled. Method at the end.")
w("")
w("## Numbers first")
w("")
sa = a["summary"]
w("- %d expressions tested, each in Bforartists 5.3.0 (Blender 5.4.0 Alpha core) and in plain Blender 5.4.0 Alpha (daily), both started with scripts auto-run OFF." % sa["cases"])
w("- **%d work as simple expressions** (the small built-in evaluator, no Python involved), value equal to Python's own value." % sa["by_class"]["simple"])
w("- **%d more work through Python's restricted mode** (`**`, `%%`, `//`): the value is right, but they need the Python interpreter. They are not simple expressions." % sa["by_class"]["restricted_python"])
w("- **%d are blocked**: value stays 0 and the driver is marked invalid. Six of them (`v.x`, `self.location.x`, `bpy.context.scene.frame_current`, `noise.random()`, `math.sin(v)`, `(lambda: 1)()`) are refused by the bytecode check and set Blender's auto-run warning (`bpy.app.autoexec_fail`). Two (`v ^ 2`, `v[0]`) pass the check and fail as ordinary Python TypeErrors: they set **no** warning and would fail with auto-run on as well. The independent review ran one program start per expression and confirmed this for `v ^ 2`, `v[0]` and five of the six refused ones (`bpy.context.scene.frame_current` was not run alone; by code reading it is refused the same way). This census runs all cases in one program, where the warning flag stays set once raised, so it cannot tell the two groups apart by itself." % sa["by_class"]["blocked"])
w("- Both programs gave identical classes and identical values for all %d expressions: %s." % (sa["cases"], "yes" if same else "NO, see the table"))
w("- Driver types `AVERAGE`, `SUM`, `MIN`, `MAX` and variable types `SINGLE_PROP`, `TRANSFORMS`, `ROTATION_DIFF`, `LOC_DIFF`, `CONTEXT_PROP`: %d of %d rows gave the expected value in Bforartists, %d of %d in Blender; identical in both: %s." %
  (a["summary"]["driver_type_rows_match"], a["summary"]["driver_type_rows"], b["summary"]["driver_type_rows_match"], b["summary"]["driver_type_rows"], "yes" if same_t else "NO"))
w("- All %d drivers in `blend/arm_noscript.blend` use only the works set (Bforartists: %s, Blender: %s). %d are Sum drivers with one variable, %d are simple expressions. Auto-run warning after opening the file: Bforartists %s, Blender %s." %
  (len(ra["drivers"]), ra["all_drivers_in_works_set"], rb["all_drivers_in_works_set"], sum(d["type"] != 'SCRIPTED' for d in ra["drivers"]), sum(d["type"] == 'SCRIPTED' for d in ra["drivers"]), ra["autoexec_fail_after_load"], rb["autoexec_fail_after_load"]))
w("")
w("## Things that look like they work and do not (found by the test, not by the source)")
w("")
w("- **`min` and `max` are simple expressions.** The task expected them to be rejected. They are not: the source has special cases for them (any number of arguments), and the test confirms values. `max(v)` with one argument is accepted too, Python's `max(0.3)` is not.")
w("- **Variables are single precision.** A custom property holds a double, but the result behaves as if the variable reached the evaluator as a single-precision float (inferred from the values, the C++ path was not traced). `v == 0.3` is false for v = 0.3, `v <= 0.3` is false, `ceil(v * 10)` gives 4 instead of 3. Compare with values that are exact in binary (0.5, 0.25, integers) or leave a margin. The rig's own drivers read whole numbers: safe.")
w("- **`round` rounds half away from zero** (C `round`): `round(2.5)` is 3. Python's `round(2.5)` is 2. Same for -2.5.")
w("- **`**`, `%` and `//` are not simple.** They still run with auto-run off, because Blender checks the bytecode of the expression against a whitelist and runs the safe ones. Do not rely on it for a rig that must run with no Python.")
w("- **A custom property written from Python does not wake the drivers.** Setting `bone[\"ik\"] = 0.5` from a script leaves the old result until the object is tagged (`rig.update_tag()`). The properties panel does this itself. The operators and the tests tag.")
w("")
w("## Census (value is what the driver gave; expected is Python's own value on the same single-precision inputs)")
w("")
w("| group | expression | inputs | Bforartists | Blender | value | expected | note |")
w("|---|---|---|---|---|---|---|---|")
for x, y in zip(a["cases"], b["cases"]):
    note = x["note"]
    if x["differs_from_python_on_double_inputs"]:
        note = (note + " " if note else "") + "differs from Python on double inputs"
    exp = "-" if x["expected"] is None else "%.6g" % x["expected"]
    w("| %s | `%s` | %s | %s | %s | %.6g | %s | %s |" % (x["group"], x["expression"].replace("|", "\\|"), ", ".join("%s=%g" % kv for kv in x["variables"].items()),
                                                         CL[x["class"]], CL[y["class"]], x["value"], exp, note))
w("")
w("## Driver types and variable types (value check)")
w("")
w("| variable type | driver type | expression | value | expected | Bforartists | Blender |")
w("|---|---|---|---|---|---|---|")
for x, y in zip(a["driver_types"], b["driver_types"]):
    w("| %s | %s | %s | %.6g | %.6g | %s | %s |" % (x["label"], x["driver_type"], ("`%s`" % x["expression"]) if x["expression"] else "-", x["value"], x["expected"], "ok" if x["matches"] else "FAIL", "ok" if y["matches"] else "FAIL"))
w("")
w("## The drivers of the arm rig")
w("")
w("| path | type | expression | simple | valid | in the works set |")
w("|---|---|---|---|---|---|")
for d in ra["drivers"]:
    w("| `%s` | %s | `%s` | %s | %s | %s |" % (d["path"].replace("pose.bones", "").replace("constraints", "con"), d["type"], d["expression"], d["is_simple_expression"], d["is_valid"], d["kind_allowed"] and d["expression_in_census_simple_set"]))
w("")
w("Driven values read from the evaluated constraints (Bforartists): " + json.dumps(ra["driven_values"]))
w("")
w("## Method")
w("")
w("- Script: `tests/t4_expressions.py`, run as `-b -Y --factory-startup --python-exit-code 1` with a private settings folder, in both programs. `-Y` = scripts auto-run off. `autoexec_pref_use_scripts_auto_execute` read back: %s." % a["autoexec_pref_use_scripts_auto_execute"])
w("- Each case: an empty object with float custom properties (`v`, sometimes `w`), one driver of type Scripted on another property `out`, variables of type Single Property. The scene frame is 7 for the `frame` cases. After `view_layer.update()` the value is read from the evaluated copy of the object.")
w("- Expected value: Python `eval` of the same text with the same functions written out (C `round`, `lerp`, `clamp`, `smoothstep`), variables rounded to single precision. For cases with no Python equivalent the expected value is stated in the note or `-`.")
w("- Class: simple = `is_simple_expression` and `is_valid` and the value matches. Restricted Python = not simple, valid, value matches, no auto-run warning for it. Blocked = invalid, or the auto-run warning message names the expression (the two TypeError cases are blocked by being invalid, not by the warning). The blocked cases come last because the warning flag stays set once raised.")
w("- The list of candidates comes from `source/blender/blenlib/intern/expr_pylike_eval.cc` (constants `pi True False`, parameter `frame`, operators `+ - * /` and unary `+ -`, comparisons with chaining, `and or not`, `if else`, the functions of the table `builtin_ops`, and `min`/`max`). The test confirms each.")
w("- Not checked: the same drivers with auto-run ON (`--enable-autoexec` was not used, by rule); driver variables of type Transform Channel on a bone (the TRANSFORMS row uses an object); expressions longer than the cases above; speed.")
open(sys.argv[2], "w", encoding="utf-8").write("\n".join(L) + "\n")
print("EXPRESSIONS.md written", len(L), "lines")
