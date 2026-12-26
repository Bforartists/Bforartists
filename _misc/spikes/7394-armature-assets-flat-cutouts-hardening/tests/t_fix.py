# SPDX-License-Identifier: GPL-2.0-or-later
"""The fix round's points that need no window: the head of a quadruped drawn apart, both legs in one piece, the asked bend of a one-piece arm, side names before a spine."""
import sys, os
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from flib import *
register()
N = Vector((0, -1, 0))


def res(name, ok, **kw):
    print("RES", "PASS" if ok else "FAIL", name, kw, flush=True)


def drop_at(kind, p):
    return state(defn(dict(arm="Part Arm", leg="Part Leg", spine="Part Spine")[kind]), kind, p + N * 20.0, -N)


def mid(ob):
    return sum((ob.matrix_world @ Vector(c) for c in ob.bound_box), Vector()) / 8


# the head drawn apart
open_case("new", "quadruped")
bpy.data.objects["head"].location += Vector((0.17, 0, 0.1))
bpy.context.view_layer.update()
st = drop_at("spine", mid(bpy.data.objects["body"]))
m = st.get("flat")
res("apart head offered, not taken", m is not None and m.get("apart") == ["head"] and "head" not in m["chosen"], apart=m and m.get("apart"), chosen=m and m["chosen"], text=st.get("guess", {}).get("text"))
if m:
    A.begin_drop(bpy.context, st, defn("Part Spine"))
    FU.click(bpy.context, mid(bpy.data.objects["head"]) + N * 20.0, -N)
    res("one click takes it in, on the last spine bone", "head" in m["chosen"] and "head" in m["slots"][-1] and "head" not in m["slots"][0], slots=m["slots"])
    FU.click(bpy.context, mid(bpy.data.objects["head"]) + N * 20.0, -N)
    res("a second click takes it out", "head" not in m["chosen"], chosen=m["chosen"])
    A.end_session(bpy.context)

# both legs in one piece, on the real characters that have it
for case in ("real10", "real11"):
    open_blend(os.path.join(os.path.dirname(W), "shared_input", "cc0_cutouts", "characters", case, case + ".blend"))
    T = json.load(open(bpy.data.filepath[:-6] + ".json"))
    J = [Vector(v["co"]) for v in T["limbs"]["leg.L"]["joints"].values()]
    st = drop_at("leg", J[0].lerp(J[1], .7) if case == "real10" else J[1].lerp(J[2], .5))
    res(case + ": both legs in one piece is said", st.get("flat") is None and "both legs are one piece" in str(st.get("flat_refused")), reason=st.get("flat_refused"))

# a one-piece arm asks for its elbow
T = open_blend(os.path.join(W, "blend", "simple", "flat_image_onepiece.blend")) or json.load(open(os.path.join(W, "blend", "simple", "flat_image_onepiece.json")))
J = [Vector(v) for v in T["joints"]["arm.L"].values()]
st = drop_at("arm", J[0].lerp(J[1], .5))
m = st.get("flat")
res("one-piece arm: the elbow is asked", m is not None and 1 in m["ask"], ask=m and m["ask"], pieces=m and m["chosen"])

# sides before a spine, away from the world origin
T = open_case("simple", "flat_image")
for o in bpy.context.scene.objects:
    if o.type == 'MESH' and o.parent is None:
        o.location.x += 7.0
bpy.context.view_layer.update()
names = {}
for limb in ("leg.L", "leg.R", "arm.L", "arm.R"):
    J = [Vector(v) + Vector((7.0, 0, 0)) for v in T["joints"][limb].values()]
    st = drop_at("leg" if limb.startswith("leg") else "arm", J[0].lerp(J[1], .5))
    names[limb] = A.part_from_state(st, defn("Part Leg" if limb.startswith("leg") else "Part Arm"))["label"] if st.get("flat") else st.get("reason")
res("side names by the character's middle", all(v.endswith(k[-2:]) for k, v in names.items()), names=names)
