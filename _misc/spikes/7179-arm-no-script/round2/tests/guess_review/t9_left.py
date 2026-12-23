"""Review test 9: which raw channels differ after Guess on an untouched rig. Usage: --"""
import os, sys; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rv_lib import *
rig = get_rig(); a = channels(rig); s = bones_state(rig); g = rig_guess.guess(rig); c = changed(a, channels(rig)); print("T9 changed", len(c), [(k, a[k], channels(rig)[k]) for k in c[:4]], "skin bones moved %.4f mm" % bone_diff(s, bones_state(rig), rig)[0], [(l["side"], l["kind"], l.get("self_check_pct")) for l in g["limbs"]])
