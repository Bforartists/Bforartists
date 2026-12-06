import sys, math
sys.path.insert(0, r"D:\bfa_spikes_work\7175-settings\code")
import lab, numpy as np
for name in ("Rain v2", "Mixamo X Bot"):
    S = lab.load(name, mode="anat_all", ankle_dorsi=45.0)
    print(name)
    for j, (A, lo, hi, act, rest) in S.rules.items():
        if S.names[j].endswith("_R"): continue
        print("  %-9s rest flex %6.1f abd %6.1f | lo %s hi %s" % (S.names[j], rest["rest_flex_deg"], rest["rest_abd_deg"], np.degrees(lo).round(0), np.degrees(hi).round(0)))
