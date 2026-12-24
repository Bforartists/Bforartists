# What it is: which main joints get no ring on real rigs (issue #7356 review). Must never: save the rigs.
import bpy, re, os
SP = os.environ.get("SKIN_RIGS", "testdata/rigs")
for f in ("rigify__body_male_realistic", "arp__body_male_realistic", "cloudrig__body_male_realistic", "rigcreator__body_male_realistic", "mixamo__body_male_realistic", "rigify__hand_realistic","rigify__biped_light"):
    bpy.ops.wm.open_mainfile(filepath=SP + "\\" + f + ".blend", load_ui=False, use_scripts=False)
    rig = next(o for o in bpy.data.objects if o.type == "ARMATURE" and re.match(r"(RIG|ARP RIG|CLOUD RIG|RC RIG|MX RIG) ", o.name))
    miss = []; ok=[]
    for b in rig.data.bones:
        if not b.use_deform: continue
        p = b.parent
        while p and not p.use_deform: p = p.parent
        if not re.search(r"R$|\.R|_R|right", b.name, re.I): (miss if p is None else ok).append(b.name)
    print("##", f, "MISSING:", miss[:70]); print("   HAVE:", ok[:40])
