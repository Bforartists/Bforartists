import bpy,glob,os,json
out={}
for f in sorted(glob.glob(r"D:\bfa_spikes_work\7180-addon-comparison\work\*.blend")):
    if 'emp_' in f or 'ghost_' in f: continue
    bpy.ops.wm.open_mainfile(filepath=f,load_ui=False)
    t=[o for o in bpy.data.objects if o.name.startswith('TGT_')][0]
    out[os.path.basename(f)]=dict(bones=len(t.data.bones),collections=[c.name for c in t.data.collections_all if 'etarget' in c.name or 'RET' in c.name],ret_bones=[b.name for b in t.data.bones if b.name.startswith('_RET') or 'retarget' in b.name.lower()][:3],objects=[o.name for o in bpy.data.objects], actions=[a.name for a in bpy.data.actions])
json.dump(out,open(r"D:\bfa_spikes_work\7180-addon-comparison\results\bonecount_plain_blender.json",'w'),indent=1)
