"""Map variants for the spine, made from the tester's map (which is not changed). Run with plain python."""
import json, copy, sys, os
src, dst = sys.argv[1], sys.argv[2]
m0 = json.load(open(src))
def save(name, m, note):
    m = copy.deepcopy(m); m["note"] = "REVIEW VARIANT %s: %s" % (name, note)
    json.dump(m, open(os.path.join(dst, "v_%s.json" % name), "w"), indent=1)

# T: the tester's map as it is
save("T", m0, "tester map unchanged (spine1 FK-Spine gain 2, spine2 FK-Chest gain 2, spine switch forced to FK)")

# G1: same controls, gain 1
m = copy.deepcopy(m0); m["fk"]["spine1"]["gain"] = 1.0; m["fk"]["spine2"]["gain"] = 1.0
save("G1", m, "spine1 FK-Spine gain 1, spine2 FK-Chest gain 1, FK switch")

# S2F: the control that turns spine2 1:1 (FK-Spine) on spine2, spine1 and FK-Chest not written, FK switch kept
m = copy.deepcopy(m0); del m["fk"]["spine1"]; m["fk"]["spine2"] = {"control": "FK-Spine", "gain": 1.0}
save("S2F", m, "spine2 FK-Spine gain 1 (turns DEF-Chest 1:1, DEF-Spine 0.5), spine1 and FK-Chest not written, FK switch")

# S2I: the stored IK spine: CHST-Spine on spine2, no spine switch (Spine_ik stays as found)
m = copy.deepcopy(m0); del m["fk"]["spine1"]; m["fk"]["spine2"] = {"control": "CHST-Spine", "gain": 1.0}; del m["limbs"]["spine"]
save("S2I", m, "spine2 CHST-Spine gain 1 (stored IK spine), spine1 not written, no spine switch (Spine_ik stays as found)")

# S1F: FK-Spine on spine1 at gain 1 only, FK-Chest on spine2 gain 1 (G1 without FK-Chest) -> just FK-Spine on spine1
m = copy.deepcopy(m0); m["fk"]["spine1"]["gain"] = 1.0; del m["fk"]["spine2"]
save("S1F", m, "spine1 FK-Spine gain 1, spine2 not written, FK switch")

# NS: no spine joint written at all (tester's var_nospine equivalent)
m = copy.deepcopy(m0); del m["fk"]["spine1"]; del m["fk"]["spine2"]
save("NS", m, "spine1 and spine2 not written, FK switch")

# S2F_H0: S2F without a hips rotation control (hips only translated by TORSO-Spine)
m = copy.deepcopy(m0); del m["fk"]["spine1"]; m["fk"]["spine2"] = {"control": "FK-Spine", "gain": 1.0}; del m["fk"]["hips"]
save("S2F_H0", m, "as S2F, hips rotation not written (HipsLower-Spine not listed)")
print("ok")
