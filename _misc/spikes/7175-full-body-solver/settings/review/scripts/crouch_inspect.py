import sys, math, numpy as np
sys.path.insert(0,'code'); sys.path.insert(0,'code/p2')
import lab
from skel import log_b
from drags_gen import character_frame
for name in lab.SKELS:
    S = lab.load(name, mode="rest90")
    fwd, lat, up = character_frame(S)
    r, poses, tg = lab.run_case(S, "D3", dict(scheme="soft", w_pin=3000.0, w_drag=30.0))
    ix = S.idx; A, lo, hi, act, inf = lab.load(name, mode="anat_ankle", ankle_dorsi=45.0).rules[ix["foot_L"]]
    def tilt(a,b,P):
        d = P[ix[b]]-P[ix[a]]; return math.degrees(math.atan2(d@(fwd), -d@up))
    for k in (150, 299):
        p = poses[k]
        dors = math.degrees((A @ (S.Q[ix["foot_L"]] @ p.rv[ix["foot_L"]]))[0]) + inf["rest_flex_deg"]
        print("%-24s step %d miss %.1f mm | shin tilt rest %.1f now %.1f | thigh tilt rest %.1f now %.1f | dorsi %.1f | pelvis %.1f deg | foot roll %.1f | knee out L %.0f mm" % (name, k, np.linalg.norm(p.P[0]-tg[k])*1e3,
              tilt("shin_L","foot_L",S.P0), tilt("shin_L","foot_L",p.P), tilt("thigh_L","shin_L",S.P0), tilt("thigh_L","shin_L",p.P), dors, math.degrees(np.linalg.norm(log_b(p.W[0]))),
              math.degrees(np.linalg.norm(log_b(p.W[ix['foot_L']]))), (p.P[ix['shin_L']]-S.P0[ix['shin_L']])@lat*1e3*np.sign((S.P0[ix['shin_L']]-S.P0[0])@lat)), flush=True)
    print("   thigh %.3f shin %.3f root->thigh drop %.3f" % (S.rest_len[(ix['thigh_L'],ix['shin_L'])], S.rest_len[(ix['shin_L'],ix['foot_L'])], (S.P0[0]-S.P0[ix['thigh_L']])@up), flush=True)
