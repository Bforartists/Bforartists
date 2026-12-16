"""T4: driver expression census with script auto-run OFF (-Y).
For each case: a scratch object with float custom properties, one driver on its property "out", evaluate, compare with Python's own value.
  <program> -b -Y --factory-startup --python t4_expressions.py -- <out.json>
The blend file is not loaded: the scratch scene is the factory scene. A second pass in t4b reads the drivers of the built rig.
"""
import bpy, sys, json, math, struct
from mathutils import Vector, Euler

OUT = sys.argv[sys.argv.index("--") + 1]
scene = bpy.context.scene
res = {"program": bpy.app.version_string,
       "autoexec_pref_use_scripts_auto_execute": bpy.context.preferences.filepaths.use_scripts_auto_execute,
       "autoexec_fail_at_start": bpy.app.autoexec_fail, "cases": []}


def c_round(x):      # C round(): half away from zero (Python's round() is half to even)
    return math.copysign(math.floor(abs(x) + 0.5), x)


def f32(x):
    return struct.unpack('f', struct.pack('f', x))[0]


def smoothstep(a, b, x):
    t = min(max((x - a) / (b - a), 0.0), 1.0)
    return t * t * (3.0 - 2.0 * t)


def clamp(x, a=0.0, b=1.0):
    return min(max(x, a), b)


REF = dict(pi=math.pi, radians=math.radians, degrees=math.degrees, abs=abs, fabs=math.fabs, floor=lambda x: float(math.floor(x)),
           ceil=lambda x: float(math.ceil(x)), trunc=lambda x: float(math.trunc(x)), round=c_round, int=lambda x: float(math.trunc(x)),
           sin=math.sin, cos=math.cos, tan=math.tan, asin=math.asin, acos=math.acos, atan=math.atan, atan2=math.atan2,
           exp=math.exp, log=math.log, sqrt=math.sqrt, pow=math.pow, fmod=math.fmod, lerp=lambda a, b, x: a * (1 - x) + b * x,
           clamp=clamp, smoothstep=smoothstep, min=min, max=max)

# (group, expression, variables, optional explicit expected value)
C = []


def add(group, expr, vars_=None, expected="ref", note=""):
    C.append((group, expr, vars_ or {"v": 0.3}, expected, note))


for e in ("pi", "True", "False", "pi * v", "True + v", "False + v"):
    add("constants", e)
add("variables", "frame", {"v": 0.3}, expected="frame")
add("variables", "frame * 2 + v", {"v": 0.3}, expected="frame")
for e in ("v + 1", "v - 1", "v * 4", "v / 4", "-v", "+v", "-(v + 1)", "v * 2 + 1 - v / 2", "(v + 1) * (v - 2)"):
    add("operators", e)
for e in ("v ** 2", "v % 0.25", "v // 0.25", "2 ** v", "v ^ 2"):
    add("operators_not_in_list", e)
add("comparisons", "v == 0.5", {"v": 0.5})
add("comparisons", "v == 1", {"v": 1.0})
add("comparisons", "v == 0.3", note="hazard: the variable is single precision, 0.3 as a double is not the same number")
add("comparisons", "v <= 0.3", note="hazard: single-precision variable, see above")
for e in ("v != 0.3", "v < 0.5", "v > 0.5", "v >= 0.3", "v < 0.5 < 1", "0 < v < 1", "0 < v < 0.2", "0 < v <= 0.5 < 1"):
    add("comparisons", e)
for e in ("v > 0.1 and v < 0.5", "v > 0.5 or v < 0.5", "not v", "not (v > 0.5)", "v and 5", "0 or v", "v and v > 0.1 or 7"):
    add("logic", e)
for e in ("1 if v > 0.5 else 2", "v if v > 0.1 else 0", "(1 if v > 0.5 else 2) + 10", "1 if v == 0 else 2 if v == 1 else 3"):
    add("conditional", e)
for e in ("radians(v * 100)", "degrees(v)", "abs(-v)", "fabs(-v)", "floor(v * 10)", "ceil(v * 10)", "trunc(v * 10)", "trunc(-v * 10)",
          "round(v * 10)", "int(v * 10)", "int(-v * 10)", "sin(v)", "cos(v)", "tan(v)", "asin(v)", "acos(v)", "atan(v)", "atan2(v, 0.5)",
          "exp(v)", "log(v)", "log(v, 2)", "sqrt(v)", "pow(v, 2)", "fmod(v + 5, 0.7)", "lerp(1, 3, v)", "clamp(v * 5)", "clamp(v * 5, 0.5, 1.2)",
          "clamp(-v)", "smoothstep(0, 1, v)", "smoothstep(0.2, 0.6, v)"):
    add("functions", e)
add("functions", "round(v)", {"v": 2.5}, note="C round: half away from zero. Python round(2.5) is 2")
add("functions", "round(v)", {"v": -2.5}, note="C round: half away from zero")
# expressions used by the rig
for e in ("1 - v", "clamp(1 - abs(v - 0))", "clamp(1 - abs(v - 1))", "clamp(1 - abs(v - 2))"):
    for val in (0.0, 1.0, 2.0, 0.5):
        add("rig", e, {"v": val})
add("rig", "v", {"v": 0.7})
add("rig", "1 if v == 2 else 0", {"v": 2.0})
add("two_variables", "v * w", {"v": 0.3, "w": 0.5})
add("two_variables", "lerp(v, w, 0.25)", {"v": 0.3, "w": 0.5})
add("two_variables", "max(v, w)", {"v": 0.3, "w": 0.5})
add("two_variables", "(v + w) / 2 if v < w else 0", {"v": 0.3, "w": 0.5})
# last, because a blocked expression sets the sticky autoexec_fail flag
for e in ("max(v, 0.5)", "min(v, 0.5)", "max(v, 0.5, 2)", "min(v, 0.5, 0.1)"):
    add("expected_rejected_set", e)
add("expected_rejected_set", "max(v)", expected=f32(0.3), note="no Python equivalent: Python max(0.3) raises")
add("expected_rejected_set", "v[0]", expected=None)
add("expected_rejected_set", "self.location.x", expected="self_loc")
add("expected_rejected_set", "bpy.context.scene.frame_current", expected="scene_frame")
add("expected_rejected_set", "noise.random()", expected=None)
add("expected_rejected_set", "math.sin(v)", expected="ref_math")
add("expected_rejected_set", "(lambda: 1)()", expected=1.0)
add("expected_rejected_set", "v.x", expected=None)


def new_obj(name, loc=(0, 0, 0), rot=(0, 0, 0)):
    ob = bpy.data.objects.new(name, None)
    scene.collection.objects.link(ob)
    ob.location, ob.rotation_euler = loc, rot
    return ob


def evaluate(ob, prop="out"):
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    return ob.evaluated_get(dg)[prop], ob[prop]


def drv_info(fc):
    d = fc.driver
    return {"is_simple_expression": d.is_simple_expression, "is_valid": d.is_valid}


def close(a, b):
    return abs(a - b) <= 1e-6 * max(1.0, abs(b))


scene.frame_set(7)
n = 0
for group, expr, vars_, expected, note in C:
    ob = new_obj("scratch_%d" % n)
    ob.location.x = 0.25
    ob["out"] = -99.0
    for k, v in vars_.items():
        ob[k] = float(v)
    fc = ob.driver_add('["out"]')
    d = fc.driver
    d.type = 'SCRIPTED'
    d.expression = expr
    for k in vars_:
        var = d.variables.new()
        var.name, var.type = k, 'SINGLE_PROP'
        var.targets[0].id = ob
        var.targets[0].data_path = '["%s"]' % k
    msg_before = bpy.app.autoexec_fail_message
    val_eval, val_orig = evaluate(ob)
    info = drv_info(fc)
    # expected value from Python itself
    exp, how, exp_double = None, "", None
    try:
        if expected == "ref":
            exp = float(eval(expr, {"__builtins__": {}}, dict(REF, **{k: f32(v) for k, v in vars_.items()})))
            how = "python eval, variables rounded to single precision, C-semantics helpers"
            try:
                exp_double = float(eval(expr, {"__builtins__": {}}, dict(REF, **vars_)))
            except Exception:
                exp_double = None
        elif expected == "frame":
            exp = float(eval(expr, {"__builtins__": {}}, dict(REF, frame=7.0, **{k: f32(v) for k, v in vars_.items()})))
            how = "python eval, frame = 7"
        elif expected == "self_loc":
            exp, how = 0.25, "object location x"
        elif expected == "scene_frame":
            exp, how = 7.0, "scene frame"
        elif expected == "ref_math":
            exp, how = math.sin(vars_["v"]), "math.sin"
        elif isinstance(expected, float):
            exp, how = expected, "constant"
    except Exception as e:
        exp, how = None, "python reference raised %s" % type(e).__name__
    row = {"id": n, "group": group, "expression": expr, "variables": vars_, "value": val_eval, "value_original_id": val_orig,
           "expected": exp, "expected_python_double": exp_double, "expected_how": how, "note": note, **info,
           "autoexec_fail_after": bpy.app.autoexec_fail,
           "blocked_message_names_this_expression": bool(expr in bpy.app.autoexec_fail_message) if bpy.app.autoexec_fail else False}
    row["value_matches_expected"] = (exp is not None and close(val_eval, exp)) if exp is not None else None
    # evaluator verdict: simple expression valid and equal to Python
    row["works_without_python"] = bool(info["is_simple_expression"] and info["is_valid"] and row["value_matches_expected"])
    row["differs_from_python_on_double_inputs"] = bool(exp_double is not None and exp is not None and not close(exp, exp_double))
    blocked = bool(bpy.app.autoexec_fail and expr in bpy.app.autoexec_fail_message) or not info["is_valid"]
    row["class"] = ("simple" if row["works_without_python"] else
                    "restricted_python" if (not info["is_simple_expression"] and info["is_valid"] and row["value_matches_expected"]) else
                    "blocked" if blocked else "wrong_value")
    res["cases"].append(row)
    bpy.data.objects.remove(ob)
    n += 1

# ------- non-scripted driver types and variable types -------
res["driver_types"] = []
A = new_obj("tA", (1.0, 2.0, 3.0), (0.3, 0.0, 0.0))
B = new_obj("tB", (4.0, 6.0, 3.0), (0.0, 0.0, 0.9))
bpy.context.view_layer.update()
rotdiff = A.matrix_world.to_quaternion().rotation_difference(B.matrix_world.to_quaternion()).angle
locdiff = (A.matrix_world.translation - B.matrix_world.translation).length
scene.frame_set(11)


def run_driver(label, dtype, vars_spec, expected, expr="v"):
    ob = new_obj("dst")
    ob["out"] = -99.0
    ob["p"], ob["q"] = 0.25, 0.75
    fc = ob.driver_add('["out"]')
    d = fc.driver
    d.type = dtype
    if dtype == 'SCRIPTED':
        d.expression = expr
    for name, vtype, setup in vars_spec:
        var = d.variables.new()
        var.name, var.type = name, vtype
        setup(var, ob)
    val, _ = evaluate(ob)
    info = drv_info(fc)
    row = {"label": label, "driver_type": dtype, "expression": expr if dtype == 'SCRIPTED' else "", "value": val, "expected": expected,
           "matches": close(val, expected), **info, "autoexec_fail_after": bpy.app.autoexec_fail}
    res["driver_types"].append(row)
    bpy.data.objects.remove(ob)


def sp(path):
    def f(var, ob):
        var.targets[0].id = ob
        var.targets[0].data_path = path
    return f


two = [("v", 'SINGLE_PROP', sp('["p"]')), ("w", 'SINGLE_PROP', sp('["q"]'))]
run_driver("two SINGLE_PROP", 'AVERAGE', two, 0.5)
run_driver("two SINGLE_PROP", 'SUM', two, 1.0)
run_driver("two SINGLE_PROP", 'MIN', two, 0.25)
run_driver("two SINGLE_PROP", 'MAX', two, 0.75)
run_driver("two SINGLE_PROP", 'SCRIPTED', two, 0.1875, expr="v * w")


def tr(var, ob):
    var.targets[0].id = A
    var.targets[0].transform_type = 'LOC_Y'
    var.targets[0].transform_space = 'WORLD_SPACE'


def tr_rot(var, ob):
    var.targets[0].id = A
    var.targets[0].transform_type = 'ROT_X'
    var.targets[0].transform_space = 'WORLD_SPACE'
    var.targets[0].rotation_mode = 'AUTO'


def rd(var, ob):
    for t, o in zip(var.targets, (A, B)):
        t.id = o


def cp(var, ob):
    var.targets[0].context_property = 'ACTIVE_SCENE'
    var.targets[0].data_path = 'frame_current'


for dt in ('SUM', 'AVERAGE', 'MIN', 'MAX'):
    run_driver("TRANSFORMS (object A world loc Y)", dt, [("v", 'TRANSFORMS', tr)], 2.0)
run_driver("TRANSFORMS (object A world loc Y)", 'SCRIPTED', [("v", 'TRANSFORMS', tr)], 4.0, expr="v * 2")
run_driver("TRANSFORMS (object A world rot X)", 'SUM', [("v", 'TRANSFORMS', tr_rot)], 0.3)
for dt in ('SUM', 'MAX'):
    run_driver("ROTATION_DIFF (A, B)", dt, [("v", 'ROTATION_DIFF', rd)], rotdiff)
run_driver("ROTATION_DIFF (A, B)", 'SCRIPTED', [("v", 'ROTATION_DIFF', rd)], rotdiff * 2, expr="v * 2")
for dt in ('SUM', 'MAX'):
    run_driver("LOC_DIFF (A, B)", dt, [("v", 'LOC_DIFF', rd)], locdiff)
run_driver("LOC_DIFF (A, B)", 'SCRIPTED', [("v", 'LOC_DIFF', rd)], locdiff * 2, expr="v * 2")
for dt in ('SUM', 'MAX'):
    run_driver("CONTEXT_PROP (scene frame_current)", dt, [("v", 'CONTEXT_PROP', cp)], 11.0)
run_driver("CONTEXT_PROP (scene frame_current)", 'SCRIPTED', [("v", 'CONTEXT_PROP', cp)], 22.0, expr="v * 2")

res["autoexec_fail_final"] = bpy.app.autoexec_fail
res["autoexec_fail_message_last"] = bpy.app.autoexec_fail_message
works = [c for c in res["cases"] if c["works_without_python"]]
import collections
res["summary"] = {"cases": len(res["cases"]), "by_class": dict(collections.Counter(c["class"] for c in res["cases"])),
                  "work_without_python": len(works),
                  "driver_type_rows": len(res["driver_types"]), "driver_type_rows_match": sum(r["matches"] for r in res["driver_types"])}
json.dump(res, open(OUT, "w"), indent=1)
print("T4", bpy.app.version_string, res["summary"], "autoexec_pref", res["autoexec_pref_use_scripts_auto_execute"], "fail", bpy.app.autoexec_fail)
