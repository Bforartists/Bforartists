import sys, os
CODE=os.environ["PUPPET_CODE"]; sys.path[:0]=[CODE+"/solver", CODE]
import bpy, puppet as pp
A=sys.argv[sys.argv.index("--")+1:]
R=pp.Rig(A[0], os.environ["TEMP"])
pr=R.pb["Properties"]
print("PROPS", {k:pr[k] for k in pr.keys() if k.startswith(("ik_","Spine","fk_")) and not k.startswith("ik_stretch")})
print("found", {ln:R.limb_mode_found(ln) for ln in R.limbs})
print("resolve keep", R.resolve_modes("keep"))
R.reset_pose("keep"); print("after reset keep", {ln:R.limb_mode_found(ln) for ln in R.limbs})
for n in ("FK-Spine","FK-Chest","CHST-Spine","HIP-Spine","FK-Neck"):
    if n in R.pb: print(n, [(c.type,c.influence,c.mute) for c in R.pb[n].constraints], R.replace_info(n) if R.has_cons.get(n) else None)
print("drivers on Properties:", [(d.data_path) for d in (bpy.data.objects[R.map['armature']].animation_data.drivers if bpy.data.objects[R.map['armature']].animation_data else [])][:10])
