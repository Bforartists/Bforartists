# prints the measured numbers of a results JSON in compact form (#7179); changes nothing
import json, sys
def walk(o, path):
    if isinstance(o, dict):
        if "mm" in o and "frames_compared" in o:
            print("%-75s %10.4f mm %9.4f deg  at %s (n=%s)" % (path, o["mm"], o["deg"], o["at"], o["frames_compared"])); return
        for k, v in o.items():
            walk(v, path + "/" + k)
    else:
        s = str(o); print("%-75s %s" % (path, s[:200]))
walk(json.load(open(sys.argv[1])), "")
