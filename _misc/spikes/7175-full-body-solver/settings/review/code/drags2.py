"""Drags D1..D5 (+D6 skipped) in the character's own frame, scaled by leg length. numpy only.
Copy of p2/drags_gen.py with D2 (over-reach) and D4 (tiny moves) added, same definitions as drags.py of the spike."""
import os, sys, math
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, "p2"))
from skel import unit
from drags import STEPS, smooth, sm_range
from drags_gen import character_frame
SIDES = "LR"

def make_drag_gen2(S, name):
    ix = S.idx; P0 = S.P0
    fwd, lat, up = character_frame(S)
    sc = (P0[0][2] - min(P0[ix["foot_L"]][2], P0[ix["foot_R"]][2])) / 0.925
    fv = lambda x, y, z: x * lat + y * (-fwd) + z * up
    feet = [(ix[n], P0[ix[n]].copy()) for n in ("foot_L", "toe_L", "foot_R", "toe_R")]
    hand, sh = ix["hand_R"], ix["uarm_R"]
    arm_len = S.rest_len[(ix["uarm_R"], ix["farm_R"])] + S.rest_len[(ix["farm_R"], ix["hand_R"])]
    leg_len = S.rest_len[(ix["thigh_L"], ix["shin_L"])] + S.rest_len[(ix["shin_L"], ix["foot_L"])]
    t = np.linspace(0, 1, STEPS)
    S0 = P0[sh]; H0 = P0[hand]; u0 = H0 - S0; r0 = np.linalg.norm(u0); u0 = u0 / r0
    info = dict(arm_len=arm_len, leg_len=leg_len, rest_reach=r0, drag_scale=sc, fwd=fwd.tolist(), lat=lat.tolist())
    if name == "D1":
        v = unit(fv(0, -0.7, 0.7)); phi = (math.pi / 2) * smooth(t); r = r0 * (1 - 0.12 * smooth(t))
        return feet, hand, S0 + r[:, None] * (np.cos(phi)[:, None] * u0 + np.sin(phi)[:, None] * v), info
    if name in ("D2", "D4"):
        o = unit(u0 + fv(0, -0.5, 0))
        if name == "D2":
            e = 4.0 * arm_len - r0
            tg = H0 + o[None] * (e * (1 - np.cos(2 * math.pi * t)) / 2)[:, None]
        else:
            tg = H0 + o[None] * (1e-4 * sc * np.arange(STEPS))[:, None]
        return feet, hand, tg, info
    if name in ("D3", "D3s"):      # D3s = shallower crouch (0.22 instead of 0.35 of the 0.925 m leg scale), added in this work
        hz = (-0.35 if name == "D3" else -0.22) * sc * sm_range(t, 0, 0.5); hx = 0.18 * sc * sm_range(t, 0.4, 1.0)
        return feet, 0, P0[0] + hz[:, None] * up + hx[:, None] * lat, info
    if name == "D5":
        hz = -0.12 * sc * (1 - np.cos(2 * math.pi * t)) / 2; hx = 0.08 * sc * np.sin(2 * math.pi * t)
        tg = P0[0] + hz[:, None] * up + hx[:, None] * lat
        hands = [(ix["hand_L"], P0[ix["hand_L"]].copy()), (ix["hand_R"], P0[ix["hand_R"]].copy())]
        return feet + hands, 0, tg, info
    raise ValueError(name)
