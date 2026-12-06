"""The six drags of part 1 in the character's own frame, scaled by the leg length. numpy only (no bpy)."""
import os, sys, math
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from skel import unit
from drags import STEPS, smooth, sm_range
SIDES = "LR"

# ------------------------------------------------------------------ drags in a character frame
def character_frame(S):
    ix = S.idx
    fwd = np.zeros(3)
    for s in SIDES:
        d = S.P0[ix["toe_end_" + s]] - S.P0[ix["foot_" + s]]; d[2] = 0; fwd += d
    if np.linalg.norm(fwd) < 1e-6:   # no usable toe: use the direction the knees bend towards
        for s in SIDES:
            d = S.P0[ix["shin_" + s]] - (S.P0[ix["thigh_" + s]] + S.P0[ix["foot_" + s]]) / 2; d[2] = 0; fwd += d
    fwd = unit(fwd); up = np.array([0, 0, 1.0]); lat = np.cross(up, fwd)
    return fwd, lat, up

def make_drag_gen(S, name):
    """Same six drags as part 1 (drags.make_drag), in the character's own frame and scaled by the leg length."""
    ix = S.idx; P0 = S.P0
    fwd, lat, up = character_frame(S)
    sc = (P0[0][2] - min(P0[ix["foot_L"]][2], P0[ix["foot_R"]][2])) / 0.925
    fv = lambda x, y, z: x * lat + y * (-fwd) + z * up      # part 1 world axes: x lateral, y backwards, z up
    feet = [(ix[n], P0[ix[n]].copy()) for n in ("foot_L", "toe_L", "foot_R", "toe_R")]
    hand, sh = ix["hand_R"], ix["uarm_R"]
    arm_len = S.rest_len[(ix["uarm_R"], ix["farm_R"])] + S.rest_len[(ix["farm_R"], ix["hand_R"])]
    leg_len = S.rest_len[(ix["thigh_L"], ix["shin_L"])] + S.rest_len[(ix["shin_L"], ix["foot_L"])]
    t = np.linspace(0, 1, STEPS)
    S0 = P0[sh]; H0 = P0[hand]; u0 = H0 - S0; r0 = np.linalg.norm(u0); u0 = u0 / r0
    info = dict(arm_len=arm_len, leg_len=leg_len, rest_reach=r0, drag_scale=sc, fwd=fwd.tolist(), lat=lat.tolist())
    if name == "D1":
        v = unit(fv(0, -0.7, 0.7)); phi = (math.pi / 2) * smooth(t); r = r0 * (1 - 0.12 * smooth(t))
        tg = S0 + r[:, None] * (np.cos(phi)[:, None] * u0 + np.sin(phi)[:, None] * v)
        return feet, hand, tg, info
    if name == "D3":
        hz = -0.35 * sc * sm_range(t, 0, 0.5); hx = 0.18 * sc * sm_range(t, 0.4, 1.0)
        tg = P0[0] + hz[:, None] * up + hx[:, None] * lat
        return feet, 0, tg, info
    if name == "D5":
        hz = -0.12 * sc * (1 - np.cos(2 * math.pi * t)) / 2; hx = 0.08 * sc * np.sin(2 * math.pi * t)
        tg = P0[0] + hz[:, None] * up + hx[:, None] * lat
        hands = [(ix["hand_L"], P0[ix["hand_L"]].copy()), (ix["hand_R"], P0[ix["hand_R"]].copy())]
        return feet + hands, 0, tg, info
    raise ValueError(name)

