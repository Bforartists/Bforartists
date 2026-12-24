# What it is: measure the two ring maps on a two bone tube with the merged method's cores (issue #7356):
#   screening length -> blend width, and free length -> blend width, both against the natural width.
# Must never: save .blend files.
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *

R = 0.25


def build(res):
    reset()
    v, f = tube((-2, 0, 0), (2, 0, 0), R, 24, 160)
    ob = mesh("tube", v, f)
    arm = armature([("a", (-2, 0, 0), (0, 0, 0)), ("b", (0, 0, 0), (2, 0, 0))])
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode="EDIT")
    arm.data.edit_bones["b"].parent = arm.data.edit_bones["a"]
    arm.data.edit_bones["b"].use_connect = True
    bpy.ops.object.mode_set(mode="OBJECT")
    return ring_heat.Session([ob], arm, dict(resolution=res, radii="measure"))


def width(s, field):
    w = s.weights(field)[:, s.names.index("b")]
    x = np.round(s.points[:, 0], 5)
    u = np.unique(x[np.abs(x) < 1.999])
    y = np.array([w[x == k].mean() for k in u])
    y = np.maximum.accumulate(y) + 1e-9 * np.arange(len(u))
    return float(np.interp(0.9, y, u) - np.interp(0.1, y, u))


def solve(s, K, S):
    f = s.known.copy()
    vh_ring.solve_columns(s.cubes, s.heated, f, K, S, [0, 1], None)
    return f


out = {}
for res in (80, 128):
    s = build(res)
    natural = width(s, s.w0)
    body = s.joints[0]["body"]
    a, b = s.names.index("a"), s.names.index("b")
    rows = {"cubes_per_radius": R / s.h, "body_radius": body, "natural_width_over_body": natural / body,
            "narrow": {}, "free": {}}
    for l in (0.06, 0.1, 0.18, 0.25, 0.35, 0.5, 0.8, 1.5, 3.0, 6.0):
        K, S = vh_ring.core_terms(s.centres, s.h, s.joints, s.ties, [])
        k = np.where(np.abs(s.centres[:, 0]) < 8 * R, (s.h / max(l * body, 0.25 * s.h)) ** 2, 0).astype(np.float32)
        side = np.clip(s.centres[:, 0] / s.h + 0.5, 0, 1).astype(np.float32)
        S[:, b] += k * side
        S[:, a] += k * (1 - side)
        rows["narrow"][l] = width(s, solve(s, K + k, S)) / natural
    for d in (0.25, 0.5, 1.0, 2.0, 3.0, 4.0, 6.0):
        K, S = vh_ring.core_terms(s.centres, s.h, s.joints, s.ties, [(0, d * body)])
        rows["free"][d] = width(s, solve(s, K, S)) / natural
    out[res] = rows
    print(json.dumps({res: rows}), flush=True)
save_json("maps.json", out)
