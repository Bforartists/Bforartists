"""diagnosis: NLA case, the tool's key against a plain keyframe_insert of the same controls: what Blender then evaluates at other frames"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rvlib import *
from t_keyed_build import *


def report(tag):
    ad = ob.animation_data; act = ad.action
    log(tag, "action", act.name if act else None, "slot", getattr(ad.action_slot, "identifier", None) if act else None, "blend", ad.action_blend_type, "extrap", ad.action_extrapolation,
        "infl", ad.action_influence, "use_nla", ad.use_nla, "tweak", ad.use_tweak_mode, "range", tuple(act.frame_range) if act else None, "manual", act.use_frame_range if act else None,
        "nfc", len(fcurves()))
    for f in (1, 16, 31):
        sc.frame_set(f); upd(); log("   frame", f, "c_arm_fk.r X", round(math.degrees(PB["c_arm_fk.r"].rotation_euler[0]), 2), "body Y", round(math.degrees(PB[BODY].rotation_euler[1]), 2))


build("nla"); report("before")
build("nla"); sc.frame_set(16); upd(); drag_measure("hand", size_m=0.0001, key=True); report("tool key")
build("nla"); sc.frame_set(16); upd()
for c in ("c_arm_fk.r", BODY): key_ctl(c, 16)
report("plain key of 2 controls")
build("nla"); sc.frame_set(16); upd()
for c in ("c_arm_fk.r", BODY): PB[c].keyframe_insert(data_path="rotation_euler", frame=16, group=c)
report("plain key rotation only")
build("nla"); sc.frame_set(16); upd()
for c in ("c_arm_fk.r", BODY): PB[c].keyframe_insert(data_path="rotation_euler", frame=16)
report("plain key rotation only, no group")
