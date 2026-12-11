import sys, os, runpy
A = sys.argv[sys.argv.index("--") + 1:]; code = A[0]; sys.argv = sys.argv[:sys.argv.index("--") + 1] + A[1:]
try:
    runpy.run_path(os.path.join(code, "tests_headless.py"), run_name="__main__")
finally:
    for n in ("puppet", "puppet_window", "puppet_v61_live", "puppet_v62_edit", "puppet_v60_build"):
        m = sys.modules.get(n); print("IMPORTED", n, getattr(m, "__file__", None), flush=True)
