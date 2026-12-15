"""montage.py - stack pictures: python montage.py <dir> <out.png> name1 name2 ..."""
import sys
from PIL import Image
d, out, names = sys.argv[1], sys.argv[2], sys.argv[3:]
ims = [Image.open('%s/%s.png' % (d, n)) for n in names]
w, h = ims[0].size
o = Image.new('RGB', (w, h * len(ims)))
for i, im in enumerate(ims):
    o.paste(im, (0, i * h))
o.save(out)
