"""Phase A1/A2: enable Rigify, add human meta-rig, generate, save rig.blend, count things.
Run: bforartists.exe -b --factory-startup --python a1_make_rig.py
"""
import bpy, time, sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
print("rigify enabled:", enable_rigify())
bpy.ops.object.armature_human_metarig_add()
meta = bpy.data.objects["metarig"]
bpy.context.view_layer.objects.active = meta
meta.select_set(True)
t = time.perf_counter()
bpy.ops.pose.rigify_generate()
gen_s = time.perf_counter() - t
rig = bpy.data.objects.get("rig")
print("generated", rig, "in", gen_s)
bones = rig.data.bones
def count_drivers(o):
    ad = o.animation_data
    return len(ad.drivers) if ad else 0
nc = sum(len(pb.constraints) for pb in rig.pose.bones)
info = dict(
    rigify_how="classic add-on 'rigify' in scripts/addons_core, enabled via addon_utils.enable('rigify', default_set=True)",
    generate_seconds=gen_s,
    bones_total=len(bones),
    bones_deform=sum(b.use_deform for b in bones),
    bones_def_prefix=sum(b.name.startswith("DEF-") for b in bones),
    bones_org_prefix=sum(b.name.startswith("ORG-") for b in bones),
    bones_mch_prefix=sum(b.name.startswith("MCH-") for b in bones),
    bones_control=sum((not b.use_deform) and not b.name.startswith(("ORG-","MCH-","DEF-")) for b in bones),
    bones_in_rig_ui_layers=len(rig.data.collections_all),
    constraints=nc,
    drivers=count_drivers(rig) + (count_drivers(rig.data)),
    custom_props_object=sorted(k for k in rig.keys()),
)
print(info)
save_result("A_rig", info)
save_result("machine", machine_info())
for n in sorted(b.name for b in bones if not b.name.startswith(("MCH-","ORG-","DEF-"))):
    pass
with open(os.path.join(HERE, "bones_dump.txt"), "w") as f:
    for b in bones:
        f.write("%s\tparent=%s\tdef=%s\tcons=%d\n" % (b.name, b.parent.name if b.parent else None, b.use_deform, len(rig.pose.bones[b.name].constraints)))
    for pb in rig.pose.bones:
        ks = [k for k in pb.keys() if not k.startswith("_")]
        if ks: f.write("PROP %s %s\n" % (pb.name, ks))
# keep only the rig for later scripts
bpy.data.objects.remove(meta)
bpy.ops.wm.save_as_mainfile(filepath=RIG)
