# #7179: check the guesses against what each engine calls its controls. Names are allowed HERE (this is the test's
# answer key, taken from RIG_NOTES and inspection of the dumps); the guesser itself never looks a bone up by name.
# Plain Python, reads results/guess_*.json, writes results/truth.json.
import json, glob, os, re

here = os.path.dirname(os.path.abspath(__file__))


def key(engine, limb, side):
    """expected (fk list for the first three joints, ik control, pole or swivel, switch (bone, prop), value meaning IK)"""
    arm = limb == "arm"
    s = {"left": "L", "right": "R"}[side]
    if engine == "rigify":
        fk = ["upper_arm_fk.", "forearm_fk.", "hand_fk."] if arm else ["thigh_fk.", "shin_fk.", "foot_fk."]
        return ([f + s for f in fk], ("hand_ik." if arm else "foot_ik.") + s, ("upper_arm_ik." if arm else "thigh_ik.") + s,
                (("upper_arm_parent." if arm else "thigh_parent.") + s, "IK_FK"), 0.0)
    if engine == "arp":
        t = s.lower()
        fk = ["c_arm_fk.", "c_forearm_fk.", "c_hand_fk."] if arm else ["c_thigh_fk.", "c_leg_fk.", "c_foot_fk."]
        ik = ("c_hand_ik." if arm else "c_foot_ik.") + t
        return ([f + t for f in fk], ik, ("c_arms_pole." if arm else "c_leg_pole.") + t, (ik, "ik_fk_switch"), 0.0)
    if engine == "cloudrig":
        fk = ["FK-UpperArm.", "FK-Forearm.", "FK-Hand."] if arm else ["FK-Thigh.", "FK-Knee.", "FK-Foot."]
        word = {"L": "left", "R": "right"}[s]
        return ([f + s for f in fk], ("IK-Hand." if arm else "IK-Foot.") + s, ("POLE-Arm." if arm else "POLE-Leg.") + s,
                ("Properties", "ik_%s_%s" % (word, "arm" if arm else "leg")), 1.0)
    if engine == "mixamo":
        word = {"L": "Left", "R": "Right"}[s]
        fk = ["Ctrl_Arm_FK_", "Ctrl_ForeArm_FK_", "Ctrl_Hand_FK_"] if arm else ["Ctrl_UpLeg_FK_", "Ctrl_Leg_FK_", "Ctrl_Foot_FK_"]
        ik = ("Ctrl_Hand_IK_" if arm else "Ctrl_Foot_IK_") + word
        return ([f + word for f in fk], ik, ("Ctrl_ArmPole_IK_" if arm else "Ctrl_LegPole_IK_") + word, (ik, "ik_fk_switch"), 0.0)
    return None


# which control family the guess picked: read from the IK control's name (hand or foot, front legs, duplicated limbs)
def family(engine, name):
    limb = "arm" if re.search("hand", name, re.I) else "leg"
    side = "right" if re.search(r"(\.r$|\.R$|Right)", name) else "left"
    pre = "front_" if name.startswith("front_") else ""
    dup = "_dupli_001" if "_dupli_001" in name else ""
    return limb, side, pre, dup


def expect(engine, limb, side, pre, dup):
    fk, ik, pole, sw, val = key(engine, limb, side)
    if pre:
        fk, ik, pole, sw = [pre + f for f in fk], pre + ik, pre + pole, (pre + sw[0], sw[1])
    if dup:
        d = lambda n: n[:-2] + dup + n[-2:]
        fk, ik, pole, sw = [d(f) for f in fk], d(ik), d(pole), (d(sw[0]), sw[1])
    return fk, ik, pole, sw, val


out = {}
for f in sorted(glob.glob(os.path.join(here, "results", "guess_*.json"))):
    name = os.path.basename(f)[6:-5]
    engine = name.split("__")[0]
    rows = []
    for l in json.load(open(f))["limbs"]:
        if not l.get("ik_control") or not l.get("fk_controls") or engine == "rigcreator":
            continue
        fam = family(engine, l["ik_control"])
        k = expect(engine, *fam)
        got = (l["fk_controls"][:3], l["ik_control"], l.get("pole_control"), (l["switch_bone"], l["switch_prop"]), l["ik_value"])
        wrong = [w for w, g, e in zip(("fk", "ik", "pole", "switch", "value"), got, k) if g != e]
        label_ok = l["side"] == fam[1] and (l["kind"] == fam[0] or "quad" in name or "digitigrade" in name)
        rows.append({"limb": l["side"] + " " + l["kind"], "status": l["status"], "wrong": wrong, "label_ok": label_ok, "got": got if wrong else None})
    out[name] = rows
    print(name, "; ".join("%s[%s] %s%s" % (r["limb"], r["status"][:4], "ok" if not r["wrong"] else "DIFF %s %s" % (r["wrong"], r["got"][1:3]), "" if r["label_ok"] else " LABEL") for r in rows))
json.dump(out, open(os.path.join(here, "results", "truth.json"), "w"), indent=1)
