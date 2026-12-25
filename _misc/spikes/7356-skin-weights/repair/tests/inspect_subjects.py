# Issue #7356: list pieces and sizes of the test subjects. Must never save the files.
import os
import bpy, sys, numpy as np
for subj in ["biped_light","biped_heavy","hand_realistic","quad_dog","head_stylized"]:
    bpy.ops.wm.open_mainfile(filepath=os.path.join(os.environ.get("SKIN_RIGS", "testdata/rigs"), "rigify__%s.blend")%subj, load_ui=False)
    for o in bpy.data.objects:
        if o.type=="ARMATURE":
            print("ARM",subj,o.name,sum(b.use_deform for b in o.data.bones),len(o.data.bones),o.scale[:])
        if o.type=="MESH":
            me=o.data
            par=list(range(len(me.vertices)))
            def f(i):
                while par[i]!=i: par[i]=par[par[i]]; i=par[i]
                return i
            for e in me.edges:
                a,b=f(e.vertices[0]),f(e.vertices[1])
                if a!=b: par[a]=b
            roots=[f(i) for i in range(len(me.vertices))]
            _,c=np.unique(roots,return_counts=True)
            print("MESH",subj,o.name,len(me.vertices),len(me.polygons),"pieces",len(c),sorted(c)[::-1][:12],"mods",[m.type for m in o.modifiers],"parent",o.parent and o.parent.name,"dim",[round(d,3) for d in o.dimensions],o.hide_viewport,o.visible_get())
