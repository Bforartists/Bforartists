import bpy, sys, json, re
from collections import Counter
out=sys.argv[sys.argv.index('--')+1]
R=[o for o in bpy.data.objects if o.type=='ARMATURE' and o.name.startswith('CLOUD RIG')][0]
bones=R.data.bones
vis_default={c.name for c in R.data.collections_all if c.is_visible}
def prefix(n):
    m=re.match(r'^([A-Z]+(?:-[A-Z]+)?)-',n)
    if m: return m.group(1)
    return 'orig'
def role(b):
    if b.use_deform: return 'deform'
    cols={c.name for c in b.collections}
    if prefix(b.name)=='LINE': return 'helper'
    if cols & vis_default: return 'control'
    if any('Tweak' in c for c in cols): return 'tweak (hidden)'
    return 'mechanism'
roles=Counter(); pref=Counter(); cons=Counter(); drv=Counter()
for b in bones:
    roles[role(b)]+=1; pref[(role(b),prefix(b.name))]+=1
for pb in R.pose.bones:
    cons[role(pb.bone)]+=len(pb.constraints)
import re as _re
for fc in R.animation_data.drivers if R.animation_data else []:
    m=_re.match(r'pose\.bones\["([^"]+)"\]',fc.data_path)
    drv[role(bones[m.group(1)]) if m else 'other']+=1
def has(sub): return sum(1 for b in bones if sub in b.name)
names=[b.name for b in bones]
spec={
 'fingers_fk_ctrl':sum(1 for n in names if n.startswith('FK-Finger')),
 'toe_ctrl':sum(1 for n in names if n.startswith('FK-Toes')),
 'face_bones':sum(1 for b in bones if any('Face' in c.name for c in b.collections)),
 'twist_split_deform':sum(1 for n in names if n.startswith('DEF-') and re.search(r'_[12]\.[LR]$',n)),
 'foot_roll_bones':sum(1 for n in names if n.startswith(('ROLL-M','HeelPivot','FRONT-','OUTER-','RIK-'))),
 'tweak_STR':sum(1 for n in names if n.startswith('STR-') ),
 'bbone_segments_by_bone':dict(Counter(b.bbone_segments for b in bones if b.bbone_segments>1)),
 'tail_chain_ctrl':sum(1 for n in names if n.startswith('FK-Tail')),
 'ik_constraints':sum(1 for pb in R.pose.bones for c in pb.constraints if c.type=='IK'),
 'armature_constraints_parent_switch':sum(1 for pb in R.pose.bones for c in pb.constraints if c.type=='ARMATURE'),
 'props_on_Properties_bone':sorted(k for k in R.pose.bones['Properties'].keys() if not k.startswith('_')) if 'Properties' in R.pose.bones else None,
 'bone_collections_total':len(R.data.collections_all),'collections_visible':sorted(vis_default),
 'pole_bones':sum(1 for n in names if n.startswith('POLE-')),
}
json.dump({"roles":dict(roles),"prefix_by_role":{f"{a}:{b}":v for (a,b),v in sorted(pref.items())},"constraints_by_owner_role":dict(cons),"drivers_by_owner_role":dict(drv),"spec":spec},open(out,'w'),indent=1)
print("CONTENT DONE")
