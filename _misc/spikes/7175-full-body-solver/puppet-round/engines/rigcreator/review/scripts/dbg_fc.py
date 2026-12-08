import sys; sys.path.insert(0, "<work>/engines/rigcreator/review/scripts")
from rv import *
zero(); PB["head"].rotation_quaternion = Quaternion((0,1,0), 1.0); PB["head"].keyframe_insert("rotation_quaternion", frame=1, group="head")
act = ob.animation_data.action
log("has fcurves attr", hasattr(act, "fcurves"))
fcs = R._fcurves(); log("kit _fcurves", len(fcs), [f.data_path for f in fcs][:3])
try:
    for layer in act.layers:
        for strip in layer.strips:
            for cb in strip.channelbags: log("cb", len(cb.fcurves), [f.data_path for f in cb.fcurves][:2])
except Exception as e: log("ERR", e)
