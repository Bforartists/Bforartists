"""Runs one of the round's tests with its result files written into this folder.  run.sh <add-on> - wrap.py <test name> [args]"""
import sys, os, runpy
sys.dont_write_bytecode = True
H = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); W = os.path.dirname(os.path.dirname(H))
i = sys.argv.index("--"); t = sys.argv[i + 1]; sys.argv = sys.argv[:i + 1] + sys.argv[i + 2:]
sys.path.insert(0, os.path.join(W, "tests"))
import flib
flib.RES = os.path.join(H, "out", "tests"); os.makedirs(flib.RES, exist_ok=True)
if t == "t_same" and sys.argv[-1] != "base":
    import shutil; b = os.path.join(W, "results", "same_base.json")
    if os.path.exists(b): shutil.copy(b, flib.RES)
runpy.run_path(os.path.join(W, "tests", t + ".py"), run_name="__main__")
