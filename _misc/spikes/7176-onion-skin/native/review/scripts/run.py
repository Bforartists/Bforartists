"""Runner: python run.py <name> <script> [env=K=V,K=V] [win] -- <script args...>
Headless by default, fresh BLENDER_USER_RESOURCES per run under review\\userres, log in review\\results\\logs."""
import subprocess, sys, os, uuid, time
EXE = r"D:\bfa_spikes_work\7176-native\bfa_build_windows_Lite_x64_vc17_Release\bin\bforartists.exe"
REV = r"D:\bfa_spikes_work\7176-native\review"
a = sys.argv[1:]
dd = a.index("--")
pre, post = a[:dd], a[dd + 1:]
name, script = pre[0], pre[1]
env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
win = False
exe = EXE
for x in pre[2:]:
    if x.startswith("env="):
        for kv in x[4:].split(","):
            if kv:
                k, v = kv.split("=", 1); env[k] = v
    elif x == "win":
        win = True
    elif x.startswith("exe="):
        exe = x[4:]
res = os.path.join(REV, "userres", name + "_" + uuid.uuid4().hex[:6]); os.makedirs(res)
env["BLENDER_USER_RESOURCES"] = res
args = [exe, "--factory-startup"]
args += (["--window-geometry", "40", "40", "1000", "700"] if win else ["-b"])
args += ["--python", os.path.join(REV, "scripts", script), "--"] + post
logs = os.path.join(REV, "results", "logs"); os.makedirs(logs, exist_ok=True)
t0 = time.time()
p = subprocess.Popen(args, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding="utf-8", errors="replace")
print("PID", p.pid, flush=True)
try:
    so, se = p.communicate(timeout=540)
except subprocess.TimeoutExpired:
    p.kill(); so, se = p.communicate(); so += "\nRUNNER: TIMEOUT, killed own pid %d" % p.pid
open(os.path.join(logs, name + ".txt"), "w", encoding="utf-8").write(so + "\n--STDERR--\n" + se)
lines = [l for l in so.splitlines() if l.startswith(("STEP", "CASE_DONE", "SAVED"))]
tail = [l for l in (so + se).splitlines() if any(k in l for k in ("assert", "Assert", "Error", "error:", "EXCEPTION", "Traceback", "Not freed", "leak"))][:8]
print(name, "exit", p.returncode, "secs %.1f" % (time.time() - t0), "done", any(l.startswith("CASE_DONE") for l in lines))
for l in tail:
    print("  !", l[:300])
