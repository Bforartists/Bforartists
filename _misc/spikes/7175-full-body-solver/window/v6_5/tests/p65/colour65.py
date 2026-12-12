"""V65: CIEDE2000 table of the marks against each other and against the user's theme (read from the build's factory theme). Sharma check of the dE code first."""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
from de2000 import de2000, lab
import math
OUT = sys.argv[sys.argv.index("--") + 1:][0]; os.makedirs(OUT, exist_ok=True)
def de_lab(l1, l2):   # same formula fed with Lab: monkey via a tiny shim
    import de2000 as D; o = D.lab; D.lab = lambda c: c
    try: return D.de2000(l1, l2)
    finally: D.lab = o
sharma = [((50.0, 2.6772, -79.7751), (50.0, 0.0, -82.7485), 2.0425), ((50.0, 3.1571, -77.2803), (50.0, 0.0, -82.7485), 2.8615), ((50.0, 2.5, 0.0), (50.0, 0.0, -2.5), 4.3065), ((60.2574, -34.0099, 36.2677), (60.4626, -34.1751, 39.4387), 1.2644)]
sh = [(round(de_lab(a, b), 4), ref) for a, b, ref in sharma]
sys.path.insert(0, (__import__("os").environ.get("PUPPET_WORK", ".") + "/window/v6_5/code"))
import puppet_window as PW
v3 = bpy.context.preferences.themes[0].view_3d; T = {k: tuple(getattr(v3, k)[:3]) for k in ("object_selected", "object_active", "bone_pose", "bone_pose_active", "bone_locked_weight")} if hasattr(v3, "bone_locked_weight") else {k: tuple(getattr(v3, k)[:3]) for k in ("object_selected", "object_active", "bone_pose", "bone_pose_active")}
M = PW.MARK_COLORS; res = dict(sharma_check=sh, marks={k: [round(c, 3) for c in v[:3]] for k, v in M.items()}, theme={k: [round(c, 4) for c in v] for k, v in T.items()})
res["pin_live_vs_recorded"] = de2000(M["pin_loc_live"], M["pin_loc_recorded"]); res["lock_live_vs_recorded"] = de2000(M["lock_stop_live"], M["lock_stop_recorded"])
res["pin_vs_lock"] = {"live": de2000(M["pin_loc_live"], M["lock_stop_live"]), "recorded": de2000(M["pin_loc_recorded"], M["lock_stop_recorded"]), "pin_live_vs_lock_recorded": de2000(M["pin_loc_live"], M["lock_stop_recorded"]), "pin_recorded_vs_lock_live": de2000(M["pin_loc_recorded"], M["lock_stop_live"])}
res["vs_theme"] = {tn: {mk: round(de2000(M[mk], tv), 1) for mk in ("pin_loc_live", "pin_loc_recorded", "lock_stop_live", "lock_stop_recorded")} for tn, tv in T.items()}
res["rotation_equals_location_colours"] = all(M["pin_rot_" + s] == M["pin_loc_" + s] and M["lock_rot_" + s] == M["lock_stop_" + s] for s in ("live", "recorded"))
res["old_v64"] = dict(pin_live_vs_rec=de2000((1.0, 0.55, 0.0), (0.90, 0.10, 0.12)), rot_live_vs_rec=de2000((0.16, 0.45, 1.0), (0.55, 0.10, 0.75)), lock_live_vs_rec=de2000((0.30, 0.85, 0.35), (0.05, 0.50, 0.15)))
res["hue_deg"] = {}
import colorsys
for k in ("lock_stop_live", "lock_stop_recorded", "pin_loc_live", "pin_loc_recorded"): res["hue_deg"][k] = round(colorsys.rgb_to_hsv(*M[k][:3])[0] * 360)
json.dump(res, open(os.path.join(OUT, "colour65.json"), "w"), indent=1, default=float); print("COL65", json.dumps(res, default=float))
