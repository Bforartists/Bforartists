"""Small second worked example (leg alone). Bone and control names read from the rig the same way as for the biped. Plain python."""
import json, sys
s = "L"; sf = {"thigh_parent.L[IK_FK]": 1}; si = {"thigh_parent.L[IK_FK]": 0}
J = {}
def j(name, bone, fk, ik, note=""):
    J[name] = dict(bone=bone, note=note, fk=dict(primary=fk, valid=[], switches=sf) if fk else None,
                   ik=(dict(primary=ik, valid=[], switches=si) if ik else dict(primary=None, valid=[], reject=["thigh_ik.L"], switches=si)) if (ik or name in ("thigh",)) else None)
j("thigh", "DEF-thigh.L", "thigh_fk.L", None, "IK route: no own control (thigh_ik.L rejected)")
j("shin", "DEF-shin.L", "shin_fk.L", None, "IK route: no own control")
J["shin"]["ik"] = None
j("foot", "DEF-foot.L", "foot_fk.L", "foot_ik.L")
j("toe", "DEF-toe.L", "toe_fk.L", "toe_ik.L")
T = dict(schema=1, engine="rigify", subject="leg_single", file="rigs/rigify__leg_single.blend", rig_object="RIG LEG Single", joint_list="leg_single", joints=J,
         body=dict(primary=None, note="no body control: the part has no torso. root is the world root"),
         ik_limbs={"leg_L": dict(end="foot_ik.L", pole="thigh_ik_target.L", root="thigh_ik.L", end_bone="DEF-foot.L", chain=["DEF-thigh.L", "DEF-shin.L"], switches={"thigh_parent.L[IK_FK]": 0, "thigh_parent.L[pole_vector]": 1})},
         switches=[dict(limb="leg_L", kind="ik_fk", bone="thigh_parent.L", prop="IK_FK", ik_value=0, fk_value=1, default=0, source="Rigify UI text")])
json.dump(T, open(sys.argv[1], "w"), indent=1)
