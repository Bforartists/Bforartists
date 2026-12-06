import bpy,sys,os,bmesh
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rt_common import *
objs=import_any(MIX + r"\Ch29_nonPBR.fbx")
arm=[o for o in bpy.data.objects if o.type=='ARMATURE'][0]; m=[o for o in bpy.data.objects if o.type=='MESH'][0]
# strip: unparent keep transform, clear weights, remove modifier
mw=m.matrix_world.copy(); m.parent=None; m.matrix_world=mw; m.vertex_groups.clear()
for x in list(m.modifiers): m.modifiers.remove(x)
# apply armature scale/rot so world==local (like a user would: Ctrl+A)
bpy.ops.object.select_all(action='DESELECT'); arm.select_set(True); bpy.context.view_layer.objects.active=arm
bpy.ops.object.transform_apply(location=True,rotation=True,scale=True)
bpy.ops.object.select_all(action='DESELECT'); m.select_set(True); bpy.context.view_layer.objects.active=m
bpy.ops.object.transform_apply(location=True,rotation=True,scale=True)
print("DIM",arm.dimensions[:],m.dimensions[:], "bones",len(arm.data.bones),"min bone len",min(b.length for b in arm.data.bones))
bpy.ops.object.select_all(action='DESELECT'); m.select_set(True); arm.select_set(True); bpy.context.view_layer.objects.active=arm
bpy.ops.object.parent_set(type='ARMATURE_AUTO')
def stat():
    nz=sum(1 for v in m.data.vertices if sum(g.weight for g in v.groups)>1e-4)
    print("VGROUPS",len(m.vertex_groups),"weighted verts",nz,"of",len(m.data.vertices))
stat()
# try after merging by distance & loose-part removal test: select shells count
bm=bmesh.new(); bm.from_mesh(m.data)
print("loose verts",sum(1 for v in bm.verts if not v.link_edges),"degenerate faces",sum(1 for f in bm.faces if f.calc_area()<1e-12))
def retry(label):
    m.vertex_groups.clear()
    for x in list(m.modifiers): m.modifiers.remove(x)
    m.parent=None
    bpy.ops.object.select_all(action='DESELECT'); m.select_set(True); arm.select_set(True); bpy.context.view_layer.objects.active=arm
    bpy.ops.object.parent_set(type='ARMATURE_AUTO'); print("RETRY",label); stat()
bm=bmesh.new(); bm.from_mesh(m.data)
n0=len(bm.verts); bmesh.ops.remove_doubles(bm,verts=bm.verts,dist=1e-4); print("merged",n0-len(bm.verts)); bm.to_mesh(m.data); bm.free(); retry("after merge by distance 0.1mm")
# keep only largest shell
bm=bmesh.new(); bm.from_mesh(m.data); seen={}; comps=[]
for v in bm.verts:
    if v.index in seen: continue
    c=[v]; seen[v.index]=1; st=[v]
    while st:
        x=st.pop()
        for e in x.link_edges:
            o=e.other_vert(x)
            if o.index not in seen: seen[o.index]=1; st.append(o); c.append(o)
    comps.append(c)
comps.sort(key=len,reverse=True); print("shell sizes",[len(c) for c in comps][:8])
bmesh.ops.delete(bm,geom=[v for c in comps[1:] for v in c],context='VERTS'); bm.to_mesh(m.data); bm.free(); retry("largest shell only")
nm=sum(1 for e in bmesh.from_edit_mesh if False) if False else 0
bm=bmesh.new(); bm.from_mesh(m.data); print("non-manifold edges in largest shell",sum(1 for e in bm.edges if not e.is_manifold),"boundary",sum(1 for e in bm.edges if e.is_boundary)); bm.free()
