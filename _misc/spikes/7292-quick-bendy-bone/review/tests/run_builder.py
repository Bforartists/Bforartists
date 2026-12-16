"""Review of #7292: runs one of the builder's headless tests UNCHANGED, but with the add-on taken from the builder's folder
('orig') or from review/code_patched ('patched'), and every result file written to review/results/rerun_<which>/.
Args after "--": <test name, e.g. t5_undo> <orig|patched>. Started by run_head.sh (headless, no GPU)."""
import os, sys, runpy
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
REV = os.path.dirname(HERE)
WORK = os.path.dirname(REV)
TESTS = os.path.join(WORK, "tests")
argv = sys.argv[sys.argv.index("--") + 1:]
name, which = argv[0], argv[1]
addon_parent = WORK if which == "orig" else os.path.join(REV, "code_patched")
sys.path.insert(0, TESTS)
import common                                   # the builder's helpers, read only
common.RESULTS = os.path.join(REV, "results", "rerun_" + which)
os.makedirs(common.RESULTS, exist_ok=True)


def load_addon():
    if addon_parent not in sys.path:
        sys.path.insert(0, addon_parent)
    import bfa_quick_bendy as qb
    assert os.path.dirname(os.path.dirname(qb.__file__)) == addon_parent, qb.__file__
    return qb


common.load_addon = load_addon
# the test's own "--" arguments follow the two runner arguments
sys.argv = sys.argv[:sys.argv.index("--") + 1] + argv[2:]
print("REVIEW RUN", name, which, "add-on from", addon_parent, "results to", common.RESULTS, flush=True)
runpy.run_path(os.path.join(TESTS, name + ".py"), run_name="__main__")
