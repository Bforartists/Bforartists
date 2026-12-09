import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from n_common import *
info, rig, targets, keyed = load_real("sky")
R = rig.name
op("BUILD", object=R)
op("FILL", object=R, mode="MESH", offsets="0")
print("DBG ---- second fill cap0")
sys.stdout.flush()
r = op("FILL", object=R, mode="MESH", subdiv_cap=0, offsets="3")
print("DBG ---- done")
sys.stdout.flush()
