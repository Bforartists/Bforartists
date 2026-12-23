# Unit test of the curve edits (#7179): random curves of every interpolation and handle type; pinning a key must not
# change the curve, moving the key at F may only change the two segments that touch it.
import sys, os, random; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
ops = load_ops()
rnd = random.Random(7179)
fresh(); r = rig()
TYPES = ['AUTO_CLAMPED', 'AUTO', 'VECTOR', 'ALIGNED', 'FREE']
XS = [x / 8 for x in range(-80, 60 * 8)]
res = {}
for mode, interps in (("bezier_linear_constant", ['BEZIER', 'BEZIER', 'BEZIER', 'LINEAR', 'CONSTANT']), ("easing", ['SINE', 'CUBIC', 'BOUNCE', 'BEZIER'])):
    worst_pin = worst_int = worst_set = 0.0
    freed = total = 0
    for trial in range(400):
        if r.animation_data: r.animation_data_clear()
        fc = ops.make_curve(r, ('pose.bones["fk_hand.L"].location', 0), "g")
        fc.auto_smoothing = rnd.choice(['CONT_ACCEL', 'NONE'])
        for x in sorted(rnd.sample(range(0, 50), rnd.randint(1, 7))):
            k = fc.keyframe_points.insert(x, rnd.uniform(-2, 2))
        for k in fc.keyframe_points:
            k.interpolation = rnd.choice(interps)
            t = rnd.choice(TYPES); k.handle_left_type = k.handle_right_type = t
            if t == 'FREE':
                k.handle_left = (k.co.x - rnd.uniform(0, 9), rnd.uniform(-3, 3)); k.handle_right = (k.co.x + rnd.uniform(0, 9), rnd.uniform(-3, 3))
        fc.extrapolation = 'CONSTANT'
        fc.update()
        a = [fc.evaluate(x) for x in XS]
        F = rnd.randint(-3, 55)
        ops.pin(fc, F - 1); ops.pin(fc, F)
        b = [fc.evaluate(x) for x in XS]
        worst_pin = max(worst_pin, max(abs(p - q) for p, q in zip(a, b)))
        worst_int = max(worst_int, max(abs(p - q) for x, p, q in zip(XS, a, b) if x == int(x)))
        frames = [k.co.x for k in fc.keyframe_points]
        nxt = min((x for x in frames if x > F), default=None)
        ops.set_key(fc, F, rnd.uniform(-2, 2))
        c = [fc.evaluate(x) for x in XS]
        for x, p, q in zip(XS, b, c):
            if x <= F - 1 or (nxt is not None and x >= nxt):
                worst_set = max(worst_set, abs(p - q))
    res[mode] = {"trials": 400, "pin_change_all_subframes": worst_pin, "pin_change_whole_frames": worst_int,
                 "set_change_outside_neighbour_segments": worst_set}
save_json("t0_pin", res)
for k, v in res.items():
    print("PIN", k, v)
