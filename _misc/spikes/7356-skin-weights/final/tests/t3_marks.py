# What it is: how cut and protect fail (issue #7356 review): open lines, painted bands, flipped normals, mark on one
#   side only, closed islands; protect with odd sums, never painted, over a whole bone, with clothes, over everything.
# Must never: save .blend files.
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
import vh_marks
src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "prototype_marks.py")).read()
exec(src[src.index("def extrude("):src.index("def run(obs")])
which = sys.argv[sys.argv.index("--")+1:] or ["web", "protect"]
def parent(arm):
    bpy.context.view_layer.objects.active = arm; bpy.ops.object.mode_set(mode="EDIT")
    e = arm.data.edit_bones; e["b"].parent = e["a"]; bpy.ops.object.mode_set(mode="OBJECT")
if "web" in which:
    R, d, t = 0.1, 0.13, 0.03
    hh = lambda x: np.maximum(np.sqrt(np.maximum(R*R - (np.abs(x)-d)**2, 0)), np.where(np.abs(x) < d, t, 0))
    v, f = extrude(hh, -d-R, d+R, 1.0); f = f[:-120] + [q[::-1] for q in f[-120:]]; p = np.array(v);  # its end caps are wound inwards: put right
    xs = np.unique(np.round(np.abs(p[:, 0]), 6)); mid = np.abs(p[:, 0]) < xs[0]+1e-5; top = p[:, 2] > 0
    band = lambda k: np.abs(p[:, 0]) < xs[min(k, len(xs)-1)]+1e-5
    marks = {"none": mid & False, "line, one side": mid & top, "line, both sides": mid, "line stops at 80 %": mid & top & (p[:, 1] < .8), "line stops at 50 %": mid & top & (p[:, 1] < .5),
             "line, every 6th point missing": mid & top & (np.round(p[:, 1]*60).astype(int) % 6 != 0),
             "painted band 3 points wide": band(1) & top, "painted band 5 points wide": band(2) & top, "band 3 wide, both sides": band(1)}
    print("columns near the middle:", xs[:4])
    for ringon in (False, True):
        for flip in (False, True):
            for n, m in marks.items():
                if flip and n not in ("line, one side", "line, both sides"): continue
                reset(); ob = mesh("web", v, [q[::-1] for q in f] if flip else f); arm = armature([("a", (-d, .05, 0), (-d, .95, 0)), ("b", (d, .05, 0), (d, .95, 0))]); parent(arm)
                set_group(ob, vh_marks.CUT, np.flatnonzero(m)); r = ring_heat.compute_weights([ob], arm, dict(ring=ringon)); w = read_weights([ob], ["a", "b"])
                other = np.where(p[:, 0] < 0, w[:, 1], w[:, 0]); fing = np.abs(p[:, 0]) > d-.4*R
                print("ring %-5s flipped %-5s %-30s links cut %4d leak mean %.2f max %.1f %%  ok=%s %s" % (ringon, flip, n, r["cut_links"], 100*other[fing].mean(), 100*other[fing].max(), r["ok"], r.get("warnings", "")), flush=True)
    # a closed island: a patch of one finger marked as an outline all round, no bone inside
    reset(); V, F_ = tube((0,0,0),(2,0,0),.25,24,60); ob = mesh("t", V, F_); arm = armature([("a",(0,0,0),(1,0,0)),("b",(1,0,0),(2,0,0))]); q = np.array(V)
if "protect" in which:
    def rig():
        reset(); V, F_ = tube((-2,0,0),(2,0,0),.25,24,80); ob = mesh("tube", V, F_); arm = armature([("a",(-2,0,0),(0,0,0)),("b",(0,0,0),(2,0,0))]); parent(arm); return ob, arm, np.array(V)
    def paint(ob, area, wa, wb):
        for n, x in (("a", wa), ("b", wb)):
            g = ob.vertex_groups.get(n) or ob.vertex_groups.new(name=n)
            if x > 0: g.add([int(i) for i in np.flatnonzero(area)], x, "REPLACE")
        set_group(ob, vh_marks.PROTECT, np.flatnonzero(area))
    for label, wa, wb, sel in (("painted 0.2/0.8", .2, .8, lambda q: (np.abs(q[:,0])<.5)&(q[:,2]>.05)), ("sum 0.3 (0.1/0.2)", .1, .2, lambda q: (np.abs(q[:,0])<.5)&(q[:,2]>.05)),
                               ("sum 1.6 (0.8/0.8)", .8, .8, lambda q: (np.abs(q[:,0])<.5)&(q[:,2]>.05)), ("marked, never painted", 0, 0, lambda q: (np.abs(q[:,0])<.5)&(q[:,2]>.05)),
                               ("whole bone b, painted to a", 1, 0, lambda q: q[:,0]>0.1), ("everything", .5, .5, lambda q: q[:,0]>-9)):
        ob, arm, q = rig(); A = sel(q); paint(ob, A, wa, wb); before = read_weights([ob], ["a","b"])
        try: r = ring_heat.compute_weights([ob], arm, {})
        except Exception as ex: print("%-30s FAILS %s: %s" % (label, type(ex).__name__, ex)); continue
        w = read_weights([ob], ["a","b"]); e = np.array([x.vertices[:] for x in ob.data.edges]); bd = A[e[:,0]] != A[e[:,1]]; n = w/np.maximum(w.sum(1, keepdims=True), 1e-9)
        step = np.abs(n[e[:,0]]-n[e[:,1]]).sum(1)/2
        print("%-30s protected changed %.3f, points with no weight %d (reported %d, ok=%s), border step mean %.2f max %.2f, b beyond x=1: %.2f" % (label, np.abs(w[A]-before[A]).max(), (w.sum(1)<1e-4).sum(), r["points_without_weight"], r["ok"], step[bd].mean() if bd.any() else 0, step[bd].max() if bd.any() else 0, w[(q[:,0]>1)][:,1].mean()), flush=True)
    # locked group, and clothes over protected cloth points
    ob, arm, q = rig(); V, F_ = tube((-1,0,0),(1,0,0),.28,24,40,caps=False); c = mesh("cloth", V, F_); cq = np.array(V); A = np.abs(cq[:,0])<.3; paint(c, A, .9, .1); b0 = read_weights([c],["a","b"])
    ring_heat.compute_weights([ob, c], arm, dict(clothes=["cloth"])); print("clothes copy over protected cloth points: changed by up to %.2f" % np.abs(read_weights([c],["a","b"])[A]-b0[A]).max())
    ob, arm, q = rig(); paint(ob, q[:,0]<9, .5, .5); ob.vertex_groups.remove(ob.vertex_groups[vh_marks.PROTECT]); ob.vertex_groups["a"].lock_weight = True; b0 = read_weights([ob],["a","b"])
    r = ring_heat.compute_weights([ob], arm, {}); print("locked group a: changed by up to %.2f, reply says: %s" % (np.abs(read_weights([ob],["a","b"])[:,0]-b0[:,0]).max(), r["message"]))
