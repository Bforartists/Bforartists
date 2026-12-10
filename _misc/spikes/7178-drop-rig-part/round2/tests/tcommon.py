import sys, os, json, statistics, math, random
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "code"))
import bpy
from mathutils import Vector, Matrix


def args():
    return sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []


def stats(xs):
    xs = sorted(x for x in xs if x is not None)
    if not xs:
        return dict(n=0)
    return dict(n=len(xs), median=statistics.median(xs), max=xs[-1], min=xs[0], mean=sum(xs) / len(xs))


def write_json(name, data):
    p = os.path.join(ROOT, "results", name)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    json.dump(data, open(p, "w"), indent=1, default=str)
    return p


def poly_dist(p, poly):
    """distance from point p to the polyline poly (list of Vector)"""
    best = 1e9
    for a, b in zip(poly, poly[1:]):
        ab = b - a
        t = max(0.0, min(1.0, (p - a).dot(ab) / ab.length_squared))
        best = min(best, (p - (a + ab * t)).length)
    return best
