# What it is: side by side pictures, today's weights against Volume Weights, from saved weights (issue #7356).
# Must never: save .blend files.
# usage: pictures.py <subject> [tags of saved weights ...]
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
ARGS = sys.argv[sys.argv.index("--") + 1:]
from common import *
import characters, draw, metrics

SUBJECT, TAGS = ARGS[0], ARGS[1:] or ["auto", "volume"]
characters.SUBJECT = SUBJECT
meshes, arm = characters.load()
names = [b.name for b in arm.data.bones]
points, tris = characters.geometry(meshes)
W = {t: np.load(os.path.join(ROOT, "tmp", "w_%s_%s.npz" % (SUBJECT, t)))["w"] for t in TAGS}
NICE = {"auto": "auto", "volume": "volume", "sharp2": "sharp 2", "centre": "centre"}
PICS = os.path.join(ROOT, "pics")


def label(img, text):
    draw.text(img, 6, 6, text)
    return img


def apply(w):
    base = 0
    for ob in meshes:
        ob.vertex_groups.clear()
        part = w[base:base + len(ob.data.vertices)]
        base += len(part)
        for i, n in enumerate(names):
            g = ob.vertex_groups.new(name=n)
            for v in np.flatnonzero(part[:, i] > 0):
                g.add((int(v),), float(part[v, i]), "REPLACE")
        if not ob.modifiers:
            ob.modifiers.new("a", "ARMATURE").object = arm


view = "side" if SUBJECT == "quad_dog" else "front"
draw.png(os.path.join(PICS, "%s_weights.png" % SUBJECT), draw.side_by_side(*[
    label(draw.render(points, tris, draw.bone_colours(W[t]), view, 520), NICE[t]) for t in TAGS]))

fingers, legs = characters.groups(names)
segs = [(np.array(b.head_local), np.array(b.tail_local)) for b in arm.data.bones]
if "f_middle.L" in fingers:
    hand = np.linalg.norm(points - np.array(arm.data.bones["DEF-f_middle.01.L"].head_local), axis=1) < 0.12
    keep = hand[tris].any(1)
    used = np.unique(tris[keep]); remap = np.full(len(points), -1); remap[used] = np.arange(len(used))
    draw.png(os.path.join(PICS, "%s_middle_finger.png" % SUBJECT), draw.side_by_side(*[
        label(draw.render(points[used], remap[tris[keep]],
                          draw.heat(W[t][used][:, fingers["f_middle.L"][0]].sum(1)), "front", 420), NICE[t]) for t in TAGS]))

for name, (bone, deg, axis) in characters.BENDS.get(SUBJECT, {}).items():
    b = arm.data.bones[bone]
    joint = np.array(b.head_local)
    radius = max(b.length, 0.02) * 0.6
    imgs = []
    for t in TAGS:
        apply(W[t])
        metrics.bend(arm, bone, deg, tuple(b.x_axis) if axis == "x" else axis)
        posed = np.concatenate([metrics.evaluated(m) for m in meshes])
        metrics.reset_pose(arm)
        keep = (np.linalg.norm(points - joint, axis=1) < radius * 2.2)[tris].any(1)
        used = np.unique(tris[keep]); remap = np.full(len(points), -1); remap[used] = np.arange(len(used))
        # colour: weight of the bent bone and everything below it
        chain = [names.index(c.name) for c in [b] + list(b.children_recursive)]
        col = draw.heat(W[t][used][:, chain].sum(1))
        side = "top" if name == "elbow" else "side"
        imgs.append(label(draw.render(posed[used], remap[tris[keep]], col, side, 320), NICE[t]))
    draw.png(os.path.join(PICS, "%s_%s.png" % (SUBJECT, name)), draw.side_by_side(*imgs))
