"""review v5.7 B5: a file saved with pin ranges opened in a NEW process and the tool started on it the way the launcher does (register -> Core.setup). Are the ranges there? What happens to their keys at the next switch?
bforartists -b <saved file copy> --python b_reload.py -- <code> <plain|rigify> <out> <tag>"""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, bpy
A = sys.argv[sys.argv.index("--") + 1:]; CODE, KIND, OUT, TAG = A[0], A[1], A[2], A[3]
ob = [o for o in bpy.data.objects if o.type == 'ARMATURE' and o.name != "META BIPED Light"][0]
before = dict(prop_v57=bool(ob.get("_puppet_pins_v57")), tracks_in_prop=list((json.loads(ob["_puppet_pins_v57"]).get("tracks") or {}).keys()) if ob.get("_puppet_pins_v57") else None,
              curves=[fc.data_path for fc in (ob.animation_data.action.fcurves if hasattr(ob.animation_data.action, "fcurves") else []) if "puppet_pin" in fc.data_path] if ob.animation_data and ob.animation_data.action else [])
import b_common as B
from b_common import G
B.init(CODE, KIND, OUT); C, R, J, V57 = G["C"], G["R"], G["J"], G["V57"]
after_setup = dict(tracks=B.tracks_plain(), prop_tracks=list((json.loads(R.ob["_puppet_pins_v57"]).get("tracks") or {}).keys()), curves=[fc.data_path for fc, _ in V57.all_fcurves(R.ob) if "puppet_pin" in fc.data_path])
C.load_pins(); after_load = dict(tracks=B.tracks_plain())
B.autokey(True); B.at(3); C.toggle(J["hand_R"], "PIN_LOC")
after_toggle = dict(tracks=list(C.tracks), curves=[fc.data_path for fc, _ in V57.all_fcurves(R.ob) if "puppet_pin" in fc.data_path])
res = dict(kind=KIND, before_setup=before, after_setup=after_setup, after_explicit_load_pins=after_load, after_a_toggle_with_autokey=after_toggle)
print(TAG, json.dumps(res, default=str)); B.dump("b_reload_%s.json" % KIND, res)
