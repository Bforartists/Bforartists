import json,sys
f=sys.argv[1]; o=json.load(open(f)); print({k:o[k] for k in o if k in("error","watchdog","timeouts")})
for d in o.get("drags",[]):
    if "lag_ms_from_intended" not in d: continue
    L=d["lag_ms_from_intended"]; M=d["mm_behind_own_target_after_step"]; N=d["mm_behind_newest_mouse_after_any_call"]
    f1=lambda x: "-" if x is None else "%.0f"%x
    print(d["label"][:58].ljust(58),"ev",d["events_sent"],"match",d["events_match"],"peak",round(d["peak_mm_per_event"],1),"jump",d["jump_events"],"| lag max/p95/med",f1(L["max"]),f1(L["p95"]),f1(L["median"]),"cens",d["lag_censored_events"],"| mmOwn max/p95",f1(M["max"]),f1(M["p95"]),"| pathlag max/p95",f1(d["path_lag_ms"]["max"]),f1(d["path_lag_ms"]["p95"]),"| mmMouse max/p95",f1(N["max"]),f1(N["p95"]),"| step med/p95/w",f1(d["step_ms"]["median"]),f1(d["step_ms"]["p95"]),f1(d["step_ms"]["worst"]),"| settle n",d["settle_ms"]["n"],"polish n",d["polish_ms"]["n"],"| pend%",round(d["pending_after_step_fraction"] or 0,2),"| rest miss",round(d["miss_at_rest_mm"]),"tight",d["tight_at_rest"],"rel",d["release"] and (d["release"]["stopped_early"],d["release"]["solve_ms"]))
