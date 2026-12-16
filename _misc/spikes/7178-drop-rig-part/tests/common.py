import sys, os, json, statistics
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "code"))
import bpy
from mathutils import Vector, Matrix


def args():
    return sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []


def load_refs(subject):
    r = json.load(open(os.path.join(ROOT, "blend", "ref_%s.json" % subject)))
    return r


def seg_dist(p, a, b):
    """distance from p to the segment a-b, plus (along fraction 0..1, across distance)"""
    ab = b - a
    t = max(0.0, min(1.0, (p - a).dot(ab) / ab.length_squared))
    return (p - (a + ab * t)).length, t


def axis_split(p, a, b):
    """error of p against the bone axis a-b: (along, across) in metres; along is the signed part on the axis direction measured from the line's projection"""
    ab = (b - a).normalized()
    v = p - a
    al = v.dot(ab)
    across = (v - ab * al).length
    return al, across


def stats(xs):
    xs = sorted(xs)
    if not xs:
        return dict(n=0)
    return dict(n=len(xs), median=statistics.median(xs), max=xs[-1], min=xs[0], mean=sum(xs) / len(xs))


def write_json(name, data):
    p = os.path.join(ROOT, "results", name)
    json.dump(data, open(p, "w"), indent=1)
    return p
