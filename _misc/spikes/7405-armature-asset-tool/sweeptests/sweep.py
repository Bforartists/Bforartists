# SPDX-License-Identifier: GPL-2.0-or-later
"""The sweep: drops of Arm, Leg and Spine on every character of subjects/subjects.json, through the release path (make_state, then
build_from_state in Armature Edit Mode).

 run_bfa.sh - tests/sweep.py <out.jsonl> <ids: all | c001,c002 | k/n (every n-th from k)>
 env ADDON: bfa_rigging (default) or baseline_bfa_rigging

Per character
  "find"    every target (arm L/R, leg L/R, spine) from 3 cursor places (upper segment, lower segment, near the middle joint) and 2 views
            (front orthographic, three-quarter perspective): 30 states, nothing built.
  "new"     each target built into a fresh armature (Add > Armature Assets), from the upper place, front view.
  "spine"   one armature: Spine first, then Arm L, Arm R, Leg L, Leg R into it.
  "handleg" one armature with a hand-made leg (three plain bones, the mesh bound to it), then Leg R, Arm L, Arm R, Spine into it.
Joints are compared with the ground truth of the list (where it comes from is stored per character); heights are the unit.
"""
import sys, os, json, time, traceback, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
import numpy as np

exec(open(os.path.join(HERE, "sweep_lib.py")).read())
A_ARGS = args()
OUT, WHICH = A_ARGS[0], A_ARGS[1]
if "/" in WHICH:
    k, n = map(int, WHICH.split("/"))
    SUBS = SUBS[k::n]
elif WHICH != "all":
    SUBS = [s for s in SUBS if s["id"] in WHICH.split(",")]
fout = open(OUT, "a")


def emit(rec):
    fout.write(json.dumps(rec) + "\n")
    fout.flush()


for S in SUBS:
    sid = S["id"]
    t_sub = time.perf_counter()
    try:
        fresh(sid)
        body = body_of(S)
        P = coords(body)
        T = targets_of(S, P)
        S["_T"] = T
        sets, head = vertex_sets(S, T, P)
        # ---- find only
        for key, tg in T.items():
            for place in ("upper", "lower", "joint"):
                if place not in tg["places"]:
                    continue
                for view in ("front", "tq"):
                    rec = dict(id=sid, scen="find", target=key, place=place, view=view)
                    drop.DropSession().end()
                    drop._guess_memo.clear()
                    try:
                        t0 = time.perf_counter()
                        st, _d = make(S, key, place, view, None)
                        rec.update(judge(S, T, key, st))
                        if st.get("flat") is not None or st.get("flat_refused"):
                            rec["flat"] = True
                        rec["find_ms"] = round((time.perf_counter() - t0) * 1000)
                    except Exception as ex:
                        rec.update(error="%s: %s" % (type(ex).__name__, ex), traceback=traceback.format_exc()[-1200:], outcome="error")
                    emit(rec)
        # ---- a new armature per drop
        for key in T:
            fresh(sid)
            T_ = T
            if not T_[key]["places"]:
                continue
            rig = add_armature()
            emit(build_drop(S, T, key, "new", sets, head, rig))
        # ---- spine first, then the limbs into the same armature
        fresh(sid)
        rig = add_armature()
        for key in ("spine", "arm.L", "arm.R", "leg.L", "leg.R"):
            if key in T:
                emit(build_drop(S, T, key, "spine", sets, head, rig))
                rig = bpy.context.edit_object or rig
        # ---- an armature with a hand-made leg
        fresh(sid)
        rig = hand_leg(S, T)
        if rig is not None:
            for key in ("leg.R", "arm.L", "arm.R", "spine"):
                if key in T:
                    emit(build_drop(S, T, key, "handleg", sets, head, rig))
                    rig = bpy.context.edit_object or rig
    except Exception as ex:
        emit(dict(id=sid, scen="subject", error="%s: %s" % (type(ex).__name__, ex), traceback=traceback.format_exc()[-1500:], outcome="error"))
    emit(dict(id=sid, scen="done", seconds=round(time.perf_counter() - t_sub, 1)))
    print("SWEEP done", sid, round(time.perf_counter() - t_sub, 1), flush=True)
