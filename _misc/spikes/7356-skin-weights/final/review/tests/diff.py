# What it is: compares two sets written by dump.py (#7356 review). usage: diff.py <tagA> <tagB> <cases>
import sys, os, numpy as np
T = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tmp")
a, b, cases = sys.argv[1:]
for c in cases.split(","):
    x, y = (np.load(os.path.join(T, "%s__%s.npz" % (t, c)))["w"] for t in (a, b))
    d = np.abs(x - y)
    print("%-26s %s vs %s: points %d, largest %.6f, points over 0.001: %d, over 0.1 (half sum): %.2f %%" % (c, a, b, len(x), d.max(), (d.max(1) > 0.001).sum(), 100 * (d.sum(1) / 2 > 0.1).mean()))
