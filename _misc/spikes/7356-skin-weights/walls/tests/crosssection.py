# What it is: a picture of one bone's weight on two tubes and on the comb, per wall variant (issue #7356).
# Must never: save .blend files.
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
import draw

names_shown = ["core", "core+surf", "core+skel", "wire+surf"]


def pair_picture():
    h = 2 * 0.1 / 6
    for gap in (0.0, 0.5):
        y = 0.1 + gap * h / 2
        v, f, lab = join([tube((-0.5, -y, 0), (0.5, -y, 0), 0.1), tube((-0.5, y, 0), (0.5, y, 0), 0.1)])
        bones = [("root", (0, 0, -1.2), (0, 0, -1), None, False)]
        for p, yy in (("a", -y), ("b", y)):
            bones += [(p + "1", (0, 0, -1), (0, 0, -.9), "root", False), (p + "2", (0, 0, -.9), (0, 0, -.8), p + "1", False),
                      (p, (-0.45, yy, 0), (0.45, yy, 0), p + "2", True)]
        imgs = []
        for n in names_shown:
            res, w, nm, pts = run(v, f, bones, h, VARIANTS[n])
            tris = []
            for q in f:
                tris += [(q[0], q[i], q[i + 1]) for i in range(1, len(q) - 1)]
            img = draw.render(pts, np.array(tris), draw.heat(w[:, nm.index("a")]), "top", 330)
            img = np.pad(img, ((22, 0), (0, 0), (0, 0)), constant_values=255)
            draw.text(img, 4, 4, n.replace("+", " "))
            imgs.append(img)
        draw.png(os.path.join(ROOT, "pics", "pair_gap%s.png" % str(gap).replace(".", "p")), draw.side_by_side(*imgs))


pair_picture()
