import os, sys, time
sys.path.insert(0, os.environ["RF_HERE"])
from rf_lib import *
r = start(bpy.data.filepath); t = time.time(); g = rig_guess.guess(r); print("RFTIME", os.path.basename(bpy.data.filepath), "Guess %.1f s" % (time.time() - t))
