"""item 1 re-measurement: Ctrl 30 deg clockwise sweep, Alt +-80 px / +-30 deg sweep, on perspective (12 cameras) or orthographic (P_ORTHO=1: 6 axis + 3q cameras + a rolled one) cameras.
env P_KIND plain|rigify|tentacle, P_MAP new|old, P_ORTHO=0|1. out json: ctrl_<kind>_<map>_<persp|ortho>.json"""
import sys, os, json, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, bpy
import lib1
from lib1 import *
A = sys.argv[sys.argv.index("--") + 1:]; OUT = A[0]; KIND = os.environ.get("P_KIND", "plain"); MAPMODE = os.environ.get("P_MAP", "new"); ORTHO = os.environ.get("P_ORTHO") == "1"
L = lib1.setup(KIND, OUT); S, V57, PW, C, R = L.S, L.V57, L.PW, L.C, L.R
if MAPMODE in ("new", "old") and hasattr(V57, "SCREEN_ROT"): V57.SCREEN_ROT[0] = (MAPMODE == "new")   # P_MAP=env: leave it to the PUPPET_ROT_MAP environment variable (v6.2 code has no SCREEN_ROT)
import ev61
CAMS = [("front", 0, 6), ("back", 180, 6), ("left", 90, 6), ("right", 270, 6), ("3q front-left", 45, 6), ("3q front-right", 315, 6), ("3q back-left", 135, 6), ("3q back-right", 225, 6), ("top", 0, 80), ("bottom", 0, -80), ("3q high", 40, 35), ("3q low back", 220, -30)]
roll = {}
if ORTHO: CAMS = [("front", 0, 0), ("left", 90, 0), ("back", 180, 0), ("top", 0, 90), ("bottom", 0, -90), ("3q front-left", 45, 20), ("3q low back", 220, -30), ("front roll25", 0, 6)]; roll = {"front roll25": 25.0}
BONES = {"plain": [("LeftArm", "LeftForeArm"), ("RightArm", "RightForeArm"), ("LeftForeArm", "LeftHand"), ("LeftUpLeg", "LeftLeg"), ("RightLeg", "RightFoot"), ("Spine", "Spine1"), ("Spine1", "Spine2"), ("Neck", "Head"), ("Head", "HeadTop_End")],
         "rigify": [("uarm_L", "farm_L"), ("uarm_R", "farm_R"), ("farm_L", "hand_L"), ("thigh_L", "shin_L"), ("shin_R", "foot_R"), ("spine1", "spine2"), ("spine2", "spine3"), ("neck", "head"), ("head", "head_end")],
         "tentacle": [("t03", "t04"), ("t05", "t06"), ("t07", "t08"), ("t09", "t10"), ("t11", "t12")]}[KIND]
if os.environ.get("P_CAMSEL"): CAMS = [c for c in CAMS if c[0] in os.environ["P_CAMSEL"].split(",")]
rows = []
print("C1B start", KIND, MAPMODE, ORTHO, flush=True)
for cname, yaw, pitch in CAMS:
    cam = Cam(yaw, pitch, ortho=ORTHO, roll=roll.get(cname, 0.0)); region, rv3d = install(cam); ctx = ev61.Ctx(L.G, region, rv3d)
    for (jb, cb) in BONES:
        J = S.idx[jn(jb)]; c = S.idx[jn(cb)]
        for how in ("dot", "skin"):
            for modname, kw in (("ctrl", dict(ctrl=True)), ("alt", dict(alt=True))):
                for sgn in ((1, -1) if modname == "alt" else (1,)):
                    restore(); P0 = Pj(); D0 = Dj(); cpx = cam.px(P0[J])[0]
                    if how == "dot": press = cpx.copy()
                    else:
                        press = skin_pixel(cam, J, c)
                        if press is None: rows.append(dict(cam=cname, bone=jb, how=how, mod=modname, skip="no skin pixel")); continue
                        press = np.array(press)
                    bone_scr = cam.px(P0[c])[0] - cpx; blen = float(np.linalg.norm(bone_scr)); axis = unit(P0[c] - P0[J]); cosv = float(axis @ cam.view)
                    if modname == "ctrl": path = sweep_events(cpx, press, 30.0)
                    elif abs(cosv) < 0.85:
                        perp = np.array([-bone_scr[1], bone_scr[0]]) / max(blen, 1e-9); path = [press + perp * sgn * 80.0 * k / 20 for k in range(1, 21)]
                    else: path = sweep_events(cpx, press, 30.0 * sgn)
                    res = drive(ctx, press, path, **kw)
                    if "error" in res: rows.append(dict(cam=cname, bone=jb, how=how, mod=modname, error=res["error"])); continue
                    P1 = Pj(); D1 = Dj()
                    row = dict(cam=cname, bone=jb, how=how, mod=modname, sgn=sgn, surface=res["surface"], kind=res["mode"], bone_px=round(blen, 1), cos_view=round(cosv, 2), moved_mm=round(float(np.linalg.norm(P1 - P0, axis=1).max() * 1e3), 1),
                               hinge=bool(S.is_hinge[J]), ball=bool(S.kind_ball[J]))
                    try: sj = int(res["op"].d.surf.J); row["surfJ"] = S.names[sj].split(":")[-1]; row["redirect"] = (sj != J)
                    except Exception: row["surfJ"] = None; row["redirect"] = False
                    row["lo"] = [round(float(x), 2) for x in S.lo[J]]; row["hi"] = [round(float(x), 2) for x in S.hi[J]]
                    cw, _ = screen_cw(cam, P0, P1, J, c); row["cw_bone_deg"] = None if cw is None else round(cw, 1); row["cw_orient_deg"] = round(orient_cw(cam, D0, D1, J), 1)
                    if modname == "alt":
                        tw = V57.twist_about_axis_deg(S, D0[J], D1[J], J); row["twist_deg"] = round(tw, 1)
                        ax = D0[J] @ S.Q[J][:, 1]; ax = unit(ax); q0 = -(cam.view - (cam.view @ ax) * ax); q0 = unit(q0)
                        Mq = D1[J] @ D0[J].T; row["via_lever"] = False
                        try:
                            cj = res["op"].d.surf.Cj
                            if abs(tw) < 2.0 and cj is not None and cj != J:      # J itself holds (Rigify spine1: its range is taken by the chain above): the section above turns about J's axis; judge the direction by that
                                twl = V57.twist_about_axis_deg(S, D0[J], D1[cj], J); row["twist_lever_deg"] = round(twl, 1)
                                if abs(twl) >= 2.0: Mq = D1[cj] @ D0[cj].T; row["via_lever"] = True
                        except Exception: pass
                        q1 = Mq @ q0; mv = cam.px(P0[J] + q1 * 0.1)[0] - cam.px(P0[J] + q0 * 0.1)[0]
                        row["asked_deg"] = None
                        if abs(cosv) < 0.85: row["near_side_follows_mouse"] = bool(np.dot(mv, perp * sgn) > 0)
                        else:
                            co = row["cw_orient_deg"]
                            if row["via_lever"]: co = orient_cw(cam, D0, D1, res["op"].d.surf.Cj)
                            row["clockwise_ok"] = bool(co * sgn > 0)
                        try: row["angle_asked_deg"] = round(float(np.degrees(res["op"].d.surf_angles[-1])) if False else float(res["op"].d.surf_angles[-1]), 1)
                        except Exception: pass
                    if modname == "alt" and abs(row["twist_deg"]) < 2.0:      # probe: 3 x the travel (or 90 deg of sweep): hinge / limit (stays zero) or just a small demand
                        restore(); P0b = Pj(); D0b = Dj()
                        path2 = [press + perp * sgn * 240.0 * k / 40 for k in range(1, 41)] if abs(cosv) < 0.85 else sweep_events(cpx, press, 90.0 * sgn, steps=60)
                        drive(ctx, press, path2, **kw); D1b = Dj(); row["twist_probe_deg"] = round(V57.twist_about_axis_deg(S, D0b[J], D1b[J], J), 1); row["moved_probe_mm"] = round(float(np.linalg.norm(Pj() - P0b, axis=1).max() * 1e3), 1)
                    rows.append(row)
    print("C1B camera done", cname, flush=True)
dump(dict(kind=KIND, map=MAPMODE, ortho=ORTHO, rows=rows, extra=[]), os.path.join(OUT, "ctrl_%s_%s_%s.json" % (KIND, MAPMODE, "ortho" if ORTHO else "persp")))
print("C1B DONE", len(rows), flush=True)
