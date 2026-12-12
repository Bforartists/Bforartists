# RK1: debug wrapper: prints, once per dragged joint, attach(), arm_roots, the hips group and arm_or_leg()
import sys, os
CODE = os.environ["PUPPET_CODE"].replace("\\", "/"); sys.path.insert(0, CODE + "/solver"); sys.path.insert(0, CODE)
import solve_priority as K1P
_a0 = K1P.arm_or_leg; SEEN = set()
def _a(stg, dj):
    r = _a0(stg, dj)
    if dj not in SEEN:
        SEEN.add(dj); n = lambda j: stg.S.names[j].split(":")[-1] if j >= 0 else "-"
        print("DBGLIMB dj %s attach %s arm_roots %s hips %s -> %s" % (n(dj), n(stg.attach(dj)), [n(j) for j in stg.arm_roots], [n(j) for j in stg.groups[2]], r), flush=True)
    return r
K1P.arm_or_leg = _a
exec(compile(open(os.path.dirname(os.path.abspath(__file__)) + "/rp63.py").read(), "rp63.py", "exec"))
