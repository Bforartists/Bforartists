"""Content list: bones, constraints, drivers by purpose (from bone collections), and which features the rig has.
  bforartists -b ... --python content_probe.py -- <armature> <out.json>"""
import bpy, sys, json, re
from collections import Counter
a = sys.argv[sys.argv.index("--") + 1:]
rig = bpy.data.objects[a[0]]; arm = rig.data
def cols(b): return {c.name for c in b.collections}
def purpose(b):
    c = cols(b)
    if "Reference" in c: return "reference"
    ctl = bool(c & {"Main", "Secondary"})
    if ctl and b.use_deform: return "control_and_deform"
    if ctl: return "control"
    if b.use_deform: return "deform_only"
    return "mechanism"
P = {b.name: purpose(b) for b in arm.bones}
cnt = Counter(P.values())
con = Counter(); conby = {}
for pb in rig.pose.bones:
    for c in pb.constraints:
        con[P[pb.name]] += 1
drv = Counter()
for fc in (rig.animation_data.drivers if rig.animation_data else []):
    m = re.search(r'bones\["(.+?)"\]', fc.data_path)
    drv[P.get(m.group(1), "other") if m else "other"] += 1
names = [b.name for b in arm.bones]
def has(rx): return sorted(n for n in names if re.search(rx, n))
feat = {
    "fingers_bones": len([n for n in names if re.match(r"c_(thumb|index|middle|ring|pinky)\d", n) and "_rot" not in n]),
    "toe_bones_c_toes_digits": len([n for n in names if re.match(r"c_toes_(thumb|index|middle|ring|pinky)\d", n)]),
    "face_bones_name_search": len([n for n in names if re.search(r"lips|eyelid|eyebrow|jaw|cheek|nose|teeth|tong|eye|mouth|chin|(?<![a-z])ear[._]", n)]),
    "twist_bones": has(r"twist"),
    "stretch_bones": has(r"stretch")[:20],
    "bendy_bones_segments_gt1": sum(1 for b in arm.bones if b.bbone_segments > 1),
    "foot_roll_bones": has(r"foot_roll|foot_heel|foot_bank|foot_01"),
    "ik_fk_switch_props": sorted({(pb.name) for pb in rig.pose.bones if "ik_fk_switch" in pb.keys()}),
    "other_pose_bone_props": sorted({k for pb in rig.pose.bones for k in pb.keys() if not k.startswith("_")}),
    "parent_switch_props": sorted({pb.name for pb in rig.pose.bones if any(k in pb.keys() for k in ("pole_parent", "head_free"))}),
    "tweak_bones": has(r"tweak|_ik_nostr"),
    "collections_visible_by_default": [c.name for c in arm.collections_all if c.is_visible],
    "control_shape_bones": sum(1 for pb in rig.pose.bones if pb.custom_shape),
}
out = {"armature": a[0], "bones_total": len(arm.bones), "bones_by_purpose": dict(cnt), "constraints_total": sum(con.values()),
       "constraints_by_owner_purpose": dict(con), "drivers_by_owner_purpose": dict(drv), "features": feat,
       "armature_object_props": {k: str(rig[k])[:40] for k in rig.keys() if k.startswith(("rig_", "arp_"))}}
json.dump(out, open(a[1], "w"), indent=1)
