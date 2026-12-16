"""V66 (item 1): the animator's octopus scene, built by script from the tentacle T12 file (the same rig as tentacle_wall): base anchor, middle section stuck to the wall (contact on) at frame 12 and off at 36 (free from 36), curled back, base anchor off at 46 and set a little back at 54, curl at 66.
Made the way an animator works, through the real operators puppet.toggle (P) and the window's drag, Auto key on (tests/p66/oct.py build()).
Run:  bforartists -b --factory-startup <copy of tests/rigs/T12.blend> --python scenes/tentacle_octopus.py -- <out folder> [save]
With `save` it writes scenes/tentacle_octopus.blend."""
import sys, os
HERE = os.path.dirname(os.path.abspath(__file__)); W = os.path.dirname(HERE)
sys.path.insert(0, W + "/tests/p66")
import bpy, oct as O, h60
A = sys.argv[sys.argv.index("--") + 1:]; out = A[0]
G = O.setup(out); log = O.build(); print("OCTOPUS contacts", O.contacts_text()); print("OCTOPUS counts", h60.counts())
h60.autokey(False)
if "save" in A: bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, "tentacle_octopus.blend"), copy=True)
