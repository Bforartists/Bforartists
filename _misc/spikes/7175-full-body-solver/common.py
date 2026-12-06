"""Shared helpers for the spike. Not run directly."""
import os, sys, json, time, platform
import bpy, addon_utils
HERE = os.path.dirname(os.path.abspath(__file__))
RIG = os.path.join(HERE, "rig.blend")
RES = os.path.join(HERE, "results.json")

def args():
    return sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []

def enable_rigify():
    r = addon_utils.enable("rigify", default_set=True, persistent=False)
    return r is not None

def save_result(key, val):
    d = {}
    if os.path.exists(RES):
        d = json.load(open(RES))
    d[key] = val
    json.dump(d, open(RES, "w"), indent=1)

def stats(a):
    import numpy as np
    a = np.asarray(a, float)
    if a.size == 0: return {}
    return dict(mean=float(a.mean()), median=float(np.median(a)),
                p95=float(np.percentile(a, 95)), max=float(a.max()), n=int(a.size))

def machine_info():
    import subprocess
    cpu = ""
    try:
        cpu = subprocess.run(["powershell", "-NoProfile", "-Command", "(Get-CimInstance Win32_Processor).Name"], capture_output=True, text=True, timeout=30).stdout.strip()
    except Exception as e:
        cpu = "unknown (%s)" % e
    import numpy
    return dict(cpu=cpu, logical_cpus=os.cpu_count(), os=platform.platform(), blender=bpy.app.version_string, build_hash=bpy.app.build_hash.decode() if isinstance(bpy.app.build_hash, bytes) else str(bpy.app.build_hash),
                binary=bpy.app.binary_path, python=sys.version.split()[0], numpy=numpy.__version__)
