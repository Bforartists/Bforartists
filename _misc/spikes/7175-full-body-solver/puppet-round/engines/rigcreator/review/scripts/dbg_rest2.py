import sys, os; sys.path.insert(0, "<work>/engines/rigcreator/review/scripts")
from rv import *
for mode in (0.0, 1.0, 0.0):
    zero(); set_group(**{k: mode for k in GROUP_KEYS}); R.vl.update(); D0 = rt.def_points(R)
    ob.update_tag(refresh={'OBJECT', 'DATA'}); R.vl.update(); D1 = rt.def_points(R)
    PB["head"].location = (0, 0, 0); R.vl.update(); D2 = rt.def_points(R)
    log("group -> %.0f: after update_tag %.4f mm, after a pose channel write %.4f mm" % (mode, rt.maxd(D0, D1), rt.maxd(D0, D2)))
