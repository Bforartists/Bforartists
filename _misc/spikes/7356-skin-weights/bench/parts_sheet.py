"""Pictures of the body part labels, to check the definition by eye (issue #7356). Writes PNGs only."""
import os
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import bpy
from benchlib import cases as C, sheets as SH

COLOURS = np.array([(.8, .1, .1), (.1, .6, .1), (.1, .2, .8), (.9, .7, 0), (.7, 0, .7), (0, .7, .7), (.9, .4, 0),
                    (.4, .4, .4), (.9, .5, .6), (.4, .8, 0), (.3, 0, .6), (.6, .3, .1), (0, .4, .3), (.9, .9, .5),
                    (.2, .2, .2), (.5, .6, .9), (.8, .8, .8), (.5, 0, .2), (.2, .9, .6), (.6, .6, 0)])

out = sys.argv[sys.argv.index("--") + 1]
os.makedirs(out, exist_ok=True)
for name in C.BASES:
    case = C.load(name)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    pc = case["pieces"][0]
    axes = SH.view_axes(case["kind"], case["bones"])
    other = axes.copy()
    other[0], other[1] = -axes[0], -axes[1]       # and from the opposite side
    tiles = [("front", pc.co / case["height"], COLOURS[pc.home % len(COLOURS)])]
    back = (pc.co @ axes.T) * np.array((-1, -1, 1)) @ axes
    tiles.append(("other side", back / case["height"], COLOURS[pc.home % len(COLOURS)]))
    SH.render(os.path.join(out, name + "__parts.png"), tiles, pc.faces, axes,
              name + " parts: " + " ".join(case["part_names"]), cols=2, width=900)
