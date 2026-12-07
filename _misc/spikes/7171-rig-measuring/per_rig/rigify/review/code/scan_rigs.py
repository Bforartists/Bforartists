"""Claim 7: per rig (opened read-only, never saved): driver targets by kind, which custom properties drive constraint TARGET WEIGHTS (Armature
constraint parent switches) and bone.hide, and the IK constraints (owner, target, pole, chain) so that 'real IK end control' can be defined
from rig data. python: bforartists -b ... --python scan_rigs.py -- <rig key>  -> review/results/scan_<key>.json"""
import bpy, sys, os, re, json, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rigload as RL
key = RL.args()[0]
info = RL.open_rig(key)
prefer = RL.RIGS[key].get("arm")
rig = RL.find_armature(prefer)
if key == "rigify": rig = bpy.data.objects["rig"]
ad = rig.animation_data
out = dict(key=key, rig=rig.name, open=info)
kinds = collections.Counter(); by_src = collections.defaultdict(lambda: collections.Counter())
rx_src = re.compile(r'^pose\.bones\["((?:[^"\\]|\\.)*)"\]\["((?:[^"\\]|\\.)*)"\]$')
def kind_of(p):
    k = re.sub(r'"[^"]*"', '"*"', p); return re.sub(r'\[\d+\]', '[n]', k)
drivers = []
if ad:
    for fc in ad.drivers:
        k = kind_of(fc.data_path); kinds[k] += 1
        con_type = None
        m = re.match(r'^pose\.bones\["((?:[^"\\]|\\.)*)"\]\.constraints\["((?:[^"\\]|\\.)*)"\]', fc.data_path)
        if m and m.group(1) in rig.pose.bones and m.group(2) in rig.pose.bones[m.group(1)].constraints:
            con_type = rig.pose.bones[m.group(1)].constraints[m.group(2)].type
        for v in fc.driver.variables:
            for t in v.targets:
                if t.id == rig or t.id == rig.data or t.id is None:
                    s = rx_src.match(t.data_path or "")
                    if s: by_src[(s.group(1), s.group(2))][k + (" [%s]" % con_type if con_type else "")] += 1
out["n_drivers"] = sum(kinds.values()); out["kinds"] = dict(kinds)
out["props"] = [dict(owner=o, prop=p, writes=dict(c)) for (o, p), c in sorted(by_src.items())]
# IK constraints
ik = []
for pb in rig.pose.bones:
    for c in pb.constraints:
        if c.type == 'IK':
            ik.append(dict(owner=pb.name, target=c.subtarget if c.target == rig else (c.target.name if c.target else None), pole=c.pole_subtarget if c.pole_target == rig else None,
                           chain=c.chain_count, mute=c.mute, influence=c.influence))
out["ik"] = ik
def anc(n):
    s = []; b = rig.data.bones.get(n)
    while b is not None and b.parent is not None: b = b.parent; s.append(b.name)
    return s
out["ancestors"] = {n: anc(n) for n in {x["target"] for x in ik if x["target"]} | {x["pole"] for x in ik if x["pole"]} | {x["owner"] for x in ik}}
# children of each IK target: controls that carry the target
out["parents"] = {b.name: (b.parent.name if b.parent else None) for b in rig.data.bones}
json.dump(out, open("D:/bfa_spikes_work/7171-measure/per_rig/rigify/review/results/scan_%s.json" % key, "w"), indent=1, default=str)
print("SCAN DONE", key, out["n_drivers"], len(ik))
