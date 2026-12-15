"""draw_lamp_pose.py: pictures of the posed lamp (results/lamp_pose_r1.npz and _r2.npz): rest mesh dark, posed mesh grey, posed bones blue (front view XZ and side YZ)."""
import os, sys
import numpy as np
from PIL import Image, ImageDraw
REV = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
W, H = 520, 520
sheet = Image.new('RGB', (W * 4, H), '#2b2b2b')
for ci, code in enumerate(('r1', 'r2')):
    z = np.load(os.path.join(REV, 'results', 'lamp_pose_%s.npz' % code))
    for vi, (a, b, nm) in enumerate(((0, 2, 'front'), (1, 2, 'side'))):
        im = Image.new('RGB', (W, H), '#2b2b2b'); d = ImageDraw.Draw(im)
        V0, V1, E, B = z['V0'], z['V1'], z['E'], z['B1']
        lo = np.minimum(V0.min(0), V1.min(0)); hi = np.maximum(V0.max(0), V1.max(0))
        sc = min((W - 40) / (hi[a] - lo[a]), (H - 60) / (hi[b] - lo[b])); cx, cy = (lo[a] + hi[a]) / 2, (lo[b] + hi[b]) / 2
        pr = lambda p: (W / 2 + (p[a] - cx) * sc, (H + 20) / 2 - (p[b] - cy) * sc)
        for e in E: d.line([pr(V0[e[0]]), pr(V0[e[1]])], fill='#3c3c3c')
        for e in E: d.line([pr(V1[e[0]]), pr(V1[e[1]])], fill='#8a8a8a')
        for bb in B: d.line([pr([bb[0], bb[1], bb[2]]), pr([bb[3], bb[4], bb[5]])], fill='#6fb6e8', width=3)
        d.text((6, 4), '%s (%s): bone %s turned 40 deg, %s' % (code, 'round 1, Rigid Pieces on the limb rig' if code == 'r1' else 'round 2, one bone per part', str(z['name']), nm), fill='#dddddd')
        sheet.paste(im, ((ci * 2 + vi) * W, 0))
sheet.save(os.path.join(REV, 'pics', 'lamp_pose.png')); print('saved')
