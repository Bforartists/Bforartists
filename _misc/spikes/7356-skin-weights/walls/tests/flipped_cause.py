# What it is: does the leak on inside out parts come from the read-back along normals (issue #7356).
# Must never: save .blend files.
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
from robust_cases import flipped
import vh_transfer

init = vh_transfer.Stencil.__init__
for name, patch in (("as built", init), ("no reading along normals",
                    lambda self, g, c, h, p, n=None: init(self, g, c, h, p, None))):
    vh_transfer.Stencil.__init__ = patch
    for kind in ("all", "half"):
        print("RESULT", name, kind, flipped(kind, VARIANTS["core+surf"], 0, (0, 0, 1)))
