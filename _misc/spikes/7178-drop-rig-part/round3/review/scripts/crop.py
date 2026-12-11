# SPDX-License-Identifier: GPL-2.0-or-later
# Review: crop and enlarge a screenshot region for looking at it. crop.py <in.png> <out.png> x0 y0 x1 y1 [scale]
import sys
from PIL import Image
a = sys.argv[1:]
im = Image.open(a[0]).convert("RGB")
x0, y0, x1, y1 = map(int, a[2:6])
s = float(a[6]) if len(a) > 6 else 2.0
c = im.crop((x0, y0, x1, y1))
c = c.resize((int(c.width * s), int(c.height * s)), Image.NEAREST)
c.save(a[1])
print("saved", a[1], c.size)
