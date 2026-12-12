# SPDX-License-Identifier: GPL-2.0-or-later
"""Writes the recipes of round 4 of #7178 into ../recipes: spine.json (new), leg.json (from the engine trial's leg, see below) and adds the
"finder" block (the part's own limits for the limb finder: radius_min, radius_max, length_expected, jump, ...) to arm, chain2 and chain3.
Plain Python, no Blender. Run: python make_recipes.py   (from anywhere)

What was dropped from the engine trial's leg: nothing of the bones or constraints. Its landmarks heel and ball are DERIVED here from the
four points the finder gives (hip, knee, ankle, toe tip): ball = 72 % of the way from ankle to toe tip, heel = 5 cm behind the ankle,
both put on the ground plane (z = 0 of the rig) for the foot-roll pivots. The finder cannot see a heel or a ball; a foot that does not
stand on z = 0 gets roll pivots on that plane (documented limit, FINDINGS).
"""
import json, os, copy
HERE = os.path.dirname(os.path.abspath(__file__))
REC = os.path.join(os.path.dirname(HERE), "bfa_rigging", "recipes")
ENGINE = os.path.join(HERE, "engine_leg.json")        # copy of the engine trial's leg recipe (read-only source, kept next to this script)


def dump(name, d):
    with open(os.path.join(REC, name + ".json"), "w") as fh:
        json.dump(d, fh, indent=1)


ARM_FINDER = dict(kind="limb", radius_min=0.0, radius_max=0.12, length_expected=0.70, jump=1.8, jump_down=0.0, step_limit=1.5, min_frac=0.7, short_frac=0.8,
                  max_frac=1.3, hand_frac=0.279, elbow_frac=0.545, bend_hint=[0.0, 1.0, 0.0], side="auto", max_patch_fraction=0.7)
LEG_FINDER = dict(kind="limb", radius_min=0.0, radius_max=0.14, length_expected=1.0, jump=1.35, jump_down=0.0, step_limit=1.5, min_frac=0.85, short_frac=0.8,
                  max_frac=1.3, hand_frac=0.2, elbow_frac=0.5, bend_hint=[0.0, -1.0, 0.0], side="auto", max_patch_fraction=0.45)
SPINE_FINDER = dict(kind="trunk", radius_min=0.05, radius_max=0.30, length_expected=0.55, jump=2.4, jump_down=1.3, step_limit=1.6, min_frac=0.55, max_frac=1.6,
                    bend_hint=[0.0, 1.0, 0.0], side="C", max_patch_fraction=0.95)

# --- arm, chain2, chain3: the finder block
for n in ("arm", "chain2", "chain3"):
    p = os.path.join(REC, n + ".json")
    r = json.load(open(p))
    r["finder"] = ARM_FINDER
    if n == "arm":      # round 4 review: the IK hand and pole ride with the shoulder socket (they were on the root bone: turning the chest left the hand behind)
        for b in r["bones"]:
            if b["name"] in ("ik_arm_pole{s}", "ik_hand{s}"):
                b["parent"] = "@shoulder"
    dump(n, r)

# --- spine
bones = [
    dict(name="root", shared=True, head="ground(pelvis)", tail="ground(pelvis) + V(0,0.1,0)", parent=None, x="wx", coll="Controls"),
    dict(name="spine_hips{s}", head="pelvis", tail="spine_1", parent="@base", deform=True, x="wx", coll="FK"),
    dict(name="spine_1{s}", head="spine_1", tail="spine_2", parent="spine_hips{s}", connect=True, deform=True, x="wx", coll="FK"),
    dict(name="spine_2{s}", head="spine_2", tail="chest", parent="spine_1{s}", connect=True, deform=True, x="wx", coll="FK"),
    dict(name="spine_chest{s}", head="chest", tail="neck_base", parent="spine_2{s}", connect=True, deform=True, x="wx", coll="FK"),
]
SOCK = [("SOCK-shoulder.L{s}", "sock_shoulder_L", "V(0.03,0,0)", "spine_chest{s}", "limb_root", "L", [1, 0, 0]),
        ("SOCK-shoulder.R{s}", "sock_shoulder_R", "V(-0.03,0,0)", "spine_chest{s}", "limb_root", "R", [-1, 0, 0]),
        ("SOCK-hip.L{s}", "sock_hip_L", "V(0,0,-0.03)", "spine_hips{s}", "leg_root", "L", [0, 0, -1]),
        ("SOCK-hip.R{s}", "sock_hip_R", "V(0,0,-0.03)", "spine_hips{s}", "leg_root", "R", [0, 0, -1]),
        ("SOCK-neck{s}", "sock_neck", "V(0,0,0.03)", "spine_chest{s}", "head_root", "C", [0, 0, 1])]
for n, lm, off, par, kind, side, d in SOCK:
    bones.append(dict(name=n, head=lm, tail="%s + %s" % (lm, off), parent=par, x="wx", coll="Sockets"))
spine = dict(
    part="spine", format=2,
    doc="Spine v3 (round 4 of #7178): hips, two spine bones and a chest, all FK and deforming directly, plus five socket bones (shoulders, hips, neck) in the "
        "collection Sockets. The socket bones carry bfa_rig_socket (kind), bfa_rig_socket_side and bfa_rig_socket_dir: other parts plug into them.",
    landmarks=["pelvis", "spine_1", "spine_2", "chest", "neck_base", "sock_shoulder_L", "sock_shoulder_R", "sock_hip_L", "sock_hip_R", "sock_neck"],
    sockets={"base": "parent of the hips bone (the shared root bone when there is no socket)"},
    derive={"wx": "V(1,0,0)"},
    bones=bones, constraints=[], checks={"deform_rest": True},
    description=dict(
        doc="Spine: hips, two spine bones and a chest. Each bone is its own deform bone.", kind="spine", side="C", collection="Spine", body="spine_hips{s}",
        controls=[dict(bone=b, joint=j, deform=b, index=i, takes="rot", role="joint") for i, (b, j) in enumerate(
            [("spine_hips{s}", "hips"), ("spine_1{s}", "spine1"), ("spine_2{s}", "spine2"), ("spine_chest{s}", "chest")])]),
    sockets_out=[dict(bone=n, kind=kind, offset=[0, 0, 0], side=side, dir=d, doc="a %s socket of the spine" % kind) for n, lm, off, par, kind, side, d in SOCK],
    finder=SPINE_FINDER)
dump("spine", spine)

# --- leg: the engine trial's leg recipe, with derived heel and ball, a description, a plug and the finder block
leg = json.load(open(ENGINE))
leg["landmarks"] = ["hip", "knee", "ankle", "toe_tip"]
d0 = leg["derive"]
d1 = {"foot_fwd": "norm(ground(toe_tip) - ground(ankle))", "ball": "lerp(ankle, toe_tip, 0.72)", "heel": "ankle - foot_fwd * 0.05"}
d1.update(d0)
leg["derive"] = d1
leg["doc"] = leg["doc"] + " Round 4 of #7178: heel and ball are derived from hip, knee, ankle and toe tip (see tools/make_recipes.py); description, plug and finder block added."
leg["description"] = dict(
    doc="the rig description of the leg part (anim-rig-08, version 1).", kind="leg", side="{S}", collection="Leg.{S}", pin="ik_foot{s}",
    switch=dict(bone="ik_foot{s}", path="[\"ik\"]", fk=0.0, reset=1.0, only="driver"),
    controls=[
        dict(bone="fk_thigh{s}", joint="hip", deform="DEF-thigh{s}", index=0, takes="rot", mode="fk", role="joint"),
        dict(bone="fk_shin{s}", joint="knee", deform="DEF-shin{s}", index=1, takes="rot", mode="fk", role="joint"),
        dict(bone="fk_foot{s}", joint="ankle", deform="DEF-foot{s}", index=2, takes="rot", mode="fk", role="joint"),
        dict(bone="ik_foot{s}", joint="ankle", deform="DEF-foot{s}", index=2, takes="both", mode="ik", role="joint", ik_target="ik_foot_m{s}"),
        dict(bone="ik_leg_pole{s}", joint="knee", deform="DEF-shin{s}", index=1, takes="loc", mode="ik", role="pole")],
    plug="leg_root")
leg["sockets_out"] = []
leg["finder"] = LEG_FINDER
dump("leg", leg)
print("recipes written:", sorted(os.listdir(REC)))
