# What it is: do the skins of the "touching" bench cases really stay clear of each other, and what do the walls see? (issue #7356)
# Must never: change bench data.
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rc import *
sys.path.insert(0, os.path.join(WALLS, "..", "bench"))
from benchlib import cases as C, metrics as M
import vh_cubes, vh_walls
from mathutils.bvhtree import BVHTree
for name in args():
    c = C.load(name); p = c["pieces"][0]; co, faces = p.co, p.faces
    names = c["part_names"]; fh = [names[np.bincount(p.home[f]).argmax()] for f in faces]
    tree = BVHTree.FromPolygons(co.tolist(), faces, epsilon=0.0); sets = [set(f) for f in faces]; cnt = {}
    for a, b in tree.overlap(tree):
        if a < b and not sets[a] & sets[b]:
            k = "/".join(sorted((fh[a], fh[b]))); cnt[k] = cnt.get(k, 0) + 1
    say(case=name, crossing_face_pairs=sum(cnt.values()), by_part=dict(sorted(cnt.items(), key=lambda x: -x[1])[:8]), height=c["height"])
