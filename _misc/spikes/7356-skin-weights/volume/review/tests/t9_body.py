# What it is: elbow and knee of real bodies at 90 degrees, today / record / sharpness 2 / bone core; picture and litres (#7356 review).
import os, sys; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from base import *
S=ARGS[0]; characters.SUBJECT=S; imgs={}
P={"solid_rule":"centre","core":.5,"tie":100.,"threads":4}
for name,o in(("today",None),("touch",{"threads":4}),("touch sharp 2",{"sharpness":2.,"threads":4}),("centre core",P)):
    meshes,arm=characters.load(); names=[b.name for b in arm.data.bones]; pts,tris=characters.geometry(meshes); seg=[(np.array(b.head_local),np.array(b.tail_local)) for b in arm.data.bones]
    if o is None: C.auto_weights(meshes,arm); w=C.normalised(C.read_weights(meshes,names))
    else: r,d=solve(meshes,arm,write=True,**o); w=d["weights"]
    rest=np.concatenate([metrics.evaluated(m) for m in meshes]); body=tris[(tris<len(meshes[0].data.vertices)).all(1)]; row=[]
    for lab,(b,deg,ax) in characters.BENDS[S].items():
        metrics.bend(arm,b,deg,ax); p=np.concatenate([metrics.evaluated(m) for m in meshes]); row.append("%s %.2f l"%(lab,1000*(metrics.volume(p,body)-metrics.volume(rest,body))))
        bn=arm.data.bones[b]; j=np.array(bn.head_local); near=np.linalg.norm(p-j,axis=1)<bn.length*.9; k=near[tris].all(1); u=np.unique(tris[k]); m=np.full(len(p),-1); m[u]=np.arange(len(u)); q=names.index(b); kids=[i for i,n in enumerate(names) if n.startswith(b.split(".")[0]) or (b[:9]=="DEF-forea" and n.startswith("DEF-hand"))]
        img=draw.render(p[u],m[tris[k]],draw.heat(w[u][:,kids].sum(1)),"top" if lab=="elbow" else "side",300); draw.text(img,4,4,name); imgs.setdefault(lab,[]).append(img); metrics.reset_pose(arm)
    print(S,name,row,{k:(round(100*v["mean"],2),round(100*v["over_10pc"],1)) for k,v in characters.leaks(w,pts,seg,names).items()},flush=True)
for k,v in imgs.items(): draw.png(os.path.join(OUT,"%s_%s.png"%(S,k)),draw.side_by_side(*v))
