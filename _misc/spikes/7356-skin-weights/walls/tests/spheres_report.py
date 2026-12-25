# What it is: how well does the sphere radius along a bone match the real half thickness of the part (#7356).
# Must never: save .blend files.
import os, sys, json
import numpy as np
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "methods"))
sys.path.insert(0, os.path.join(ROOT, "..", "bench"))
import vh_spheres
from benchlib import cases as C
from mathutils import Vector
from mathutils.bvhtree import BVHTree

PARTS = {"fingers": ("f_index", "f_middle", "f_ring", "f_pinky"), "thumb": ("thumb",), "upper arm": ("upper_arm",),
         "forearm": ("forearm",), "thigh": ("thigh",), "shin": ("shin",), "torso": ("spine",),
         "tail": ("tail",), "wing": ("wing",), "toes": ("toe",)}


def rays_across(tree, head, tail, t, n=24):
    """Distances to the surface in n directions square to the bone."""
    d = tail - head
    d = d / np.linalg.norm(d)
    u = np.cross(d, [0, 0, 1] if abs(d[2]) < 0.9 else [1, 0, 0])
    u /= np.linalg.norm(u)
    v = np.cross(d, u)
    p = Vector(head + (tail - head) * t)
    out = []
    for a in np.arange(n) * 2 * np.pi / n:
        hit = tree.ray_cast(p, Vector(np.cos(a) * u + np.sin(a) * v))
        if hit[0] is not None:
            out.append(hit[3])
    return np.array(out)


out = {}
for name in ("hand_realistic", "biped_heavy", "body_male_realistic", "quad_dog", "wing_bird"):
    case = C.load(name)
    co, faces, base = [], [], 0
    for p in case["pieces"]:
        co += list(p.co)
        faces += [[i + base for i in f] for f in p.faces]
        base += len(p.co)
    tree = BVHTree.FromPolygons([tuple(map(float, x)) for x in co], faces)
    bones = [b for b in case["bones"]]
    seg = [(np.array(b["head"], float), np.array(b["tail"], float)) for b in bones]
    rad = vh_spheres.radii(tree, seg, 1e-4)
    for part, keys in PARTS.items():
        ratios_mean, ratios_min, radius = [], [], []
        for b, (h, t) in enumerate(seg):
            if not any(k in bones[b]["name"] for k in keys):
                continue
            for i, s in enumerate(np.linspace(0.05, 0.95, vh_spheres.SAMPLES)):
                if 0.2 < s < 0.8:
                    r = rays_across(tree, h, t, s)
                    if len(r) >= 18:       # inside a closed enough cross-section
                        ratios_mean.append(rad[b, i] / np.median(r))
                        ratios_min.append(rad[b, i] / r.min())
                        radius.append(rad[b, i])
        if radius:
            out["%s %s" % (name, part)] = {"samples": len(radius), "radius_mm": float(np.median(radius) * 1000),
                                           "vs_median_half_thickness": float(np.median(ratios_mean)),
                                           "p10": float(np.percentile(ratios_mean, 10)),
                                           "p90": float(np.percentile(ratios_mean, 90)),
                                           "vs_nearest_ray": float(np.median(ratios_min))}
for k, v in out.items():
    print(k, {a: round(b, 2) for a, b in v.items()})
json.dump(out, open(os.path.join(ROOT, "results", "spheres_radius.json"), "w"), indent=1)
