"""reverse-apply a unified diff (content match, line endings ignored): python unpatch.py <file> <diff>"""
import sys
f, d = sys.argv[1], sys.argv[2]
src = open(f, "rb").read().decode("utf-8"); nl = "\r\n" if "\r\n" in src else "\n"; L = src.replace("\r\n", "\n").split("\n")
hunks = []; cur = None
for ln in open(d, "rb").read().decode("utf-8").replace("\r\n", "\n").split("\n"):
    if ln.startswith("@@"): cur = dict(old=[], new=[]); hunks.append(cur); continue
    if cur is None or ln.startswith("---") or ln.startswith("+++"): continue
    if ln.startswith("+"): cur["new"].append(ln[1:])
    elif ln.startswith("-"): cur["old"].append(ln[1:])
    elif ln.startswith(" "): cur["old"].append(ln[1:]); cur["new"].append(ln[1:])
ok = 0
for h in hunks:
    n = len(h["new"]); found = [i for i in range(len(L) - n + 1) if L[i:i + n] == h["new"]]
    if len(found) != 1: print("hunk not found uniquely", len(found), h["new"][:1]); continue
    i = found[0]; L[i:i + n] = h["old"]; ok += 1
open(f, "wb").write(nl.join(L).encode("utf-8")); print(f, ok, "of", len(hunks), "hunks reversed")
