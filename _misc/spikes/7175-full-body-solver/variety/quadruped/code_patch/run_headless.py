"""bforartists -b --factory-startup <rig>.blend --python run_headless.py -- <test> <map.json> <results dir> <tmp dir> [options]
tests: check | touch | drift | quality | fit | roundtrip | hold | heavy | writer | all
options: --forms a,b,c   --roles hand,hips   --ncycles N   --loop puppet|rig   --memory   --stretch found|off|both   --tag name   --mode fk|ik|keep"""
import sys, os, json, time
HERE = os.path.dirname(os.path.abspath(__file__)).replace("\\", "/"); CODE = os.environ.get("PUPPET_CODE", HERE).replace("\\", "/")  # V5
for _p in (CODE + "/solver", CODE, HERE):  # VAR: HERE (the patched check_map.py) must win over the kit folder
         # V5: PUPPET_CODE names the folder of puppet.py under test, as in rig_tests.py (before/after runs with the v3 and 4.1 code)
    if _p not in sys.path: sys.path.insert(0, _p)  # V5
import bpy
import numpy as np
import puppet as pp

A = sys.argv[sys.argv.index("--") + 1:]
test, map_path, resdir, tmpdir = A[0], A[1], A[2], A[3]
opt = {}; i = 4
while i < len(A):
    if A[i].startswith("--"):
        k = A[i][2:]
        if i + 1 < len(A) and not A[i + 1].startswith("--"): opt[k] = A[i + 1]; i += 2
        else: opt[k] = True; i += 1
    else: i += 1
os.makedirs(resdir, exist_ok=True)
R = pp.Rig(map_path, tmpdir)
tag = opt.get("tag", test)
info = dict(blender=bpy.app.version_string, build=str(bpy.app.build_hash), file=os.path.basename(bpy.data.filepath), height_m=R.height, defaults=pp.DEFAULTS, default_preset=pp.DEFAULT_PRESET, options=opt)

def save(name, d):
    d = dict(d) if isinstance(d, dict) else dict(rows=d)
    d["info"] = info; pp.dumpj(os.path.join(resdir, name), d)

stretch_modes = {"found": ["found"], "off": ["off"], "both": ["found", "off"]}[opt.get("stretch", "found")]
forms = opt["forms"].split(",") if "forms" in opt else None

def with_stretch(kind, fn):
    """run fn() with IK stretch as found and/or switched off in memory (restored afterwards)"""
    out = {}
    for sm in stretch_modes:
        tok = R.stretch_off() if sm == "off" else None
        try: out[sm] = fn(sm)
        finally:
            if tok: R.stretch_restore(tok)
    return out

if test == "check":
    import check_map
    save("check_map.json", check_map.run(R))
elif test == "touch":
    import solver_study as ss
    mode = opt.get("mode", "fk")
    res = {}
    if mode == "ik":      # every IK measurement twice: IK stretch as found and switched off in memory
        res = with_stretch("ik", lambda sm: {"rig_readback": ss.touch_study(R, forms or ss.FORMS, mode=mode, use_rig=True)})
    else:
        for use_rig in (True, False):
            res["rig_readback" if use_rig else "puppet_only"] = ss.touch_study(R, forms or ss.FORMS, mode=mode, use_rig=use_rig)
    save("touch_%s.json" % mode, res)
elif test == "drift":
    import solver_study as ss
    roles = opt["roles"].split(",") if "roles" in opt else ["hand", "hips", "foot", "chest"]
    run1 = lambda: ss.drift_study(R, forms or ss.FORMS, roles=roles, cycles=int(opt.get("ncycles", 200)), loop=opt.get("loop", "puppet"), mode=opt.get("mode", "fk"), memory=bool(opt.get("memory")), scale=float(opt.get("scale", 1.0)), start=opt.get("start", "rest"), magnet=bool(opt.get("magnet")))
    if opt.get("loop") == "rig" and opt.get("mode") == "ik": res = with_stretch("ik", lambda sm: run1())      # IK through the rig: stretch as found and switched off
    else: res = run1()
    save("drift_%s.json" % tag, res)
elif test == "tour":
    import solver_study as ss
    roles = opt["roles"].split(",") if "roles" in opt else ["hand", "hips", "foot", "chest"]
    save("tour_%s.json" % tag, ss.tour_study(R, forms or ss.FORMS, roles=roles, ndrags=int(opt.get("ndrags", 200)), start=opt.get("start", "rest"), magnet=bool(opt.get("magnet")), spread=float(opt.get("spread", 0.05))))
elif test == "smooth":
    import solver_study as ss
    save("smooth_%s.json" % tag, ss.smooth_study(R, forms or ss.FORMS, n_moves=int(opt.get("nmoves", 200)), magnet=bool(opt.get("magnet"))))
elif test == "quality":
    import solver_study as ss
    save("quality_%s.json" % tag, ss.quality_study(R, forms or ss.FORMS))
else:
    import puppet_tests as pt
    pt.run(test, R, opt, save, with_stretch, map_path, tmpdir)
