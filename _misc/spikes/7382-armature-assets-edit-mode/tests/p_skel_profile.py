import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tcommon import *
import numpy as np
from bfa_rigging import guess as G, tube
bpy.ops.wm.open_mainfile(filepath=os.path.join(W, "blend", "arms_test.blend"))
dg = bpy.context.evaluated_depsgraph_get()
sk = bpy.data.objects["Object_4"]
P = G.world_points(dg, [sk])
ctr = P.mean(axis=0)
_u, _s, vt = np.linalg.svd(P[::max(1, len(P)//6000)] - ctr, full_matrices=False)
ax = vt[0]; 
t = (P-ctr)@ax; t0,t1 = np.percentile(t,0.5), np.percentile(t,99.5)
nb=56
edges=np.linspace(t0,t1,nb+1)
for i in range(nb):
    sel=(t>=edges[i])&(t<=edges[i+1])
    if sel.sum()<3: print(i, "empty"); continue
    q=P[sel]; c=q.mean(axis=0)
    r=np.percentile(np.linalg.norm((q-c)-np.outer((q-c)@ax,ax),axis=1),80)
    # extent across
    print("%2d s=%.2f n=%5d r80=%.3f c=(%.2f %.2f %.2f)"%(i,edges[i]-t0,sel.sum(),r,*c))
