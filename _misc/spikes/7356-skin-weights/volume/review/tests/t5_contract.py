# What it is: contract and odd input checks (#7356 review). Must never: save .blend files.
import os, sys; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from base import *
from mathutils import Matrix
def two(M=None,n=24):
    C.reset(); v,f=C.tube((-2,0,0),(2,0,0),.25,n,60); ob=C.mesh("t",v,f); arm=C.armature([("a",(-2,0,0),(0,0,0)),("b",(0,0,0),(2,0,0))])
    return ob,arm
def snap():
    return dict(objs=sorted((o.name,o.type,str(o.parent),o.select_get(),str([round(x,6) for r in o.matrix_world for x in r]),o.hide_get()) for o in bpy.data.objects),
      act=bpy.context.view_layer.objects.active.name,mode=bpy.context.mode,meshes=sorted((m.name,len(m.vertices),len(m.polygons),[a.name for a in m.attributes],hash(tuple(round(c,6) for v in m.vertices for c in v.co)),sum(v.select for v in m.vertices)) for m in bpy.data.meshes),
      arms=[(b.name,b.head_radius,b.tail_radius,b.select) for b in bpy.data.armatures[0].bones] if hasattr(bpy.data.armatures[0].bones[0],"select") else [(b.name,b.head_radius,b.tail_radius) for b in bpy.data.armatures[0].bones],
      data={k:len(getattr(bpy.data,k)) for k in("objects","meshes","armatures","collections","materials","images","actions","node_groups")})
W=lambda ob:C.read_weights([ob],["a","b"])
ob,arm=two(); s=snap(); r=vh.compute_weights(ob,arm); t=snap(); print("changed:",[k for k in s if s[k]!=t[k]] or "nothing","| groups",[g.name for g in ob.vertex_groups],"mods",[(m.type,m.use_vertex_groups,m.use_bone_envelopes) for m in ob.modifiers],"active group",ob.vertex_groups.active_index)
ref=W(ob); r=vh.compute_weights(ob,arm); print("second run same:",abs(W(ob)-ref).max(),"mods",len(ob.modifiers),"groups",len(ob.vertex_groups))
ob,arm=two(); g=ob.vertex_groups.new(name="a"); g.add(range(len(ob.data.vertices)),1.0,"REPLACE"); vh.compute_weights(ob,arm); w=W(ob); print("old weights in group a: sum max %.2f, points wrong %d of %d"%(w.sum(1).max(),(abs(w-ref).max(1)>.01).sum(),len(w)))
ob,arm=two(); ob.vertex_groups.new(name="a"); ob.vertex_groups[0].lock_weight=True; vh.compute_weights(ob,arm); print("locked group a overwritten:",W(ob)[:,0].max()>0)
for label,M in(("mirrored object",Matrix.Scale(-1,4,(1,0,0))),("uneven scale",Matrix.Diagonal((1,1,3,1)))):
    ob,arm=two(); ob.data.transform(M.inverted()); ob.matrix_world=M; bpy.context.view_layer.update(); r=vh.compute_weights(ob,arm); print(label,"max change",round(float(abs(W(ob)-ref).max()),5))
def attempt(label,fn):
    try: print(label,"->",fn())
    except Exception as e: print(label,"-> CRASH",type(e).__name__,str(e)[:120])
def wire():
    ob,arm=two(); me=bpy.data.meshes.new("e"); me.from_pydata([(0,0,1),(1,0,1)],[(0,1)],[]); o2=bpy.data.objects.new("e",me); bpy.context.scene.collection.objects.link(o2)
    r=vh.compute_weights([ob,o2],arm); return r["ok"],r["points_without_weight"],C.read_weights([o2],["a","b"]).tolist()
attempt("piece with edges only",wire)
def empty():
    ob,arm=two(); me=bpy.data.meshes.new("e"); o2=bpy.data.objects.new("e",me); bpy.context.scene.collection.objects.link(o2); return vh.compute_weights([ob,o2],arm)["ok"]
attempt("piece with no points",empty)
def shared():
    ob,arm=two(); o2=bpy.data.objects.new("copy",ob.data); bpy.context.scene.collection.objects.link(o2); o2.matrix_world=Matrix.Translation((0,1,0)); bpy.context.view_layer.update(); r=vh.compute_weights([ob,o2],arm); return r["ok"],"groups",len(ob.vertex_groups),len(o2.vertex_groups),"weight change on first",round(float(abs(W(ob)-ref).max()),3)
attempt("two objects sharing one mesh",shared)
def none():
    ob,arm=two(); [setattr(b,"use_deform",False) for b in arm.data.bones]; return vh.compute_weights(ob,arm)
attempt("no deform bones",none)
def edit():
    ob,arm=two(); bpy.ops.object.mode_set(mode="EDIT"); return vh.compute_weights(ob,arm)["message"]
attempt("armature in edit mode",edit)
def bad():
    ob,arm=two(); ob.data.vertices[5].co=(float("nan"),0,0); return vh.compute_weights(ob,arm)["ok"]
attempt("one point with an invalid position",bad)
def far():
    ob,arm=two(); ob.data.vertices[5].co=(400,0,0); r=vh.compute_weights(ob,arm); return r["ok"],"cube %.2f for a body %.2f thick"%(r["cube_size"],.5)
attempt("one stray vertex 400 units away",far)
