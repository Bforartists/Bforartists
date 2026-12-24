# What it is: the step at the protect border at several cube sizes and hold depths (issue #7356 review).
# Must never: save files.
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
import vh_marks
for res in (None, 128, 256):
    for depth in (0., .5, 1.):
        reset(); V, F = tube((-2,0,0),(2,0,0),.25,24,80); ob = mesh("t",V,F); arm = armature([("a",(-2,0,0),(0,0,0)),("b",(0,0,0),(2,0,0))]); q = np.array(V)
        bpy.context.view_layer.objects.active = arm; bpy.ops.object.mode_set(mode="EDIT"); e = arm.data.edit_bones; e["b"].parent = e["a"]; bpy.ops.object.mode_set(mode="OBJECT")
        A = (np.abs(q[:,0]) < .5) & (q[:,2] > .05)
        for n, x in (("a",.2),("b",.8),(vh_marks.PROTECT,1.)): ob.vertex_groups.new(name=n).add([int(i) for i in np.flatnonzero(A)], x, "REPLACE")
        s = ring_heat.Session([ob], arm, dict(resolution=res, protect_depth=depth)); w = s.weights(); E = np.array([x.vertices[:] for x in ob.data.edges]); bd = A[E[:,0]] != A[E[:,1]]; st = np.abs(w[E[:,0]]-w[E[:,1]]).sum(1)/2
        print("cubes across the tube %4.1f depth %.1f: border step mean %.2f max %.2f; far side, opposite the paint: changed by up to %.2f" % (.5/s.h, depth, st[bd].mean(), st[bd].max(), np.abs(w[(q[:,2] < -.2)][:,1]-(q[(q[:,2] < -.2)][:,0] > 0)).max()), flush=True)
