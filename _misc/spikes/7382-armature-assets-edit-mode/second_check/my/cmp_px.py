import sys, glob, os, numpy as np
from PIL import Image
D, be = sys.argv[1], sys.argv[2]
REF = sys.argv[3] if len(sys.argv) > 3 else "none"
for v in (sys.argv[4:] or ("swap", "onoff")):
    for f in sorted(glob.glob(f"{D}/rvoff_{REF}_{be}_{REF}_*.png")):
        g = f.replace("rvoff_" + REF, "rvoff_" + v).replace(f"_{REF}_", f"_{v}_")
        if not os.path.exists(g): print("missing", os.path.basename(g)); continue
        a, b = np.array(Image.open(f).convert("RGB")).astype(int), np.array(Image.open(g).convert("RGB")).astype(int)
        d = np.abs(a - b).max(2) > 12
        ys, xs = np.nonzero(d)
        print(v, os.path.basename(f).split(f"_{REF}_")[-1], "pixels", int(d.sum()), "" if not d.any() else ("box", xs.min(), ys.min(), xs.max(), ys.max()))
