"""Runner of the skin weight test bench (issue #7356). Any Python 3 with the standard library.

    python run_bench.py --method <method.py> [--cases all | a,b,c] [--out results] [--no-pictures]

One headless Bforartists process per case, so that a crash, time or memory belongs to one case.
Writes only inside --out and the bench's own tmp and userres folders.
"""
import argparse
import ctypes
import ctypes.wintypes
import json
import os
import re
import subprocess
import sys
import tempfile
import threading
import time

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from run_cases import all_cases
HERE = os.path.dirname(os.path.abspath(__file__))
BFA = os.environ.get("BFORARTISTS", "")     # the Bforartists (or Blender) executable
# Temporary files, the private settings folder and the results stay out of the source tree.
WORK = os.environ.get("SKIN_WORK") or os.path.join(tempfile.gettempdir(), "skin_weights_7356")
NOISE = re.compile(r"scripts disabled|Read blend|Saved:|BENCH ")
MESSAGE = re.compile(r"warn|error|bone heat|fail|exception|traceback", re.I)


class _Counters(ctypes.Structure):
    _fields_ = [("cb", ctypes.wintypes.DWORD), ("PageFaultCount", ctypes.wintypes.DWORD)] + \
        [(n, ctypes.c_size_t) for n in ("Peak", "Working", "QPP", "QP", "QPNP", "QNP", "Page", "PeakPage")]


def watch(proc, samples, stop):
    """(time, working set MB) of our own child, every 20 ms."""
    psapi = ctypes.WinDLL("psapi")
    psapi.GetProcessMemoryInfo.argtypes = [ctypes.wintypes.HANDLE, ctypes.c_void_p, ctypes.wintypes.DWORD]
    c = _Counters()
    c.cb = ctypes.sizeof(c)
    while not stop.is_set():
        if psapi.GetProcessMemoryInfo(int(proc._handle), ctypes.byref(c), c.cb):
            samples.append((time.time(), c.Working / 2**20))
        time.sleep(0.02)


def run_case(method, case, out, options, pictures, timeout):
    name = os.path.splitext(os.path.basename(method))[0]
    logs = os.path.join(out, name, "logs")
    os.makedirs(logs, exist_ok=True)
    result_path = os.path.join(out, name, case + ".json")
    for p in (result_path, os.path.join(out, name, case + ".npz")):
        if os.path.exists(p):
            os.remove(p)
    tmp, userres = os.path.join(WORK, "tmp"), os.path.join(WORK, "userres")
    for folder in (tmp, userres):
        os.makedirs(folder, exist_ok=True)
    env = dict(os.environ, TEMP=tmp, TMP=tmp, BLENDER_USER_RESOURCES=userres, PYTHONDONTWRITEBYTECODE="1")
    cmd = [BFA, "-b", "--factory-startup", "--python-exit-code", "1", "--python", os.path.join(HERE, "worker.py"),
           "--", "--method", os.path.abspath(method), "--case", case, "--out", os.path.abspath(out),
           "--options", options]
    if not pictures:
        cmd.append("--no-pictures")
    log_path = os.path.join(logs, case + ".log")
    samples, stop = [], threading.Event()
    started = time.time()
    with open(log_path, "w") as log:
        proc = subprocess.Popen(cmd, stdout=log, stderr=subprocess.STDOUT, env=env)
        t = threading.Thread(target=watch, args=(proc, samples, stop))
        t.start()
        try:
            code = proc.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            proc.kill()                      # our own child only
            code = "timeout after %d s" % timeout
        finally:
            stop.set()
            t.join()
    result = {"case": case, "method": name, "status": "process died before the case started"}
    if os.path.exists(result_path):
        result = json.load(open(result_path))
    result["exit"] = code
    result["wall_seconds"] = time.time() - started
    result["printed"] = sorted({ln.strip() for ln in open(log_path, errors="replace")
                                if MESSAGE.search(ln) and not NOISE.search(ln)})[:30]
    begin, end = result.get("mem_window_start"), result.get("mem_window_end")
    peak = result.get("mem_peak_raised_mb")
    if peak is None and begin:
        inside = [m for t_, m in samples if begin <= t_ <= (end or 1e18)]
        if inside:
            peak = max(0.0, max(inside) - result["mem_before_mb"])
    result["method_peak_memory_mb"] = peak
    with open(result_path, "w") as f:
        json.dump(result, f, indent=1)
    return result


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--method", required=True)
    ap.add_argument("--cases", default="all")
    ap.add_argument("--out", default=os.path.join(WORK, "results"))
    ap.add_argument("--options", default="", help="JSON passed to compute_weights as options")
    ap.add_argument("--no-pictures", action="store_true")
    ap.add_argument("--timeout", type=int, default=1800)
    a = ap.parse_args()
    if not os.path.isfile(BFA):
        ap.error("set BFORARTISTS to the Bforartists (or Blender) executable")
    cases = all_cases() if a.cases == "all" else a.cases.split(",")
    for case in cases:
        r = run_case(a.method, case, a.out, a.options, not a.no_pictures, a.timeout)
        st = r.get("static", {})
        print("%-28s %-10s no weight %s  wrong %s  method %.2f s  total %.0f s" % (
            case, r["status"], st.get("points_without_weight", "-"),
            (r.get("wrong_part") or {}).get("mean"), r.get("seconds", float("nan")), r["wall_seconds"]), flush=True)


main()
