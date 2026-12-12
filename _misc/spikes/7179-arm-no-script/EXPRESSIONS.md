# Driver expressions that run with script auto-run off

Task #7179. Everything below was run, not recalled. Method at the end.

## Numbers first

- 111 expressions tested, each in Bforartists 5.3.0 (Blender 5.4.0 Alpha core) and in plain Blender 5.4.0 Alpha (daily), both started with scripts auto-run OFF.
- **99 work as simple expressions** (the small built-in evaluator, no Python involved), value equal to Python's own value.
- **4 more work through Python's restricted mode** (`**`, `%`, `//`): the value is right, but they need the Python interpreter. They are not simple expressions.
- **8 are blocked**: value stays 0 and the driver is marked invalid. Six of them (`v.x`, `self.location.x`, `bpy.context.scene.frame_current`, `noise.random()`, `math.sin(v)`, `(lambda: 1)()`) are refused by the bytecode check and set Blender's auto-run warning (`bpy.app.autoexec_fail`). Two (`v ^ 2`, `v[0]`) pass the check and fail as ordinary Python TypeErrors: they set **no** warning and would fail with auto-run on as well. The independent review ran one program start per expression and confirmed this for `v ^ 2`, `v[0]` and five of the six refused ones (`bpy.context.scene.frame_current` was not run alone; by code reading it is refused the same way). This census runs all cases in one program, where the warning flag stays set once raised, so it cannot tell the two groups apart by itself.
- Both programs gave identical classes and identical values for all 111 expressions: yes.
- Driver types `AVERAGE`, `SUM`, `MIN`, `MAX` and variable types `SINGLE_PROP`, `TRANSFORMS`, `ROTATION_DIFF`, `LOC_DIFF`, `CONTEXT_PROP`: 20 of 20 rows gave the expected value in Bforartists, 20 of 20 in Blender; identical in both: yes.
- All 6 drivers in `blend/arm_noscript.blend` use only the works set (Bforartists: True, Blender: True). 3 are Sum drivers with one variable, 3 are simple expressions. Auto-run warning after opening the file: Bforartists False, Blender False.

## Things that look like they work and do not (found by the test, not by the source)

- **`min` and `max` are simple expressions.** The task expected them to be rejected. They are not: the source has special cases for them (any number of arguments), and the test confirms values. `max(v)` with one argument is accepted too, Python's `max(0.3)` is not.
- **Variables are single precision.** A custom property holds a double, but the result behaves as if the variable reached the evaluator as a single-precision float (inferred from the values, the C++ path was not traced). `v == 0.3` is false for v = 0.3, `v <= 0.3` is false, `ceil(v * 10)` gives 4 instead of 3. Compare with values that are exact in binary (0.5, 0.25, integers) or leave a margin. The rig's own drivers read whole numbers: safe.
- **`round` rounds half away from zero** (C `round`): `round(2.5)` is 3. Python's `round(2.5)` is 2. Same for -2.5.
- **`**`, `%` and `//` are not simple.** They still run with auto-run off, because Blender checks the bytecode of the expression against a whitelist and runs the safe ones. Do not rely on it for a rig that must run with no Python.
- **A custom property written from Python does not wake the drivers.** Setting `bone["ik"] = 0.5` from a script leaves the old result until the object is tagged (`rig.update_tag()`). The properties panel does this itself. The operators and the tests tag.

## Census (value is what the driver gave; expected is Python's own value on the same single-precision inputs)

| group | expression | inputs | Bforartists | Blender | value | expected | note |
|---|---|---|---|---|---|---|---|
| constants | `pi` | v=0.3 | works (simple expression) | works (simple expression) | 3.14159 | 3.14159 |  |
| constants | `True` | v=0.3 | works (simple expression) | works (simple expression) | 1 | 1 |  |
| constants | `False` | v=0.3 | works (simple expression) | works (simple expression) | 0 | 0 |  |
| constants | `pi * v` | v=0.3 | works (simple expression) | works (simple expression) | 0.942478 | 0.942478 |  |
| constants | `True + v` | v=0.3 | works (simple expression) | works (simple expression) | 1.3 | 1.3 |  |
| constants | `False + v` | v=0.3 | works (simple expression) | works (simple expression) | 0.3 | 0.3 |  |
| variables | `frame` | v=0.3 | works (simple expression) | works (simple expression) | 7 | 7 |  |
| variables | `frame * 2 + v` | v=0.3 | works (simple expression) | works (simple expression) | 14.3 | 14.3 |  |
| operators | `v + 1` | v=0.3 | works (simple expression) | works (simple expression) | 1.3 | 1.3 |  |
| operators | `v - 1` | v=0.3 | works (simple expression) | works (simple expression) | -0.7 | -0.7 |  |
| operators | `v * 4` | v=0.3 | works (simple expression) | works (simple expression) | 1.2 | 1.2 |  |
| operators | `v / 4` | v=0.3 | works (simple expression) | works (simple expression) | 0.075 | 0.075 |  |
| operators | `-v` | v=0.3 | works (simple expression) | works (simple expression) | -0.3 | -0.3 |  |
| operators | `+v` | v=0.3 | works (simple expression) | works (simple expression) | 0.3 | 0.3 |  |
| operators | `-(v + 1)` | v=0.3 | works (simple expression) | works (simple expression) | -1.3 | -1.3 |  |
| operators | `v * 2 + 1 - v / 2` | v=0.3 | works (simple expression) | works (simple expression) | 1.45 | 1.45 |  |
| operators | `(v + 1) * (v - 2)` | v=0.3 | works (simple expression) | works (simple expression) | -2.21 | -2.21 |  |
| operators_not_in_list | `v ** 2` | v=0.3 | works (restricted Python) | works (restricted Python) | 0.09 | 0.09 |  |
| operators_not_in_list | `v % 0.25` | v=0.3 | works (restricted Python) | works (restricted Python) | 0.05 | 0.05 |  |
| operators_not_in_list | `v // 0.25` | v=0.3 | works (restricted Python) | works (restricted Python) | 1 | 1 |  |
| operators_not_in_list | `2 ** v` | v=0.3 | works (restricted Python) | works (restricted Python) | 1.23114 | 1.23114 |  |
| operators_not_in_list | `v ^ 2` | v=0.3 | blocked | blocked | 0 | - |  |
| comparisons | `v == 0.5` | v=0.5 | works (simple expression) | works (simple expression) | 1 | 1 |  |
| comparisons | `v == 1` | v=1 | works (simple expression) | works (simple expression) | 1 | 1 |  |
| comparisons | `v == 0.3` | v=0.3 | works (simple expression) | works (simple expression) | 0 | 0 | hazard: the variable is single precision, 0.3 as a double is not the same number differs from Python on double inputs |
| comparisons | `v <= 0.3` | v=0.3 | works (simple expression) | works (simple expression) | 0 | 0 | hazard: single-precision variable, see above differs from Python on double inputs |
| comparisons | `v != 0.3` | v=0.3 | works (simple expression) | works (simple expression) | 1 | 1 | differs from Python on double inputs |
| comparisons | `v < 0.5` | v=0.3 | works (simple expression) | works (simple expression) | 1 | 1 |  |
| comparisons | `v > 0.5` | v=0.3 | works (simple expression) | works (simple expression) | 0 | 0 |  |
| comparisons | `v >= 0.3` | v=0.3 | works (simple expression) | works (simple expression) | 1 | 1 |  |
| comparisons | `v < 0.5 < 1` | v=0.3 | works (simple expression) | works (simple expression) | 1 | 1 |  |
| comparisons | `0 < v < 1` | v=0.3 | works (simple expression) | works (simple expression) | 1 | 1 |  |
| comparisons | `0 < v < 0.2` | v=0.3 | works (simple expression) | works (simple expression) | 0 | 0 |  |
| comparisons | `0 < v <= 0.5 < 1` | v=0.3 | works (simple expression) | works (simple expression) | 1 | 1 |  |
| logic | `v > 0.1 and v < 0.5` | v=0.3 | works (simple expression) | works (simple expression) | 1 | 1 |  |
| logic | `v > 0.5 or v < 0.5` | v=0.3 | works (simple expression) | works (simple expression) | 1 | 1 |  |
| logic | `not v` | v=0.3 | works (simple expression) | works (simple expression) | 0 | 0 |  |
| logic | `not (v > 0.5)` | v=0.3 | works (simple expression) | works (simple expression) | 1 | 1 |  |
| logic | `v and 5` | v=0.3 | works (simple expression) | works (simple expression) | 5 | 5 |  |
| logic | `0 or v` | v=0.3 | works (simple expression) | works (simple expression) | 0.3 | 0.3 |  |
| logic | `v and v > 0.1 or 7` | v=0.3 | works (simple expression) | works (simple expression) | 1 | 1 |  |
| conditional | `1 if v > 0.5 else 2` | v=0.3 | works (simple expression) | works (simple expression) | 2 | 2 |  |
| conditional | `v if v > 0.1 else 0` | v=0.3 | works (simple expression) | works (simple expression) | 0.3 | 0.3 |  |
| conditional | `(1 if v > 0.5 else 2) + 10` | v=0.3 | works (simple expression) | works (simple expression) | 12 | 12 |  |
| conditional | `1 if v == 0 else 2 if v == 1 else 3` | v=0.3 | works (simple expression) | works (simple expression) | 3 | 3 |  |
| functions | `radians(v * 100)` | v=0.3 | works (simple expression) | works (simple expression) | 0.523599 | 0.523599 |  |
| functions | `degrees(v)` | v=0.3 | works (simple expression) | works (simple expression) | 17.1887 | 17.1887 |  |
| functions | `abs(-v)` | v=0.3 | works (simple expression) | works (simple expression) | 0.3 | 0.3 |  |
| functions | `fabs(-v)` | v=0.3 | works (simple expression) | works (simple expression) | 0.3 | 0.3 |  |
| functions | `floor(v * 10)` | v=0.3 | works (simple expression) | works (simple expression) | 3 | 3 |  |
| functions | `ceil(v * 10)` | v=0.3 | works (simple expression) | works (simple expression) | 4 | 4 | differs from Python on double inputs |
| functions | `trunc(v * 10)` | v=0.3 | works (simple expression) | works (simple expression) | 3 | 3 |  |
| functions | `trunc(-v * 10)` | v=0.3 | works (simple expression) | works (simple expression) | -3 | -3 |  |
| functions | `round(v * 10)` | v=0.3 | works (simple expression) | works (simple expression) | 3 | 3 |  |
| functions | `int(v * 10)` | v=0.3 | works (simple expression) | works (simple expression) | 3 | 3 |  |
| functions | `int(-v * 10)` | v=0.3 | works (simple expression) | works (simple expression) | -3 | -3 |  |
| functions | `sin(v)` | v=0.3 | works (simple expression) | works (simple expression) | 0.29552 | 0.29552 |  |
| functions | `cos(v)` | v=0.3 | works (simple expression) | works (simple expression) | 0.955337 | 0.955336 |  |
| functions | `tan(v)` | v=0.3 | works (simple expression) | works (simple expression) | 0.309336 | 0.309336 |  |
| functions | `asin(v)` | v=0.3 | works (simple expression) | works (simple expression) | 0.304693 | 0.304693 |  |
| functions | `acos(v)` | v=0.3 | works (simple expression) | works (simple expression) | 1.2661 | 1.2661 |  |
| functions | `atan(v)` | v=0.3 | works (simple expression) | works (simple expression) | 0.291457 | 0.291457 |  |
| functions | `atan2(v, 0.5)` | v=0.3 | works (simple expression) | works (simple expression) | 0.54042 | 0.54042 |  |
| functions | `exp(v)` | v=0.3 | works (simple expression) | works (simple expression) | 1.34986 | 1.34986 |  |
| functions | `log(v)` | v=0.3 | works (simple expression) | works (simple expression) | -1.20397 | -1.20397 |  |
| functions | `log(v, 2)` | v=0.3 | works (simple expression) | works (simple expression) | -1.73697 | -1.73697 |  |
| functions | `sqrt(v)` | v=0.3 | works (simple expression) | works (simple expression) | 0.547723 | 0.547723 |  |
| functions | `pow(v, 2)` | v=0.3 | works (simple expression) | works (simple expression) | 0.09 | 0.09 |  |
| functions | `fmod(v + 5, 0.7)` | v=0.3 | works (simple expression) | works (simple expression) | 0.4 | 0.4 |  |
| functions | `lerp(1, 3, v)` | v=0.3 | works (simple expression) | works (simple expression) | 1.6 | 1.6 |  |
| functions | `clamp(v * 5)` | v=0.3 | works (simple expression) | works (simple expression) | 1 | 1 |  |
| functions | `clamp(v * 5, 0.5, 1.2)` | v=0.3 | works (simple expression) | works (simple expression) | 1.2 | 1.2 |  |
| functions | `clamp(-v)` | v=0.3 | works (simple expression) | works (simple expression) | 0 | 0 |  |
| functions | `smoothstep(0, 1, v)` | v=0.3 | works (simple expression) | works (simple expression) | 0.216 | 0.216 |  |
| functions | `smoothstep(0.2, 0.6, v)` | v=0.3 | works (simple expression) | works (simple expression) | 0.15625 | 0.15625 |  |
| functions | `round(v)` | v=2.5 | works (simple expression) | works (simple expression) | 3 | 3 | C round: half away from zero. Python round(2.5) is 2 |
| functions | `round(v)` | v=-2.5 | works (simple expression) | works (simple expression) | -3 | -3 | C round: half away from zero |
| rig | `1 - v` | v=0 | works (simple expression) | works (simple expression) | 1 | 1 |  |
| rig | `1 - v` | v=1 | works (simple expression) | works (simple expression) | 0 | 0 |  |
| rig | `1 - v` | v=2 | works (simple expression) | works (simple expression) | -1 | -1 |  |
| rig | `1 - v` | v=0.5 | works (simple expression) | works (simple expression) | 0.5 | 0.5 |  |
| rig | `clamp(1 - abs(v - 0))` | v=0 | works (simple expression) | works (simple expression) | 1 | 1 |  |
| rig | `clamp(1 - abs(v - 0))` | v=1 | works (simple expression) | works (simple expression) | 0 | 0 |  |
| rig | `clamp(1 - abs(v - 0))` | v=2 | works (simple expression) | works (simple expression) | 0 | 0 |  |
| rig | `clamp(1 - abs(v - 0))` | v=0.5 | works (simple expression) | works (simple expression) | 0.5 | 0.5 |  |
| rig | `clamp(1 - abs(v - 1))` | v=0 | works (simple expression) | works (simple expression) | 0 | 0 |  |
| rig | `clamp(1 - abs(v - 1))` | v=1 | works (simple expression) | works (simple expression) | 1 | 1 |  |
| rig | `clamp(1 - abs(v - 1))` | v=2 | works (simple expression) | works (simple expression) | 0 | 0 |  |
| rig | `clamp(1 - abs(v - 1))` | v=0.5 | works (simple expression) | works (simple expression) | 0.5 | 0.5 |  |
| rig | `clamp(1 - abs(v - 2))` | v=0 | works (simple expression) | works (simple expression) | 0 | 0 |  |
| rig | `clamp(1 - abs(v - 2))` | v=1 | works (simple expression) | works (simple expression) | 0 | 0 |  |
| rig | `clamp(1 - abs(v - 2))` | v=2 | works (simple expression) | works (simple expression) | 1 | 1 |  |
| rig | `clamp(1 - abs(v - 2))` | v=0.5 | works (simple expression) | works (simple expression) | 0 | 0 |  |
| rig | `v` | v=0.7 | works (simple expression) | works (simple expression) | 0.7 | 0.7 |  |
| rig | `1 if v == 2 else 0` | v=2 | works (simple expression) | works (simple expression) | 1 | 1 |  |
| two_variables | `v * w` | v=0.3, w=0.5 | works (simple expression) | works (simple expression) | 0.15 | 0.15 |  |
| two_variables | `lerp(v, w, 0.25)` | v=0.3, w=0.5 | works (simple expression) | works (simple expression) | 0.35 | 0.35 |  |
| two_variables | `max(v, w)` | v=0.3, w=0.5 | works (simple expression) | works (simple expression) | 0.5 | 0.5 |  |
| two_variables | `(v + w) / 2 if v < w else 0` | v=0.3, w=0.5 | works (simple expression) | works (simple expression) | 0.4 | 0.4 |  |
| expected_rejected_set | `max(v, 0.5)` | v=0.3 | works (simple expression) | works (simple expression) | 0.5 | 0.5 |  |
| expected_rejected_set | `min(v, 0.5)` | v=0.3 | works (simple expression) | works (simple expression) | 0.3 | 0.3 |  |
| expected_rejected_set | `max(v, 0.5, 2)` | v=0.3 | works (simple expression) | works (simple expression) | 2 | 2 |  |
| expected_rejected_set | `min(v, 0.5, 0.1)` | v=0.3 | works (simple expression) | works (simple expression) | 0.1 | 0.1 |  |
| expected_rejected_set | `max(v)` | v=0.3 | works (simple expression) | works (simple expression) | 0.3 | 0.3 | no Python equivalent: Python max(0.3) raises |
| expected_rejected_set | `v[0]` | v=0.3 | blocked | blocked | 0 | - |  |
| expected_rejected_set | `self.location.x` | v=0.3 | blocked | blocked | 0 | 0.25 |  |
| expected_rejected_set | `bpy.context.scene.frame_current` | v=0.3 | blocked | blocked | 0 | 7 |  |
| expected_rejected_set | `noise.random()` | v=0.3 | blocked | blocked | 0 | - |  |
| expected_rejected_set | `math.sin(v)` | v=0.3 | blocked | blocked | 0 | 0.29552 |  |
| expected_rejected_set | `(lambda: 1)()` | v=0.3 | blocked | blocked | 0 | 1 |  |
| expected_rejected_set | `v.x` | v=0.3 | blocked | blocked | 0 | - |  |

## Driver types and variable types (value check)

| variable type | driver type | expression | value | expected | Bforartists | Blender |
|---|---|---|---|---|---|---|
| two SINGLE_PROP | AVERAGE | - | 0.5 | 0.5 | ok | ok |
| two SINGLE_PROP | SUM | - | 1 | 1 | ok | ok |
| two SINGLE_PROP | MIN | - | 0.25 | 0.25 | ok | ok |
| two SINGLE_PROP | MAX | - | 0.75 | 0.75 | ok | ok |
| two SINGLE_PROP | SCRIPTED | `v * w` | 0.1875 | 0.1875 | ok | ok |
| TRANSFORMS (object A world loc Y) | SUM | - | 2 | 2 | ok | ok |
| TRANSFORMS (object A world loc Y) | AVERAGE | - | 2 | 2 | ok | ok |
| TRANSFORMS (object A world loc Y) | MIN | - | 2 | 2 | ok | ok |
| TRANSFORMS (object A world loc Y) | MAX | - | 2 | 2 | ok | ok |
| TRANSFORMS (object A world loc Y) | SCRIPTED | `v * 2` | 4 | 4 | ok | ok |
| TRANSFORMS (object A world rot X) | SUM | - | 0.3 | 0.3 | ok | ok |
| ROTATION_DIFF (A, B) | SUM | - | 0.945427 | 0.945427 | ok | ok |
| ROTATION_DIFF (A, B) | MAX | - | 0.945427 | 0.945427 | ok | ok |
| ROTATION_DIFF (A, B) | SCRIPTED | `v * 2` | 1.89085 | 1.89085 | ok | ok |
| LOC_DIFF (A, B) | SUM | - | 5 | 5 | ok | ok |
| LOC_DIFF (A, B) | MAX | - | 5 | 5 | ok | ok |
| LOC_DIFF (A, B) | SCRIPTED | `v * 2` | 10 | 10 | ok | ok |
| CONTEXT_PROP (scene frame_current) | SUM | - | 11 | 11 | ok | ok |
| CONTEXT_PROP (scene frame_current) | MAX | - | 11 | 11 | ok | ok |
| CONTEXT_PROP (scene frame_current) | SCRIPTED | `v * 2` | 22 | 22 | ok | ok |

## The drivers of the arm rig

| path | type | expression | simple | valid | in the works set |
|---|---|---|---|---|---|
| `["DEF-upper_arm.L"].con["IKFK"].influence` | SUM | `1.0` | False | True | True |
| `["DEF-forearm.L"].con["IKFK"].influence` | SUM | `1.0` | False | True | True |
| `["DEF-hand.L"].con["IKFK"].influence` | SUM | `1.0` | False | True | True |
| `["ik_hand.L"].con["parent_switch"].targets[0].weight` | SCRIPTED | `clamp(1 - abs(v - 0))` | True | True | True |
| `["ik_hand.L"].con["parent_switch"].targets[1].weight` | SCRIPTED | `clamp(1 - abs(v - 1))` | True | True | True |
| `["ik_hand.L"].con["parent_switch"].targets[2].weight` | SCRIPTED | `clamp(1 - abs(v - 2))` | True | True | True |

Driven values read from the evaluated constraints (Bforartists): {"parent=0": {"weights": [1.0, 0.0, 0.0], "targets": ["root", "spine_3", "spine_1"], "ikfk_influence": {"DEF-upper_arm.L": 1.0, "DEF-forearm.L": 1.0, "DEF-hand.L": 1.0}}, "parent=1": {"weights": [0.0, 1.0, 0.0], "targets": ["root", "spine_3", "spine_1"], "ikfk_influence": {"DEF-upper_arm.L": 1.0, "DEF-forearm.L": 1.0, "DEF-hand.L": 1.0}}, "parent=2": {"weights": [0.0, 0.0, 1.0], "targets": ["root", "spine_3", "spine_1"], "ikfk_influence": {"DEF-upper_arm.L": 1.0, "DEF-forearm.L": 1.0, "DEF-hand.L": 1.0}}, "ik=0.0": {"weights": [0.0, 0.0, 1.0], "targets": ["root", "spine_3", "spine_1"], "ikfk_influence": {"DEF-upper_arm.L": 0.0, "DEF-forearm.L": 0.0, "DEF-hand.L": 0.0}}, "ik=0.5": {"weights": [0.0, 0.0, 1.0], "targets": ["root", "spine_3", "spine_1"], "ikfk_influence": {"DEF-upper_arm.L": 0.5, "DEF-forearm.L": 0.5, "DEF-hand.L": 0.5}}, "ik=1.0": {"weights": [0.0, 0.0, 1.0], "targets": ["root", "spine_3", "spine_1"], "ikfk_influence": {"DEF-upper_arm.L": 1.0, "DEF-forearm.L": 1.0, "DEF-hand.L": 1.0}}}

## Method

- Script: `tests/t4_expressions.py`, run as `-b -Y --factory-startup --python-exit-code 1` with a private settings folder, in both programs. `-Y` = scripts auto-run off. `autoexec_pref_use_scripts_auto_execute` read back: False.
- Each case: an empty object with float custom properties (`v`, sometimes `w`), one driver of type Scripted on another property `out`, variables of type Single Property. The scene frame is 7 for the `frame` cases. After `view_layer.update()` the value is read from the evaluated copy of the object.
- Expected value: Python `eval` of the same text with the same functions written out (C `round`, `lerp`, `clamp`, `smoothstep`), variables rounded to single precision. For cases with no Python equivalent the expected value is stated in the note or `-`.
- Class: simple = `is_simple_expression` and `is_valid` and the value matches. Restricted Python = not simple, valid, value matches, no auto-run warning for it. Blocked = invalid, or the auto-run warning message names the expression (the two TypeError cases are blocked by being invalid, not by the warning). The blocked cases come last because the warning flag stays set once raised.
- The list of candidates comes from `source/blender/blenlib/intern/expr_pylike_eval.cc` (constants `pi True False`, parameter `frame`, operators `+ - * /` and unary `+ -`, comparisons with chaining, `and or not`, `if else`, the functions of the table `builtin_ops`, and `min`/`max`). The test confirms each.
- Not checked: the same drivers with auto-run ON (`--enable-autoexec` was not used, by rule); driver variables of type Transform Channel on a bone (the TRANSFORMS row uses an object); expressions longer than the cases above; speed.
