import bpy, sys
A = {o.name: o for o in bpy.data.objects if o.type == 'ARMATURE'}
bpy.ops.wm.open_mainfile(filepath=r"C:\3D_Stuff\bfa_spikes\7175-full-body-solver\p2\work\bodymech.blend", load_ui=False, use_scripts=False)
A = {o.name: o for o in bpy.data.objects if o.type == 'ARMATURE'}
j, l = A["Jack Controls"], A["Jill Controls"]
nj = {b.name for b in j.data.bones}; nl = {b.name for b in l.data.bones}
print("CMP only jack", sorted(nj - nl)[:20], "only jill", sorted(nl - nj)[:20])
import numpy as np
d = [(np.linalg.norm(np.array(j.data.bones[n].head_local) - np.array(l.data.bones[n].head_local)), n) for n in nj & nl]
d.sort(reverse=True); print("CMP max head diff", d[:5])
for k in A: 
    o=A[k]; hz=[b.head_local.z for b in o.data.bones]; print("CMP", k, "height", min(hz), max(hz), "loc", tuple(o.location), "parent", o.parent, "hide", o.hide_viewport, o.hide_get(), [c.name for c in o.users_collection])
    print("CMP deform names", sorted(b.name for b in o.data.bones if b.use_deform)[:80])
m = A["metarig_jack"]
print("CMP metarig names", [b.name for b in m.data.bones])
for o in bpy.data.objects:
    if o.type=='MESH' and any(mm.type=='ARMATURE' for mm in o.modifiers): print("CMP mesh", o.name, [(mm.type, mm.object.name if mm.object else None, mm.show_viewport) for mm in o.modifiers])
