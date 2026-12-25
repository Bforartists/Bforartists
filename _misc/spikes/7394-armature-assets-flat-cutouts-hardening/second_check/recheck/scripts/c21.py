"""The 21 script characters with the round's own script, results written here.  run.sh <add-on> - c21.py <tag>"""
import sys, os, runpy
sys.dont_write_bytecode = True
_H = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); W = os.path.dirname(os.path.dirname(_H)); TAG = sys.argv[-1]
C = "chibi lanky robot gown noalpha tiny_far huge_floor run_left tpose two_piece fingers two_close ape face stick pivot_in h_granny h_kid h_doll h_cheer h_sailor".split()
sys.argv = [sys.argv[0], "--"] + C; sys.path.insert(0, os.path.join(W, "check21"))
import rlib
rlib.RES = os.path.join(_H, "out", TAG); os.makedirs(rlib.RES, exist_ok=True)
src = open(os.path.join(W, "check21", "m_drop.py"), encoding="utf-8").read()
a = 'SHEETS = os.path.join(HERE, "sheets")'; assert src.count(a) == 1
exec(compile(src.replace(a, 'SHEETS = %r' % os.path.join(_H, "out", TAG, "sheets")), "m_drop.py", "exec"), dict(__name__="__main__", __file__=os.path.join(W, "check21", "m_drop.py")))
