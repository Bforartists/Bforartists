import bpy, sys, os, re
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from bfa_rigging import refit
src=[o for o in bpy.data.objects if o.type=='ARMATURE' and o.name.startswith("RIG")][0]
left=[b.name for b in src.data.bones if b.name.endswith(".L")]
seeds=[n for n in left if re.search("thigh|shin|foot|toe",n)]
keep,out=refit.bone_closure(src,seeds,re.compile("thigh|shin|foot|toe|heel|leg",re.I))
rig,st=refit.extract_armature(src,keep,"cut")
print("STATS",st)
print("ERR",refit.DRIVER_ERRORS[:5], len(refit.DRIVER_ERRORS))
