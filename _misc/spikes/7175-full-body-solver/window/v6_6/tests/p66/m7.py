"""V66 item 5 (headless part): the Soft limits setting, the guarded interface to the solver, the env export. -- <out> <tag>"""
import sys, os, json
sys.path.insert(0, (__import__("os").environ.get("PUPPET_WORK", ".") + "/window/v6_6/tests/p66"))
import numpy as np, bpy, oct as O, h60
A = sys.argv[sys.argv.index("--") + 1:]; OUT = A[0]; TAG = A[1] if len(A) > 1 else "m7"
G = O.setup(OUT); PW = G["PW"]; LIVE = G["LIVE"]; P = bpy.context.window_manager.puppet_w5; ok = {}
def chk(name, cond, val=None): ok[name] = bool(cond); print("T66", name, "PASS" if cond else "FAIL", val if val is not None else "", flush=True)
chk("default is 0.5 (half way)", abs(P.soft_limits - 0.5) < 1e-6, P.soft_limits)
chk("range 0..1", P.bl_rna.properties["soft_limits"].hard_min == 0.0 and P.bl_rna.properties["soft_limits"].hard_max == 1.0)
chk("the start exports PUPPET_SOFT_LIMITS=0.5", os.environ.get("PUPPET_SOFT_LIMITS") == "0.500", os.environ.get("PUPPET_SOFT_LIMITS"))
chk("today's solver has no setter: function is None, nothing breaks, apply says False", PW.soft_limit_function() is None and PW.soft_limit_apply(0.7) is False and os.environ.get("PUPPET_SOFT_LIMITS") == "0.700")
chk("the status text says why when the solver cannot take it", "needs the soft limits solver" in PW.soft_limit_text(0.55) and PW.soft_limit_text(0.55).startswith("Soft limits 0.55 (wheel)"), PW.soft_limit_text(0.55))
import solve_priority as SPm
calls = []; SPm.set_soft_limit_strength = lambda x: calls.append(round(float(x), 3))
chk("with a setter the function is found (the module the solver loaded)", PW.soft_limit_function() is not None)
P.soft_limits = 0.8; chk("changing the property calls the setter at once and exports the value", calls[-1:] == [0.8] and os.environ.get("PUPPET_SOFT_LIMITS") == "0.800" and LIVE.S.get("soft") == 0.8, (calls, os.environ.get("PUPPET_SOFT_LIMITS")))
chk("the status text has no reason when the solver takes it", PW.soft_limit_text(0.55) == "Soft limits 0.55 (wheel)", PW.soft_limit_text(0.55))
P.soft_limits = 2.0; chk("values are clamped to 1.0", P.soft_limits == 1.0, P.soft_limits)
# the live solve cache depends on the strength
O.build(); LIVE.refresh(G["C"]); k1 = LIVE._cache_key(G["C"], 20.0, [k for k in LIVE.S["hold"] if k["a"] <= 20 <= k["e"]]); P.soft_limits = 0.3; k2 = LIVE._cache_key(G["C"], 20.0, [k for k in LIVE.S["hold"] if k["a"] <= 20 <= k["e"]])
chk("the live solve cache key changes with the strength", k1 is not None and k1 != k2)
h60.G["OUT"] = OUT; h60.dump("%s.json" % TAG, dict(ok=ok)); print("T66 SUMMARY", sum(ok.values()), "of", len(ok), "pass", [k for k, v in ok.items() if not v])
