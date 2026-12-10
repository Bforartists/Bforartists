"""Review: copies of the frozen 4.1 code with one diagnostic patch each (the frozen kit is not touched). Run with plain python.
A  minimal revert: a constrained control (a parent-like constraint acts on it) is predicted for its children as in v3 (the gain-1 target), not from the gained basis
B  overridden control: a control whose basis a Copy Transforms constraint fully replaces is not written and its children are predicted from its evaluated matrix
C  constraint effect frozen at press: the C of a Copy Transforms constraint is taken once at press instead of after every update (removes the feedback only)"""
import shutil, os, hashlib
SRC = (__import__("os").environ.get("PUPPET_WORK", ".") + "/kit/v4_1/code")
DST = (__import__("os").environ.get("PUPPET_WORK", ".") + "/kit/v4_1_engines/cloudrig/review")
L550 = "                Ra = rb @ Rl                                                            # V4 (5.6): children are predicted from what is really written\n"
CE = "            Cm, tgt = self._constraint_effect(c) if (self.has_cons[c] and self.use_constraint_effect) else (None, None)\n"
CAP = "        self.base = dict(pose=pose.copy(), M=M, B=Bb, flipped=flipped, anchor_off=off)\n"


def mk(tag, edits):
    d = os.path.join(DST, "code_" + tag)
    if os.path.exists(d): shutil.rmtree(d)
    shutil.copytree(SRC, d, ignore=shutil.ignore_patterns("__pycache__"))
    p = os.path.join(d, "puppet.py"); s = open(p, encoding="utf-8").read()
    for a, b in edits:
        assert s.count(a) == 1, (tag, a[:60]); s = s.replace(a, b)
    open(p, "w", encoding="utf-8").write(s)
    print(tag, hashlib.sha256(open(p, "rb").read()).hexdigest())


mk("A", [(L550, "                if Cm is None: Ra = rb @ Rl                                             # REVIEW PATCH A: a constrained control keeps the v3 prediction\n")])
mk("B", [(CE, CE + "            if Cm is not None and any(k.type == 'COPY_TRANSFORMS' and not k.mute and k.influence >= 0.999 for k in self.pb[c].constraints):   # REVIEW PATCH B\n"
              "                M_t[c] = M4(self.pb[c].matrix); continue       # REVIEW PATCH B: fully overridden: nothing to write, children follow its evaluated matrix\n")])
mk("C", [(CAP, "        Cb = {c: self._constraint_effect(c) for c, kind, j, gain in items if self.has_cons[c] and any(k.type == 'COPY_TRANSFORMS' and not k.mute and k.influence > 0 for k in self.pb[c].constraints)}   # REVIEW PATCH C\n" + CAP.replace("anchor_off=off)", "anchor_off=off, C=Cb)")),
         (CE, CE + "            if B0 is not None and c in B0.get(\"C\", {}): Cm, tgt = B0[\"C\"][c]          # REVIEW PATCH C: C taken at press, not after the last update\n")])
