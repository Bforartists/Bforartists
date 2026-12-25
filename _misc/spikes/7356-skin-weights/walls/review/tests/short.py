# What it is: prints review output lines compactly (issue #7356). Must never: change them.
import sys, json
skip = set(sys.argv[2].split(",")) if len(sys.argv) > 2 else set()
for l in open(sys.argv[1]):
    if l.startswith("R {"): print(" ".join("%s=%s" % (k[:14], v) for k, v in json.loads(l[2:]).items() if k not in skip))
    elif "Error" in l: print(l)
