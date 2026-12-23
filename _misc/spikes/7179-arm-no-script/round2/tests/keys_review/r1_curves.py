# Fuzz of the curve editing code alone: random curves (all interpolations, handle types, fractional keys), then pin / set_key.
# Measured: largest change of the curve in the protected range, sampled 20 times per frame.
import os, sys; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rcommon import *
act = bpy.data.actions.new("fuzz"); slot = act.slots.new(id_type='OBJECT', name="x")
cb = O.anim_utils.action_ensure_channelbag_for_slot(act, slot)
HT = ['AUTO_CLAMPED', 'AUTO', 'VECTOR', 'ALIGNED', 'FREE']


def make(rnd, interps, frac, types=HT, n=None):
    while len(cb.fcurves): cb.fcurves.remove(cb.fcurves[0])
    fc = cb.fcurves.new("location", index=0)
    if rnd.random() < .5: fc.auto_smoothing = 'NONE'
    xs = set()
    n = n or rnd.randint(1, 7)
    while len(xs) < n:
        xs.add(round(rnd.uniform(-20, 60), 2) if frac else rnd.randint(-20, 60))
    for x in sorted(xs): fc.keyframe_points.insert(x, rnd.uniform(-2, 2))
    for k in fc.keyframe_points:
        k.interpolation = rnd.choice(interps); k.easing = rnd.choice(['AUTO', 'EASE_IN', 'EASE_OUT', 'EASE_IN_OUT'])
        t = rnd.choice(types); k.handle_left_type = k.handle_right_type = t
        if t in ('ALIGNED', 'FREE'):
            d, s = rnd.uniform(.1, 25), rnd.uniform(-1, 1)
            k.handle_left = (k.co.x - d, k.co.y - s); k.handle_right = (k.co.x + d, k.co.y + s)
    fc.update()
    return fc


def fuzz(interps, frac, N=400, only=None, types=HT):
    worst = {"pin": (0, -1), "set": (0, -1), "one_before": (0, -1), "one_after_end": (0, -1), "pin_whole_frames": (0, -1)}
    errors, freed, total, first = 0, 0, 0, None
    grid = [i / 20 for i in range(-25 * 20, 65 * 20)]
    def up(name, a, b, pick, seed):
        for x, p, q in zip(grid, a, b):
            if pick(x) and abs(p - q) > worst[name][0]: worst[name] = (abs(p - q), seed)
    for seed in range(N):
        rnd = random.Random(seed)
        try:
            fc = make(rnd, interps, frac, types)
            base = [fc.evaluate(x) for x in grid]
            F = rnd.randint(-22, 62)
            O.pin(fc, F)
            a = [fc.evaluate(x) for x in grid]
            up("pin", base, a, lambda x: True, seed); up("pin_whole_frames", base, a, lambda x: x == int(x), seed)
            i = O.key_index(fc, F)
            lo = fc.keyframe_points[i - 1].co.x if i > 0 else -99
            hi = fc.keyframe_points[i + 1].co.x if i + 1 < len(fc.keyframe_points) else 99
            O.set_key(fc, F, fc.evaluate(F) + 1.0)
            up("set", a, [fc.evaluate(x) for x in grid], lambda x: x < lo or x > hi, seed)
            # the whole thing as the operator does it: hold at F-1, new value at F, `end` fixed
            fc = make(random.Random(seed), interps, frac, types)
            t0 = sum(k.handle_left_type != 'FREE' for k in fc.keyframe_points); total += t0
            end = F + rnd.randint(2, 12)
            O.pin(fc, end); O.pin(fc, F - 1); O.pin(fc, F)
            fc.keyframe_points[O.key_index(fc, F - 1)].interpolation = 'CONSTANT'
            O.set_key(fc, F, fc.evaluate(F) + 1.0); fc.update(); fc.update()
            b = [fc.evaluate(x) for x in grid]
            up("one_before", base, b, lambda x: x <= F - 1, seed); up("one_after_end", base, b, lambda x: x >= end, seed)
        except Exception as e:
            errors += 1; first = first or "seed %d %s: %s" % (seed, type(e).__name__, e)
    return {**{k: ["%.6f" % v[0], v[1]] for k, v in worst.items()}, "exceptions": errors, "first": first, "runs": N}


for t in HT: show("bezier_int_" + t, fuzz(['BEZIER'], False, types=[t]))
show("bezier_int", fuzz(['BEZIER'], False))
show("bezier_frac", fuzz(['BEZIER'], True))
show("const_lin_bez_frac", fuzz(['BEZIER', 'LINEAR', 'CONSTANT'], True))
show("easing_int", fuzz(['SINE', 'QUAD', 'EXPO', 'CIRC', 'BACK'], False))
show("easing_springy", fuzz(['BOUNCE', 'ELASTIC'], False))
show("easing_frac", fuzz(['SINE', 'CUBIC'], True))


def long_handles(f):
    """one segment 0..20, value 0 to 1, both handles f of the segment long (a normal strong ease); largest curve change by a split at 1..19"""
    w = (0, 0)
    for x in range(1, 20):
        while len(cb.fcurves): cb.fcurves.remove(cb.fcurves[0])
        fc = cb.fcurves.new("location", index=0)
        for a, v in ((0, 0.), (20, 1.)): fc.keyframe_points.insert(a, v)
        for k in fc.keyframe_points:
            k.handle_left_type = k.handle_right_type = 'FREE'
            k.handle_left = (k.co.x - 20 * f, k.co.y); k.handle_right = (k.co.x + 20 * f, k.co.y)
        fc.update(); b = [fc.evaluate(i / 20) for i in range(401)]
        O.pin(fc, x)
        w = max(w, (max(abs(p - fc.evaluate(i / 20)) for i, p in enumerate(b)), x))
    return [round(w[0], 5), w[1]]


for f in (.33, .5, .6, .7, .8, .9, 1.0): show("both_handles_%g_of_the_segment" % f, long_handles(f))


def near(dx):
    fc = make(random.Random(1), ['BEZIER'], False, ['AUTO_CLAMPED'], 3)
    fc.keyframe_points.insert(19 + dx, 5.0); fc.update()
    n = len(fc.keyframe_points); O.pin(fc, 19)
    return {"keys_before": n, "after": len(fc.keyframe_points), "xs": [round(k.co.x, 5) for k in fc.keyframe_points]}


for dx in (0.0005, 0.005, 0.009, 0.02, -0.005): guarded("key_near_the_frame_%g" % dx, lambda: near(dx))


def bake(n):
    while len(cb.fcurves): cb.fcurves.remove(cb.fcurves[0])
    fc = cb.fcurves.new("location", index=0)
    fc.keyframe_points.insert(0, 0.); fc.keyframe_points.insert(n, 1.)
    fc.keyframe_points[0].interpolation = 'SINE'
    t = time.time(); O.pin(fc, n // 2)
    return {"keys": len(fc.keyframe_points), "seconds": round(time.time() - t, 2)}


for n in (100, 1000, 3000): guarded("easing_segment_of_%d_frames_one_curve" % n, lambda: bake(n))
save("r1_curves")
