"""Trace which operations the private graph runs per ghost frame (run with --debug-depsgraph-eval --debug-depsgraph-tag)."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rv_common import *
key = args()[0]
rig, targets, keyed = load_real(key)
R = rig.name
op("BUILD", object=R)
op("FILL", object=R, mode="MESH", offsets="-10")
print("@@@MARK_BEGIN_SECOND_FILL"); sys.stdout.flush()
op("FILL", object=R, mode="MESH", offsets="-5")
print("@@@MARK_END_SECOND_FILL"); sys.stdout.flush()
print("CASE_DONE")
