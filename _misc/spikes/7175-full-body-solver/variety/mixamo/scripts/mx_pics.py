import sys, json, os, glob
sys.path.insert(0, (__import__("os").environ.get("PUPPET_WORK", ".") + "/variety/mixamo/scripts"))
import numpy as np
import mx_draw as D
V = (__import__("os").environ.get("PUPPET_WORK", ".") + "/variety/mixamo/results/")
def info(f):
    d = json.load(open(f)); out = {}
    for t in d.get("tasks", []):
        if t["route"] != "A": continue
        dr = t["drags"]; out[t["task"].split()[0]] = dict(name=t["task"], pops=sum(x["pops"] for x in dr), pin=sum(x["pops_in_reach"] for x in dr), popmax=max(x["pop_max_mm"] for x in dr), miss=dr[-1]["miss_release_mm"],
                                                         free=max(x["free_moved_mm"] for x in dr), slip=max(x["slip_max_mm"] for x in dr))
    return out
def cols(npz, jf, keys, title_name, pre=""):
    z = np.load(npz); inf = info(jf); res = []
    for k in keys:
        t = k.split("_")[0]; i = inf[t]
        d = dict(F=z["FACES"], par=z["parent"], X0=z[k + "|X0"].astype(float), X1=z[k + "|X1"].astype(float), P1=z[k + "|P1"].astype(float), tgt=z[k + "|target"].astype(float), pins=z[k + "|pins"].astype(float) if k + "|pins" in z else None)
        d["head"] = "%s%s" % (pre, t); d["cap"] = "%s\npops %d (in reach %d), worst %.0f mm\nmiss %.1f mm, pin slip %.1f mm\nuntouched parts moved up to %.0f mm" % (i["name"][4:][:38], i["pops"], i["pin"], i["popmax"], i["miss"], i["slip"], i["free"]); res.append(d)
    return res
def make(name, title, c, foot=None):
    D.sheet(name, title, c, foot or "pale ghost = start pose, blue = end pose after the last release, dark lines = puppet joints, red dots = pins held in the last drag, yellow x = last mouse target. Evaluated rig mesh, headless.", group=len(c), size=(max(8, 3.8 * len(c)), 10))
T2 = V + "tasks2/caps_mixamo_v53_all2.npz"; J2 = V + "tasks2/r_mixamo_v53_all2.json"; X2 = V + "xtasks2/caps_mixamo_v53_x2.npz"; JX = V + "xtasks2/r_mixamo_v53_x2.json"
sel = sys.argv[1:] or ["a", "b", "c", "d", "fail", "knee", "ik"]
if "a" in sel: make("mx_1_poses_hips_trunk.png", "Mixamo control rig, puppet preset: hips-held reach, hands+feet pinned hips shift, crouch + hand to floor, knee up then step", cols(T2, J2, ["T01_A", "T03_A", "T07_A", "T14_A"], ""))
if "b" in sel: make("mx_2_poses_squat_kick.png", "Mixamo control rig: deep squat, high kick, bow, knee to chest", cols(X2, JX, ["X01_A", "X04_A", "X05_A", "X07_A"], ""))
if "c" in sel: make("mx_3_poses_arms.png", "Mixamo control rig: scratch the head, clap, lunge, step forward then shift weight", cols(X2, JX, ["X02_A", "X03_A", "X08_A"], "") + cols(T2, J2, ["T05_A"], ""))
if "d" in sel: make("mx_4_poses_chest_neck.png", "Mixamo control rig: chest back/side/forward, neck locked hips sweep, hand around pinned elbow, head down hips+feet pinned", cols(T2, J2, ["T11_A", "T10_A", "T09_A", "T12_A"], ""))
if "fail" in sel: make("mx_5_what_went_wrong.png", "Rough on the Mixamo rig: free arm flies up (T16), swan-neck bow (X05), straight stiff leg (X07), body leans like a board (T11)", cols(T2, J2, ["T16_A"], "") + cols(X2, JX, ["X05_A", "X07_A"], "") + cols(T2, J2, ["T11_A"], ""))
if "knee" in sel:
    z = np.load(V + "knee/caps_mixamo_v53_knee.npz"); kn = json.load(open(V + "knee/r_mixamo_v53_knee.json"))["knee"]; res = []
    for k, r in zip(["knee_K1", "knee_K2", "knee_K3", "knee_K5"], [kn[0], kn[1], kn[2], kn[4]]):
        d = dict(F=z["FACES"], par=z["parent"], X0=None, X1=z[k + "|X1"].astype(float), P1=z[k + "|P1"].astype(float), tgt=z[k + "|target"].astype(float), pins=None)
        d["head"] = k[5:]; d["cap"] = "%s\nknee angle %.0f -> %.0f deg (180 = straight)\nknee sideways %.0f / forward %.0f mm\nmiss %.1f mm" % (r["case"][3:44], r["knee_deg_start"], r["knee_deg_end"], r["knee_side_fwd_mm_end"][0], r["knee_side_fwd_mm_end"][1], r["miss"]); res.append(d)
    make("mx_6_knee_drags.png", "Knee drags on the Mixamo rig (end pose only, no ghost): the knee swings the straight leg, it only bends when the feet are pinned", res, "blue = end pose, dark lines = puppet joints, yellow x = mouse target. Evaluated rig mesh, headless.")
if "ik" in sel: make("mx_7_poses_ik_mode.png", "Same tasks with the rig left in IK (limbs written to IK targets and poles): T01, T07, T09, T14", cols(V + "ik/caps_mixamo_v53_ik.npz", V + "ik/r_mixamo_v53_ik.json", ["T01_A", "T07_A", "T09_A", "T14_A"], "IK "))
