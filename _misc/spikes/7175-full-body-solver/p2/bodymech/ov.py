"""Per-rig overrides for the Body Mechanics file (merged into overrides.OVERRIDES by kw.py; overrides.py itself is untouched).
Jack Controls (bodymech) and Jill Controls (bodymech3) are the same generated Rigify rig (same bone names), so one table.
bodymech2 (metarig_jack, plain skeleton) needs none."""
import os
FK = "stretch or bendy"
_common = dict(
    ctrl={
        "hips": ("torso", "hierarchy"), "spine1": ("hips", "fewer controls than joints"), "spine2": ("chest", "fewer controls than joints"),
        "spine3": ("chest", "fewer controls than joints"),
        "uarm_L": ("upper_arm_fk.L", FK), "farm_L": ("forearm_fk.L", FK), "hand_L": ("hand_fk.L", FK),
        "thigh_L": ("thigh_fk.L", FK), "shin_L": ("shin_fk.L", FK), "foot_L": ("foot_fk.L", FK),
        "uarm_R": ("upper_arm_fk.R", FK), "farm_R": ("forearm_fk.R", FK), "hand_R": ("hand_fk.R", FK),
        "thigh_R": ("thigh_fk.R", FK), "shin_R": ("shin_fk.R", FK), "foot_R": ("foot_fk.R", FK),
    },
    why={"hips": "torso carries the whole body (the spine chain and the thigh parents hang off it); the guesser stopped at tweak_spine",
         "spine1": "only the torso, hips and chest controls exist for the spine; tweak_spine.* are small local tweaks",
         "uarm_L": "the guesser stopped at the tweak control (custom shape); the FK control is the one that moves the limb"},
)
OV = {"bodymech": _common, "bodymech3": _common}
