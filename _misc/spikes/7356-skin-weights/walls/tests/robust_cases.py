# What it is: the inside out tube case, shared (issue #7356).
# Must never: save .blend files.
from common import *
from shapes import *
from shapes import R


def flipped(kind, extra, deg, axis, gap=0.5):
    """Two tubes; the second has inside out faces: all of them, or every other one."""
    h = 2 * R / 6
    y = R + gap * h / 2
    v2, f2 = tube((-0.5, y, 0), (0.5, y, 0), R)
    f2 = [f[::-1] if (kind == "all" or i % 2) else f for i, f in enumerate(f2)]
    v, f, lab = join([tube((-0.5, -y, 0), (0.5, -y, 0), R), (v2, f2)])
    bones = ROOTBONE + chain("a", (-0.45, -y, 0), (0.45, -y, 0)) + chain("b", (-0.45, y, 0), (0.45, y, 0))
    res, w, names, pts = run(v, f, bones, h, extra, deg, axis)
    other = np.where(lab == 0, w[:, names.index("b")], w[:, names.index("a")])
    return {"leak": float(other.mean() * 100), "lost": res["points_from_nearest_cube"]}
