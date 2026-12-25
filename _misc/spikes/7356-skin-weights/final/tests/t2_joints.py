# What it is: one ring at a time on real characters (issue #7356 review): is the blend monotonic, how far away do
#   weights change, and does the local drag give what a full solve gives, also when neighbour rings are wide.
# Must never: save .blend files. usage: t2_joints.py <case> <joint names, comma>
from pathlib import Path; import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from realcommon import *
a = sys.argv[sys.argv.index("--")+1:]
c = Case(a[0]); arm, ms = c.build(); t = time.perf_counter(); s = ring_heat.Session(ms, arm, {}); print("session %.0f s, cubes %d, points %d" % (time.perf_counter()-t, s.cubes.n, len(s.points)))
base = list(s.radii); F0 = s.field.copy(); w0 = s.weights()
def blend(j):
    p, q = s.field[:, j["parent"]], s.field[:, j["child"]]; t = np.maximum(p+q, 1e-9)
    near = np.linalg.norm(s.centres - j["centre"], axis=1) < 8*j["body"]
    k = s.h**3 / (np.pi * j["body"]**3)                  # pair overlap, and the child against everything else
    return float((4*p*q/t)[near].sum() * k), float((4*q*(1-q))[near].sum() * k)
def restore(): s.radii, s.field = list(base), F0.copy()
for name in a[1].split(","):
    J = next((i for i, j in enumerate(s.joints) if j["name"] == name), None)
    if J is None: print("no joint", name); continue
    j = s.joints[J]; dist = np.linalg.norm(s.points - j["centre"], axis=1)
    print("%s ring %.4f, parent length %.2f child length %.2f (in rings), parent's children %d" % (name, base[J], j["length_p"]/j["body"], j["length_c"]/j["body"], sum(x["parent"] == j["parent"] for x in s.joints)))
    for f in (0.25, .5, .75, 1, 1.5, 2, 3, 4):
        restore(); s.radii[J] = f*base[J]; s.resolve(); w = s.weights(); d = np.abs(w-w0).sum(1)/2
        reach = 1.25*vh_ring.ZONE*j["body"] + max(0., vh_ring.NATURAL_WIDTH*f*base[J] - vh_ring.NATURAL_WIDTH*j["body"])
        far = dist > reach; full = w; b = blend(j); restore(); info = s.drag(name, f*base[J], write=False); q = np.abs(s.weights()-full).sum(1)/2
        print("  x%-4g blend pair %6.2f child/rest %6.2f  moved>0.1: %4d  outside reach: max %.3f n>0.05 %d | local %.2fs vs full: max %.3f n>0.05 %d" % (f, *b, (d > .1).sum(), d[far].max() if far.any() else 0, (d[far] > .05).sum(), info["total_s"], q.max(), (q > .05).sum()), flush=True)
# neighbours wide
print("-- all rings at 2, then one more ring dragged from 2 to 4 and to 0.25")
s.radii = [2*r for r in base]; s.resolve(); G0, r2 = s.field.copy(), list(s.radii); wg = s.weights()
for name in a[1].split(","):
    J = next((i for i, j in enumerate(s.joints) if j["name"] == name), None)
    if J is None: continue
    j = s.joints[J]; dist = np.linalg.norm(s.points - j["centre"], axis=1)
    for f in (4, .25):
        s.radii, s.field = list(r2), G0.copy(); s.radii[J] = f*base[J]; s.resolve(); full = s.weights(); b = blend(j)
        d = np.abs(full-wg).sum(1)/2; s.radii, s.field = list(r2), G0.copy(); b0 = blend(j); s.drag(name, f*base[J], write=False); q = np.abs(s.weights()-full).sum(1)/2
        reach = 1.25*vh_ring.ZONE*j["body"] + max(0., vh_ring.NATURAL_WIDTH*f*base[J] - vh_ring.NATURAL_WIDTH*j["body"]); far = dist > reach
        print("  %-18s 2 -> %-4g pair %.2f, child %.2f -> pair %.2f, child %.2f, outside reach max %.3f n>0.05 %d; local vs full max %.3f mean of changed %.3f n>0.05 %d" % (name, f, *b0, *b, d[far].max() if far.any() else 0, (d[far] > .05).sum(), q.max(), q[d > .02].mean() if (d > .02).any() else 0, (q > .05).sum()), flush=True)
