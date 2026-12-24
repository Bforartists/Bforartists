# What it is: the ring on the thick core base, on a two bone tube (issue #7356): choose core and tie, measure
#   the two width maps, joint position against the cube grid, short bones.
# Must never: save .blend files.
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
import draw, metrics
exec(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "tube.py")).read().split("def main():")[0])
R = 0.25
OUT = {}


def build(joint=0.0, child=None, rings=160, length=4.0):
    reset()
    v, f = tube((-length / 2, 0, 0), (length / 2, 0, 0), R, 24, rings)
    ob = mesh("tube", v, f)
    end = length / 2 if child is None else joint + child
    arm = armature([("a", (-length / 2, 0, 0), (joint, 0, 0)), ("b", (joint, 0, 0), (end, 0, 0))])
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode="EDIT")
    arm.data.edit_bones["b"].parent = arm.data.edit_bones["a"]
    arm.data.edit_bones["b"].use_connect = True
    bpy.ops.object.mode_set(mode="OBJECT")
    return ob, arm


def got(ob, arm, res=128, **opt):
    s = ring_heat.Session([ob], arm, dict(resolution=res, radii="measure", **opt))
    w = s.weights()
    w = w[:, [s.names.index("a"), s.names.index("b")]]
    x, y = profile(w, s.points)
    return s, w, x, y


def mid(x, y):
    return float(np.interp(0.5, y, x))


def main():
    OUT["core_tie"] = {}
    ONLY_MAPS = True
    for core in ():
        for tie in (30.0, 100.0, 300.0):
            row = {}
            for res in ((64, 128, 256) if tie == 100 else (128,)):
                ob, arm = build()
                s, w, x, y = got(ob, arm, res, core=core, tie=tie, ring=False)
                row[res] = round(width(x, y) / R, 3)
            OUT["core_tie"]["%g/%g" % (core, tie)] = row
            print("core", core, "tie", tie, row, flush=True)
    for core in (0.6,):
        ob, arm = build()
        s, w, x, y = got(ob, arm, core=core, ring=False)
        body = s.joints[0]["body"]
        rows = {}
        for d in (0, 0.5, 1, 2, 3, 4, 6):
            K, S = vh_ring.core_terms(s.centres, s.h, s.joints, s.ties, [(0, d * body)])
            f = s.known.copy()
            vh_ring.solve_columns(s.cubes, s.heated & ~s.fixed, f, K, S, [0, 1], None)
            x, y = profile(s.weights(f)[:, [s.names.index("a"), s.names.index("b")]], s.points)
            rows[d] = round(width(x, y) / R, 3)
        OUT["free_%g" % core] = rows
        print("free length, core", core, rows, flush=True)
        rows = {}
        for l in (0.1, 0.18, 0.25, 0.35, 0.5, 0.8, 1.5):
            K, S = vh_ring.core_terms(s.centres, s.h, s.joints, s.ties, [])
            k = np.where(np.abs(s.centres[:, 0]) < 8 * R, (s.h / (l * R)) ** 2, 0).astype(np.float32)
            side = np.clip(s.centres[:, 0] / s.h + 0.5, 0, 1).astype(np.float32)
            a, b = s.names.index("a"), s.names.index("b")
            S[:, b] += k * side
            S[:, a] += k * (1 - side)
            f = s.known.copy()
            vh_ring.solve_columns(s.cubes, s.heated, f, K + k, S, [0, 1], None)
            x, y = profile(s.weights(f)[:, [a, b]], s.points)
            rows[l] = round(width(x, y) / R, 3)
        OUT["screen_%g" % core] = rows
        print("screen length/R, core", core, rows, flush=True)
    save_json("tube2_maps_core06.json", OUT)


main()
