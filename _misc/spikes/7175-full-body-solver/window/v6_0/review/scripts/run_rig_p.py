"""REVIEW: run_rig_p.py <launch.json> <tag> [blend override]: reg/scripts/run_rig.py with the code dir from PUPPET_CODE and results in review/reg_patch"""
import sys, os, json, shutil, subprocess
RV = (__import__("os").environ.get("PUPPET_WORK", ".") + "/window/v6_0/review"); EXE = (__import__("os").environ.get("BFORARTISTS", ".") + "/bin/bforartists.exe")
lj, tag = sys.argv[1], sys.argv[2]; cfg = json.load(open(lj, encoding="utf-8")); base = os.path.dirname(os.path.abspath(lj))
res = lambda p: p if os.path.isabs(p) else os.path.normpath(os.path.join(base, p))
blend = sys.argv[3] if len(sys.argv) > 3 else res(cfg["blend"]); mp = cfg.get("map") or "auto"
if mp != "auto": mp = res(mp)
U = os.path.join(RV, "tmp", "rp_" + tag); shutil.rmtree(U, ignore_errors=True); os.makedirs(U)
cp = os.path.join(U, "rig_copy.blend"); shutil.copy(blend, cp); out = dict(cfg); out["blend"] = cp; out["map"] = mp; rj = os.path.join(U, "launch_resolved.json"); json.dump(out, open(rj, "w"))
env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", BLENDER_USER_RESOURCES=U, TEMP=U, TMP=U); OUT = os.path.join(RV, "reg_patch", tag); os.makedirs(OUT, exist_ok=True)
with open(OUT + ".log", "w") as f: r = subprocess.run([EXE, "-b", "--factory-startup", "-t", "1", cp, "--python-exit-code", "1", "--python", RV + "/scripts/rigrun.py", "--", rj, OUT, tag], env=env, stdout=f, stderr=subprocess.STDOUT)
shutil.rmtree(U, ignore_errors=True); print(tag, "exit", r.returncode)
