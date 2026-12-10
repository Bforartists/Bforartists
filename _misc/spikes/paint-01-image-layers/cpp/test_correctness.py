import bpy, numpy as np, sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *

def over_straight(base, top, op):  # straight alpha byte semantic
    a = top[3] * op
    ba = base[3]
    oa = a + ba * (1 - a)
    rgb = (top[:3] * a + base[:3] * ba * (1 - a)) / max(oa, 1e-9)
    return np.array([*rgb, oa])

def over_premul(base, top, op):
    t = top * op
    return t + base * (1 - t[3])

results = []
def check(name, flat, expected, tol):
    px = np.empty(flat.size[0] * flat.size[1] * 4, dtype=np.float32)
    flat.pixels.foreach_get(px)
    px = px.reshape(-1, 4)
    err = np.abs(px - np.array(expected)).max()
    ok = err <= tol
    results.append((name, ok, err, px[0].tolist(), list(expected)))

for flt in (False, True):
    tag = "float" if flt else "byte"
    over = over_premul if flt else over_straight
    flat = make_img("flat_" + tag, 64, 64, flt)
    base = np.array([0.2, 0.4, 0.6, 1.0]); mid = np.array([0.8, 0.1, 0.1, 0.5]) if not flt else np.array([0.4, 0.05, 0.05, 0.5])
    # mix + opacity 0.5, hidden, reference
    build_stack(flat, [
        dict(name="base", color=base),
        dict(name="mid", color=mid, opacity=0.5),
        dict(name="hidden", color=[0, 1, 0, 1], visible=0),
        dict(name="ref", color=[0, 0, 1, 1], reference=1),
    ])
    r = bpy.ops.image.bfa_layers_flatten(image=flat.name)
    check(tag + " mix+opacity, hidden and reference ignored", flat, over(base, mid, 0.5), 0.01)
    # all layers mix opacity 1 on base
    flat2 = make_img("flat2_" + tag, 64, 64, flt)
    build_stack(flat2, [dict(name="base", color=base), dict(name="mid", color=mid, opacity=1.0)])
    bpy.ops.image.bfa_layers_flatten(image=flat2.name)
    check(tag + " mix opacity 1", flat2, over(base, mid, 1.0), 0.01)
    # ADD blend
    flat3 = make_img("flat3_" + tag, 64, 64, flt)
    add = np.array([0.1, 0.2, 0.3, 1.0])
    build_stack(flat3, [dict(name="base", color=base), dict(name="add", color=add, blend=1)])
    bpy.ops.image.bfa_layers_flatten(image=flat3.name)
    check(tag + " ADD blend (expect base+add, clamped)", flat3, np.minimum(base + add * [1, 1, 1, 0] , 1) * [1, 1, 1, 0] + [0, 0, 0, 1], 0.02)
    # rectangle: only the rect changes
    flat4 = make_img("flat4_" + tag, 64, 64, flt)
    build_stack(flat4, [dict(name="base", color=base)])
    bpy.ops.image.bfa_layers_flatten(image=flat4.name, x=8, y=8, width=16, height=16)
    px = np.empty(64 * 64 * 4, dtype=np.float32); flat4.pixels.foreach_get(px); px = px.reshape(64, 64, 4)
    inside = np.abs(px[10, 10] - base).max() < 0.01
    outside = np.abs(px[40, 40] - [0, 0, 0, 1]).max() < 0.001 and np.abs(px[0, 0] - [0, 0, 0, 1]).max() < 0.001  # new images start opaque black
    results.append((tag + " rect flatten (inside blended, outside untouched)", inside and outside, 0, px[10, 10].tolist(), px[40, 40].tolist()))

# not layered image
plain = make_img("plain", 8, 8, False)
try:
    bpy.ops.image.bfa_layers_flatten(image="plain")
    results.append(("non-layered image gives error", False, 0, [], []))
except RuntimeError as e:
    results.append(("non-layered image gives error", True, 0, [str(e).strip()[:60]], []))
# ill-typed
bad = make_img("bad", 8, 8, False)
bad["bfa_paint"] = {"version": "1", "count": 2}
try:
    bpy.ops.image.bfa_layers_flatten(image="bad")
    results.append(("ill-typed props treated as not layered", False, 0, [], []))
except RuntimeError:
    results.append(("ill-typed props treated as not layered", True, 0, [], []))

for n, ok, err, got, exp in results:
    print("RESULT %-60s %s maxerr=%.4f got=%s exp=%s" % (n, "PASS" if ok else "FAIL", err, np.round(got, 3).tolist() if got and not isinstance(got[0], str) else got, np.round(exp, 3).tolist() if exp else ""))
