import sys; sys.path.insert(0, (__import__("os").environ.get("PUPPET_WORK", ".") + "/window/v6_5/tests/p65"))
from de2000 import *
T = dict(object_selected=hexrgb("f15800"), object_active=hexrgb("ffaa40"), bone_pose=hexrgb("50c8ff"), bone_pose_active=hexrgb("8cffff"))
cands = dict(pin_live=(1.0, 0.55, 0.0), pin_rec=(0.78, 0.25, 0.10), lock_live=(0.16, 0.38, 0.95), lock_rec=(0.42, 0.26, 0.88))
for k, v in cands.items(): print(k, v)
print("pin live/rec", de2000(cands["pin_live"], cands["pin_rec"]), "lock", de2000(cands["lock_live"], cands["lock_rec"]))
print("pin vs lock live", de2000(cands["pin_live"], cands["lock_live"]), "rec", de2000(cands["pin_rec"], cands["lock_rec"]))
for tn, tv in T.items(): print(tn, {k: round(de2000(v, tv), 1) for k, v in cands.items()})
