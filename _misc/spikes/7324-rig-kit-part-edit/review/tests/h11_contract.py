# SPDX-License-Identifier: GPL-2.0-or-later
"""Review H11: the part contract as data. (1) a part named like a shipped part takes the shipped part's variant id: what happens to the shipped Arm's finder and joint list;
(2) a newer version, a damaged JSON string, an unknown field: what the drop's reader, Make Part and Edit Part do; (3) the three shipped parts, the builder's four test parts and the
reviewer's four armatures validate. Headless, rv_parts.blend."""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rc import *
import copy, traceback
import bfa_rigging
from bfa_rigging import contract as C, drop, limb, tube, guess, build as B, partedit as P
bfa_rigging.register()
out = {}
PARTS = os.path.join(os.path.dirname(bfa_rigging.__file__), "parts.blend")

# ---------------------------------------------------------------- (1) a part named "Arm"
shipped = drop.read_definition_from_file(PARTS, "Part Arm")
f_ship = copy.deepcopy(limb.FINDERS["arm"]); s_ship = copy.deepcopy(tube.SPECS["arm"])
fin = bpy.data.objects["rv_finger"]
fin.name = "Arm"
c = C.guess_from_armature(fin, "Arm")
c["id"] = C.slug(c["name"]); c["variants"][0]["id"] = c["id"]          # what mark_as_part does
C.write(fin, c)
drop._defs.clear(); C.activate(c)          # Mark as Part
step = {}
d1 = drop.read_definition_from_file(PARTS, "Part Arm")          # the shipped Arm dragged next: read again (cache cleared), activated again
step["after_shipped_reread"] = tube.SPECS["arm"]["landmarks"]
d2 = drop.definition_from_object(fin, "local")                     # the artist's "Arm" dragged: activated again
step["after_local_drag"] = tube.SPECS["arm"]["landmarks"]
d3 = drop.read_definition_from_file(PARTS, "Part Arm")          # the shipped Arm dragged again: from the cache, NOT activated again
step["after_shipped_again_cached"] = tube.SPECS["arm"]["landmarks"]
step["finder_length_shipped"] = f_ship["length_expected"]
step["finder_length_now"] = limb.FINDERS["arm"]["length_expected"]
step["variant_ids"] = dict(local=c["id"], shipped=[v["id"] for v in shipped["contract"]["variants"]])
# what the drop does next with the shipped Arm: the default shape names its joints from tube.SPECS, the recipe build wants shoulder/elbow/wrist/hand_tip
g = guess.default_guess("arm", Vector((0, 0, 1)), Vector((1, 0, 0)), Vector((0, 0, 1)), 0.7)
lm = {n: p for n, p, _s in g["joints"]}
step["default_guess_joints"] = list(lm)
try:
    rep = B.build_part(d3["recipes"]["arm"], lm, side="L", variant="arm", name="Shipped after collision")
    step["shipped_build"] = "built: %d bones" % len(rep["bones"])
except Exception as ex:
    step["shipped_build"] = "FAILED %s: %s" % (type(ex).__name__, str(ex)[:160])
out["name_collision"] = step
print("COLLISION", json.dumps(step)[:900])

# ---------------------------------------------------------------- (2) version, damaged JSON, unknown field
wing = bpy.data.objects["rv_wing"]
cw = C.guess_from_armature(wing)
rob = {}


def attempt(label, fn):
    try:
        r = fn()
        rob[label] = "ok" + ("" if r is None else ": %s" % str(r)[:120])
    except Exception as ex:
        rob[label] = "%s: %s" % (type(ex).__name__, str(ex)[:160])


cw2 = copy.deepcopy(cw); cw2["future_field"] = {"x": 1}; cw2["variants"][0]["joints"][0]["future_joint_field"] = 3
C.write(wing, cw2)
attempt("unknown field: read keeps it", lambda: "future_field" in C.read(wing) and "future_joint_field" in C.read(wing)["variants"][0]["joints"][0])
attempt("unknown field: drop definition", lambda: drop.definition_from_object(wing)["kind"])
attempt("unknown field: Part Edit opens and Done writes it back", lambda: (P.begin(bpy.context, wing), P.done(bpy.context), "future_field" in C.read(wing))[-1])
wing["bfa_rigging_part_version"] = 2
attempt("newer version: drop definition (the drop operator reports it as 'Rig part: ...')", lambda: drop.definition_from_object(wing))
attempt("newer version: Make Part / Edit Part (partedit.begin)", lambda: P.begin(bpy.context, wing))
P.end_session(quiet=True)
wing["bfa_rigging_part_version"] = 1
wing["bfa_rigging_part"] = '{"version": 1, "name": "x", "variants": [ {'
attempt("damaged JSON: drop definition", lambda: drop.definition_from_object(wing))
attempt("damaged JSON: Make Part / Edit Part (partedit.begin)", lambda: P.begin(bpy.context, wing))
P.end_session(quiet=True)
wing["bfa_rigging_part"] = json.dumps(dict(cw, builder=dict(kind="graph", payload={})))
attempt("graph builder: validate", lambda: C.validate(C.read(wing), wing.data))
out["robustness"] = rob
print("ROBUST", json.dumps(rob, indent=0)[:2000])

# ---------------------------------------------------------------- (3) every part validates
val = {}
for nm_ in ("Part Arm", "Part Leg", "Part Spine"):
    dd = drop.read_definition_from_file(PARTS, nm_)
    e, w = C.validate(dd["contract"])
    val[nm_] = dict(errors=e, warnings=w, variants=[v["id"] for v in dd["contract"]["variants"]])
for f, o in (("test_part_arm.blend", "Arm FKIK"), ("test_part_tail.blend", "Tail Six"), ("test_part_torso.blend", "Torso Simple"), ("test_part_leg_rigify.blend", "Leg Rigify L")):
    with bpy.data.libraries.load(wblend(f), link=False) as (src, dst):
        dst.objects = [o]
    ob = dst.objects[0]
    e, w = C.validate(C.read(ob), ob.data)
    val[o] = dict(errors=e, warnings=w)
for o in ("rv_hindleg", "rv_neck"):
    ob = bpy.data.objects[o]
    e, w = C.validate(C.guess_from_armature(ob), ob.data)
    val[o + " (first guess)"] = dict(errors=e, warnings=w)
out["validate"] = val
print("VALIDATE", json.dumps(val)[:1500])
write_json("h11_contract.json", out)
