# SPDX-License-Identifier: GPL-2.0-or-later
"""Probe: a picture (front and side) of a trunk growth: patch red, junction ring green, the rest grey. Headless.
-- <subject> <out png> [radius_min radius_max jump jump_down step]"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tcommon import *
from p_scatter_lib import write_png
import numpy as np
from bfa_rigging import limb, placement
subject = args()[0]; out = args()[1]
a = [float(x) for x in args()[2:]]
rmin, rmax, jump, jd, step = (a + [0.05, 0.30, 2.4, 1.3, 1.6][len(a):])[:5]
S = SUBJECTS[subject]
bpy.ops.wm.open_mainfile(filepath=os.path.join(W, "blend", S["blend"]))
body = bpy.data.objects[S["obj"]]
dg = bpy.context.evaluated_depsgraph_get()
cache = limb.LimbCache(dg, body, proxy=os.environ.get("BFA_PROXY", "auto"))
R = refs(subject, body)
c = body.matrix_world @ Vector((0, 0, 1.05))
o = Vector((c.x, c.y - 3, c.z)); h = [h for h in placement.all_hits(dg, o, Vector((0, 1, 0)), 10) if h["obj"] == body][0]
sv = cache.face_verts(cache.nearest_face(h["location"]) if cache.is_proxy else h["face"])
sc = cache.scale
g = limb.grow(cache, sv, 2 * rmax / sc, jump=jump, step_limit=step, low=2 * rmin / sc, jump_down=jd)
acc = g["acc"]; ring = np.zeros(cache.nv, bool); ring[g["rej"]] = True
M3 = np.array(cache.M.to_3x3()); w = cache.co @ M3.T + np.array(cache.M.translation)
col = np.full((cache.nv, 3), 90, np.uint8); col[acc] = (255, 70, 70); col[ring] = (80, 255, 80)
# reference points: pelvis, neck, shoulders, hips
RF = {"light": "biped_light", "heavy": "biped_heavy", "female": "body_female_stylized", "male": "body_male_stylized"}[subject]
RR = json.load(open(os.path.join(W, "results", "ref_rigify_%s.json" % RF)))
OFF = Vector(RR["DEF-upper_arm.L"]["head"]) - R["L"]["shoulder"]
refpts = [Vector(RR[n]["head"]) - OFF for n in ("DEF-spine", "DEF-spine.004", "DEF-upper_arm.L", "DEF-upper_arm.R", "DEF-thigh.L", "DEF-thigh.R")]
Wd = 420
imgs = []
for ax in ((0, 2), (1, 2)):
    p = w[:, list(ax)]; lo, hi = p.min(axis=0), p.max(axis=0); scl = (Wd - 20) / max(hi - lo)
    px = ((p - lo) * scl + 10).astype(int)
    img = np.zeros((Wd, Wd, 3), np.uint8)
    order = np.argsort(np.array([0 if (not acc[i] and not ring[i]) else 1 for i in range(cache.nv)]))
    img[Wd - 1 - px[order, 1], px[order, 0]] = col[order]
    for r in refpts:
        q = ((np.array([r[ax[0]], r[ax[1]]]) - lo) * scl + 10).astype(int)
        img[max(0, Wd - 1 - q[1] - 2):Wd - 1 - q[1] + 3, max(0, q[0] - 2):q[0] + 3] = (80, 140, 255)
    imgs.append(img)
write_png(out, np.concatenate(imgs, axis=1))
print("PIC", subject, int(acc.sum()), "ring", len(g["rej"]))
