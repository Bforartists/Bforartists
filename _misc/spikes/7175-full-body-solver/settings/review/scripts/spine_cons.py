import bpy, sys
a = sys.argv[sys.argv.index("--") + 1:]
if a[0] == "bm":
    bpy.ops.wm.open_mainfile(filepath=r"C:\3D_Stuff\bfa_spikes\7175-full-body-solver\p2\work\bodymech.blend", load_ui=False, use_scripts=False); rig = bpy.data.objects["Jack Controls"]
else:
    bpy.ops.wm.open_mainfile(filepath=a[0], load_ui=False, use_scripts=False); rig = bpy.data.objects["rig"]
for p in rig.pose.bones:
    n = p.name
    if ("spine" in n or n in ("torso", "hips", "chest")) and not n.startswith("MCH-WGT"):
        b = p.bone
        print("%-22s parent=%-18s deform=%d bbseg=%d rot=%s cons=%s" % (n, b.parent.name if b.parent else None, b.use_deform, b.bbone_segments, p.rotation_mode,
              [(c.type, getattr(c, "subtarget", ""), round(c.influence, 2), getattr(c, "use_y", None)) for c in p.constraints]))
