import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tcommon import *
import bfa_rigging
bfa_rigging.register()
print("REGISTERED OK")
bfa_rigging.unregister()
print("UNREGISTERED OK")
