"""Writes the DRAFT truth table for rigify__biped_light (bone and control names read by hand from the rig, its UI text block and constraints).
Run with plain python. The posing check (verify_truth.py) then decides which candidate controls stay in 'valid'."""
import json, sys
out = sys.argv[1]
J = {}
def spine(j, bone, fk=None, valid=(), note="", partial=(), reject=()):
    J[j] = dict(bone=bone, note=note)
    J[j]["fk"] = dict(primary=fk, valid=list(valid), partial=list(partial), reject=list(reject), switches={}) if (fk or reject or partial) else None
    J[j]["ik"] = None
spine("hips", "DEF-spine", "torso", [], "torso turns the pelvis about its own head on all three axes but carries the whole body. hips and spine_fk only twist it about its head (partial)", partial=["hips", "spine_fk"])
spine("spine1", "DEF-spine.001", None, [], "no control turns this bone without also turning the pelvis bone: spine_fk and spine_fk.001 turn both", reject=["spine_fk", "spine_fk.001", "hips", "torso", "chest", "spine_fk.002"])
spine("spine2", "DEF-spine.002", "spine_fk.002", [], "chest only turns it by half (rejected)", reject=["chest", "hips"])
spine("spine3", "DEF-spine.003", "spine_fk.003", [], "chest turns it 1:1 but also turns spine2 by half (rejected as own control)", reject=["chest"])
spine("neck", "DEF-spine.004", "neck", [], "")
spine("head", "DEF-spine.006", "head", [], "")
for s in "LR":
    arm_fk = {"upper_arm_parent.%s[IK_FK]" % s: 1}; arm_ik = {"upper_arm_parent.%s[IK_FK]" % s: 0}
    leg_fk = {"thigh_parent.%s[IK_FK]" % s: 1}; leg_ik = {"thigh_parent.%s[IK_FK]" % s: 0}
    def limb(j, bone, fk, fkdef, ik, sfk, sik, note="", reject_ik=()):
        J[j + "_" + s] = dict(bone=bone % s if "%s" in bone else bone, note=note,
            fk=dict(primary=fk % s, valid=[], switches=sfk) if fk else None,
            ik=(dict(primary=ik % s, valid=[], switches=sik) if ik else (dict(primary=None, valid=[], reject=list(reject_ik), switches=sik) if reject_ik else None)))
    limb("clav", "DEF-shoulder.%s", "shoulder.%s", 0, None, {}, {}, "always live, no switch")
    limb("uarm", "DEF-upper_arm.%s", "upper_arm_fk.%s", 0, None, arm_fk, arm_ik, "IK route: no own control. upper_arm_ik.%s only twists the chain root and turns the bone by 0.05 (rejected); the arm follows hand_ik and the pole" % s, reject_ik=["upper_arm_ik.%s" % s])
    limb("farm", "DEF-forearm.%s", "forearm_fk.%s", 0, None, arm_fk, arm_ik, "IK route: no control of its own (bend comes from hand_ik and the pole)")
    limb("hand", "DEF-hand.%s", "hand_fk.%s", 0, "hand_ik.%s", arm_fk, arm_ik, "")
    limb("thigh", "DEF-thigh.%s", "thigh_fk.%s", 0, None, leg_fk, leg_ik, "IK route: no own control (thigh_ik.%s rejected as for the arm)" % s, reject_ik=["thigh_ik.%s" % s])
    limb("shin", "DEF-shin.%s", "shin_fk.%s", 0, None, leg_fk, leg_ik, "IK route: no control of its own")
    limb("foot", "DEF-foot.%s", "foot_fk.%s", 0, "foot_ik.%s", leg_fk, leg_ik, "")
    limb("toe", "DEF-toe.%s", "toe_fk.%s", 0, "toe_ik.%s", leg_fk, leg_ik, "")
T = dict(schema=1, engine="rigify", subject="biped_light", file="rigs/rigify__biped_light.blend", rig_object="RIG BIPED Light", joint_list="human22", joints=J,
         body=dict(primary="torso", also=["root"], note="torso moves the whole body (parent of hips/chest); root is the world root and also moves every IK target"),
         ik_limbs={}, switches=[])
for s in "LR":
    T["ik_limbs"]["arm_" + s] = dict(end="hand_ik.%s" % s, pole="upper_arm_ik_target.%s" % s, root="upper_arm_ik.%s" % s, end_bone="DEF-hand.%s" % s,
                                     chain=["DEF-upper_arm.%s" % s, "DEF-forearm.%s" % s], switches={"upper_arm_parent.%s[IK_FK]" % s: 0, "upper_arm_parent.%s[pole_vector]" % s: 1})
    T["ik_limbs"]["leg_" + s] = dict(end="foot_ik.%s" % s, pole="thigh_ik_target.%s" % s, root="thigh_ik.%s" % s, end_bone="DEF-foot.%s" % s,
                                     chain=["DEF-thigh.%s" % s, "DEF-shin.%s" % s], switches={"thigh_parent.%s[IK_FK]" % s: 0, "thigh_parent.%s[pole_vector]" % s: 1})
    for limb, bone in (("arm", "upper_arm_parent.%s" % s), ("leg", "thigh_parent.%s" % s)):
        T["switches"].append(dict(limb="%s_%s" % (limb, s), kind="ik_fk", bone=bone, prop="IK_FK", ik_value=0, fk_value=1, default=0, source="Rigify UI text: 'IK-FK (hand.%s)' slider; 0 = IK" % s))
        T["switches"].append(dict(limb="%s_%s" % (limb, s), kind="pole_on", bone=bone, prop="pole_vector", on_value=1, default=0, source="Rigify UI text: pole toggle"))
        T["switches"].append(dict(limb="%s_%s" % (limb, s), kind="follow", bone=bone, prop="FK_limb_follow", default=0, source="Rigify UI text"))
        T["switches"].append(dict(limb="%s_%s" % (limb, s), kind="parent", bone=bone, prop="IK_parent", default=1, source="Rigify UI text: IK Parent"))
        T["switches"].append(dict(limb="%s_%s" % (limb, s), kind="parent", bone=bone, prop="pole_parent", default=3 if limb == "leg" else 6, source="Rigify UI text: Pole Parent"))
T["switches"].append(dict(limb="torso", kind="follow", bone="torso", prop="neck_follow", default=0.5, source="Rigify UI text"))
T["switches"].append(dict(limb="torso", kind="follow", bone="torso", prop="head_follow", default=0.0, source="Rigify UI text"))
T["switches"].append(dict(limb="torso", kind="parent", bone="torso", prop="torso_parent", default=1, source="Rigify UI text: Torso Parent (None, Root)"))
json.dump(T, open(out, "w"), indent=1)
