import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from lib import *
import random
random.seed(1)
NB = 200
def build(nlayers, nbones=NB):
    reset()
    sc = bpy.context.scene; sc.frame_start = 1; sc.frame_end = 100
    rig = new_armature("Rig", nbones, chain=True)
    rig.animation_data_create(); ad = rig.animation_data
    names = [b.name for b in rig.pose.bones]
    def full_body(seed, absolute):
        rnd = random.Random(seed); d = {}
        for n in names:
            for i in range(3):
                d[('pose.bones["%s"].location' % n, i)] = [(f, 0.01*rnd.uniform(-1,1)) for f in (1, 50, 100)]
                d[('pose.bones["%s"].scale' % n, i)] = [(f, 1.0+0.01*rnd.uniform(-1,1)) for f in (1, 50, 100)]
            qs = [Quaternion((0,0,1), 0.1*rnd.uniform(-1,1)) for f in (1,50,100)]
            for i in range(4):
                d[('pose.bones["%s"].rotation_quaternion' % n, i)] = [(f, qs[k][i]) for k, f in enumerate((1,50,100))]
        return d
    t0 = time.perf_counter()
    act, s = make_action("base", rig, full_body(0, True)); add_strip(ad, act, s, blend='REPLACE')
    for k in range(nlayers):
        a, sl = make_action("layer%d" % k, rig, full_body(k+1, False)); add_strip(ad, a, sl, blend='COMBINE', name="L%d" % k)
    build_t = time.perf_counter() - t0
    return rig, build_t

def measure(rig, frames=100, rounds=3):
    sc = bpy.context.scene
    best = None
    for r in range(rounds):
        t0 = time.perf_counter()
        for f in range(1, frames+1):
            sc.frame_set(f)
        dt = (time.perf_counter() - t0) / frames * 1000
        best = dt if best is None or dt < best else best
    return best

print("python", __import__('sys').version.split()[0], "| bones", NB, "| 3 loc + 4 quat + 3 scale = 10 fcurves/bone/layer (%d fcurves per layer) | 3 keys each" % (NB*10))
rows = []
for n in (0, 1, 3, 6):
    rig, bt = build(n)
    ms = measure(rig)
    rows.append((n, ms)); print("RESULT layers=%d (plus 1 base strip): %.2f ms per frame_set (best of 3 rounds of 100 frames) | setup %.1f s" % (n, ms, bt))
base = rows[0][1]
print("increase per Combine layer vs base only: ", [(n, round(ms - base, 2)) for n, ms in rows[1:]])
# also with the layers as plain stacked Replace to compare cost of mode
rig, bt = build(3)
for t in list(rig.animation_data.nla_tracks)[1:]:
    t.strips[0].blend_type = 'REPLACE'
print("RESULT 3 layers as REPLACE: %.2f ms per frame_set" % measure(rig))
# idle cost of frame_set with no animation at all
rig, bt = build(0)
rig.animation_data.nla_tracks.remove(rig.animation_data.nla_tracks[0])
print("RESULT no animation at all: %.2f ms per frame_set" % measure(rig))

print("== sanity: evaluation really happens (6 layers)")
rig, bt = build(6)
dg = bpy.context.evaluated_depsgraph_get()
sc = bpy.context.scene
vals = []
for f in (1, 50, 100):
    sc.frame_set(f); dg = bpy.context.evaluated_depsgraph_get()
    ob = rig.evaluated_get(dg)
    vals.append((round(rig.pose.bones["b199"].location[0], 5), round(ob.pose.bones["b199"].matrix.translation.x, 5)))
print("b199 original loc.x vs evaluated matrix x at frames 1,50,100:", vals)
# also the cost when the evaluated result is forced (reads a deep bone's matrix each frame)
t0 = time.perf_counter()
for f in range(1, 101):
    sc.frame_set(f); dg = bpy.context.evaluated_depsgraph_get(); m = rig.evaluated_get(dg).pose.bones["b199"].matrix
print("RESULT 6 layers incl. forcing depsgraph + reading deepest bone matrix: %.2f ms per frame" % ((time.perf_counter()-t0)/100*1000))
