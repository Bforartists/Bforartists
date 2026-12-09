import json, os
H = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
def c(bone, ch, ax, amt): return {"bone": bone, "channel": ch, "axis": ax, "amount": amt}
def loc(b, ax, a): return c(b, "location", ax, a)
def rot(b, ax, a): return c(b, "rotation", ax, a)
def P(path, v): return {"path": path, "value": v}
G = '["RGC_Armature_GrupsProps"][0]["%s"]'
def cfg(id_, arm, variants): return {"id": id_, "armature": arm, "meshes": None, "n_controls": None, "variants": variants}
out = {}

# leg_single
out["rigcreator__leg_single"] = cfg("rigcreator__leg_single", "RC RIG LEG Single", [
 {"name": "ik", "drag": 0, "set": [], "controls": [
   loc("cont_ik_thigh.L.003", "Y", -0.0587), loc("cont_ik_thigh.L.003", "Z", -0.138),   # foot target up 0.15 m (world)
   rot("cont_ik_thigh.L.003", "X", 25), loc("cont_ik_thigh.L.004", "X", 0.1), rot("FKtoe.L.001", "X", 30)]},
 {"name": "fk", "drag": 0, "set": [], "note": "leg_single has no FK controls for thigh, shin, foot; only the toe is FK",
  "controls": [rot("FKtoe.L.001", "X", 30)]}])

# hand_realistic (FK only)
hc = [rot("FKforearm.L.001", "X", 30), rot("FKforearm.L.002", "X", 20)]
for n in ("01", "02", "03", "04"):
    hc.append(rot("FKpalm.%s.L.001" % n, "X", 10))
    for k in ("002", "003", "004"): hc.append(rot("FKpalm.%s.L.%s" % (n, k), "X", 30))
for k in ("001", "002", "003"): hc.append(rot("FKthumb.01.L.%s" % k, "X", 30))
out["rigcreator__hand_realistic"] = cfg("rigcreator__hand_realistic", "RC RIG Hand - Realistic", [
 {"name": "fk", "drag": 0, "set": [], "controls": hc}])

# quad_dog
dik = [loc("FKspine.01.001", "Z", 0.05), rot("FKspine.01.003", "X", 15), rot("FKneck.01.001", "X", 20), rot("FKneck.01.003", "X", 20), rot("FKtail.01.001", "X", 20),
  loc("cont_ik_thigh.L.003", "Y", -0.1477), loc("cont_ik_thigh.L.003", "Z", -0.0239), rot("cont_ik_thigh.L.003", "X", 25),
  loc("cont_ik_thigh.R.003", "Y", -0.0985), loc("cont_ik_thigh.R.003", "Z", -0.0159),
  loc("cont_ik_front_thigh.L.003", "Y", -0.15), rot("cont_ik_front_thigh.L.003", "X", 25), loc("cont_ik_front_thigh.R.003", "Y", -0.1),
  loc("cont_ik_thigh.L.004", "X", 0.1), loc("cont_ik_thigh.R.004", "X", 0.1), loc("cont_ik_front_thigh.L.004", "X", 0.1), loc("cont_ik_front_thigh.R.004", "X", 0.1),
  rot("FKtoe.L.001", "X", 30), rot("FKtoe.R.001", "X", 30), rot("FKfront_toe.L.001", "X", 30), rot("FKfront_toe.R.001", "X", 30)]
dfk = [rot("FKspine.01.00%d" % i, "X", 10) for i in range(1, 6)] + [rot("FKneck.01.00%d" % i, "X", 10) for i in (1, 2, 3)] + [rot("FKtail.01.00%d" % i, "X", 15) for i in (1, 2, 3, 4)] + \
      [rot("FKtoe.L.001", "X", 30), rot("FKtoe.R.001", "X", 30), rot("FKfront_toe.L.001", "X", 30), rot("FKfront_toe.R.001", "X", 30)]
out["rigcreator__quad_dog"] = cfg("rigcreator__quad_dog", "RC RIG QUAD Dog", [
 {"name": "ik", "drag": 5, "set": [], "controls": dik}, {"name": "fk", "drag": 0, "set": [], "controls": dfk}])

# biped_light
sets_ik = [P(G % k, 1.0) for k in ("arm_ik_fk_L", "arm_ik_fk_R", "leg_ik_fk_L", "leg_ik_fk_R")] + [P(G % k, 1) for k in ("arm_rot_L", "arm_rot_R", "leg_rot_L", "leg_rot_R")]
sets_fk = [P(G % k, 0.0) for k in ("arm_ik_fk_L", "arm_ik_fk_R", "leg_ik_fk_L", "leg_ik_fk_R")]
body = [loc("Root_move", "Z", 0.05), rot("hips", "Y", -15), rot("rot_spine_UP.002", "X", 15), rot("neck", "X", 20), rot("head", "X", 20), rot("shoulder_L", "Z", 15), rot("shoulder_R", "Z", 15)]
bik = body + [loc("ik_arm_L.003", "Y", -0.15), loc("ik_arm_R.003", "Y", -0.15), rot("ik_arm_L.003", "Y", 25), rot("ik_arm_R.003", "Y", -25),
  loc("ik_leg_L", "Z", 0.15), loc("ik_leg_R", "Z", 0.1), rot("ik_leg_L", "X", -25), rot("rot_feet_L", "X", 30), rot("rot_feet_R", "X", 30), rot("rot_ik_leg_L", "X", 20),
  loc("polearm_L", "X", 0.1), loc("polearm_R", "X", 0.1), loc("poleleg_L", "X", 0.1), loc("poleleg_R", "X", 0.1)]
bfk = body + [rot("fk_arm_%s.00%d" % (s, i), "X", a) for s in "LR" for i, a in ((1, 30), (2, 40), (3, 20))] + \
      [rot("fk_leg_%s.00%d" % (s, i), "X", a) for s in "LR" for i, a in ((1, 30), (2, 40), (3, 20), (4, 30))]
out["rigcreator__biped_light"] = cfg("rigcreator__biped_light", "RC RIG BIPED Light", [
 {"name": "ik", "drag": 11, "set": sets_ik, "controls": bik}, {"name": "fk", "drag": 0, "set": sets_fk, "controls": bfk}])
os.makedirs(H + "/configs", exist_ok=True)
for k, v in out.items(): json.dump(v, open(H + "/configs/%s.json" % k, "w"), indent=1)
print(list(out))
