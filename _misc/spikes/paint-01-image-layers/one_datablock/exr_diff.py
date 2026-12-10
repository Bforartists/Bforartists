import sys, numpy as np, OpenImageIO as oiio
a, b = sys.argv[sys.argv.index("--")+1:][:2]
A = oiio.ImageBuf(a); B = oiio.ImageBuf(b)
sa, sb = A.spec(), B.spec()
print("orig channels", len(sa.channelnames), "new channels", len(sb.channelnames), sb.channelnames[:12])
if len(sa.channelnames) == len(sb.channelnames):
    pa = A.get_pixels(oiio.FLOAT); pb = B.get_pixels(oiio.FLOAT)
    for i in range(0, len(sa.channelnames), 4):
        d = np.abs(pa[..., i:i+4] - pb[..., i:i+4]).max()
        print(sa.channelnames[i].rsplit(".", 1)[0], "max abs diff", float(d))
