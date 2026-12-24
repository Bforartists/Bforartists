# What it is: volume lost near a 90 degree bend, today / record / sharpness 2 / thick bone core, tube and light body (#7356 review).
import os, sys; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from base import *
V=[("today",None),("touch",{}),("touch sharp 2",{"sharpness":2.0}),("centre",{"solid_rule":"centre"}),("centre core .5",{"solid_rule":"centre","core":.5,"tie":100.}),("centre core .5 sharp .7",{"solid_rule":"centre","core":.5,"tie":100.,"sharpness":.7})]
imgs=[]
for name,o in V:
    C.reset(); v,f=C.tube((-2,0,0),(2,0,0),.25,24,80); ob=C.mesh("t",v,f); arm=C.armature([("a",(-2,0,0),(0,0,0)),("b",(0,0,0),(2,0,0))])
    if o is None: C.auto_weights([ob],arm); w=C.normalised(C.read_weights([ob],["a","b"]))
    else: r,d=solve(ob,arm,resolution=128,write=True,**o); w=d["weights"]
    ob.data.calc_loop_triangles(); tr=np.array([t.vertices[:] for t in ob.data.loop_triangles]); rest=metrics.evaluated(ob); x=np.array(v)[:,0]
    row=[]
    for deg in(45,90,120):
        metrics.bend(arm,"b",deg,(0,1,0)); p=metrics.evaluated(ob); row.append((metrics.volume(p,tr)-metrics.volume(rest,tr))/(np.pi*.25**2*1.0)*100)
        if deg==90:
            img=draw.render(p,tr,draw.heat(w[:,1]),"front",330); draw.text(img,4,4,name.replace("sharp","s")); imgs.append(img)
            sec=min(np.linalg.norm(p[np.isclose(x,k)][:,None]-p[np.isclose(x,k)][None],axis=2).max(0).min()/.5 for k in np.unique(x) if abs(k)<.3)
    metrics.reset_pose(arm); u=np.unique(np.round(x,5)); y=np.array([w[np.isclose(x,k,atol=1e-4),1].mean() for k in u]); print("%-24s width/R %.2f  volume lost within 2 radii of the joint: 45/90/120 deg = %s %%, narrowest ring at 90 deg %.0f%% of rest"%(name,(np.interp(.9,y,u)-np.interp(.1,y,u))/.25," / ".join("%.0f"%-k for k in row),100*sec),flush=True)
draw.png(os.path.join(OUT,"elbow_tube.png"),draw.side_by_side(*imgs))
