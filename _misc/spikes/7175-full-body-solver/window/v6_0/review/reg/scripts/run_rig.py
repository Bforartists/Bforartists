"""run_rig.py <launch.json> <tag>: resolves the launch file like launch_user_window.ps1, copies the blend into review/reg/tmp/<tag>, runs rig_run.py headless."""
import sys, os, json, shutil, subprocess
REG = (__import__("os").environ.get("PUPPET_WORK", ".") + "/window/v6_0/review/reg")
EXE = (__import__("os").environ.get("BFORARTISTS", ".") + "/bin/bforartists.exe")
lj, tag = sys.argv[1], sys.argv[2]
cfg = json.load(open(lj, encoding="utf-8")); base = os.path.dirname(os.path.abspath(lj))
def res(p):
    return p if os.path.isabs(p) else os.path.normpath(os.path.join(base, p))
blend = res(cfg["blend"]); mp = cfg.get("map") or "auto"
if mp != "auto": mp = res(mp)
assert os.path.exists(blend), blend
if mp != "auto": assert os.path.exists(mp), mp
U = os.path.join(REG, "tmp", tag); shutil.rmtree(U, ignore_errors=True); os.makedirs(U)
cp = os.path.join(U, "rig_copy.blend"); shutil.copy(blend, cp)
out = dict(cfg); out["blend"] = cp; out["map"] = mp
rj = os.path.join(U, "launch_resolved.json"); json.dump(out, open(rj, "w"))
env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", BLENDER_USER_RESOURCES=U, TEMP=U, TMP=U)
OUT = os.path.join(REG, "out", tag); os.makedirs(OUT, exist_ok=True)
log = os.path.join(REG, "out", tag + ".log")
with open(log, "w") as f:
    r = subprocess.run([EXE, "-b", "--factory-startup", "-t", "1", cp, "--python-exit-code", "1", "--python", REG + "/scripts/rig_run.py", "--", rj, OUT, tag], env=env, stdout=f, stderr=subprocess.STDOUT)
print(tag, "exit", r.returncode, "blend", blend, "map", mp, "fk", cfg.get("fk_start"), "pins", cfg.get("default_pins"))
