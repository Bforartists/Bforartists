"""The session event log: would it tell us next time why a key could not be selected? Window stand-in on the walk; the log started like
the launcher does. Cases: (1) a normal click, (2) Path Handles unticked, then a click on a key, (3) the view's Gizmos toggle off, then a
click, (4) the log file has no absolute folder of the user. -- walk <tag>"""
import os, sys, json, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from simwin import *
from motion_view import mv_log as LOG

kind, tag = args()[0], args()[1]
rows = Rows("p_log %s [%s]" % (kind, tag))
sc, arm, pg, sp = launch_like("walk")
logdir = tempfile.mkdtemp(prefix="mvlog_", dir=os.environ.get("TEMP"))
path = LOG.start(logdir)
fill_all()
a = RT.cache.arms[arm.name]
ks = [f for f in (int(round(k)) for k in C.key_frames_of_bone(a, sp.bone)) if f in a.mats]
pos = np.array([a.mats[f][a.bidx[sp.bone]][:3, 3] for f in ks])
view, proj = side_view(pos.mean(0), dist=max(1.2, float(np.ptp(pos, 0).max()) * 2.2))
win = Window(view, proj)
win.redraw()
xy = project(win, pos)
K = {f: xy[i] for i, f in enumerate(ks)}
win.enter(K[ks[1]] + np.array([150.0, 50.0]))


def lines():
    return [json.loads(l) for l in open(path, encoding="utf-8")]


def since(n):
    return lines()[n:]


n0 = len(lines())
win.click(K[ks[2]])
new = since(n0)
rows("(1) a normal click: the log shows the press and the selection: %s" % sorted(set(e["kind"] for e in new)), any(e["kind"] == "press" for e in new))
n1 = len(lines())
win.leave(); pg.path_edit = False; win.pump(0.4); win.enter(K[ks[3]] + np.array([100.0, 40.0])); win.pump(0.4)
r = win.click(K[ks[3]])
new = since(n1)
why = [e for e in new if e["kind"] in ("gizmo_poll", "setting")]
rows("(2) Path Handles unticked: the click goes to the tool (%s); the log tells why: %s" % (r, [(e["kind"], e.get("name"), e.get("why")) for e in why]),
     any(e["kind"] == "gizmo_poll" and e.get("why") == "Path Handles off" for e in new))
pg.path_edit = True; win.pump(0.4)
n2 = len(lines())
win.leave(); win.sd.show_gizmo = False; win.redraw(); win.enter(K[ks[4]] + np.array([100.0, 40.0])); win.pump(0.4)
r = win.click(K[ks[4]])
new = since(n2)
rows("(3) the view's Gizmos toggle off (not a Motion View setting): the click goes to the tool (%s); the log tells why: %s" % (r, [(e["kind"], e.get("why")) for e in new if e["kind"] == "gizmo_poll"]),
     any(e["kind"] == "gizmo_poll" and "Gizmos" in str(e.get("why")) for e in new))
win.sd.show_gizmo = True
home = os.path.expanduser("~")
txt = open(path, encoding="utf-8").read()
rows("(4) no absolute folder in the log (log_start: %s)" % [e for e in lines() if e["kind"] == "log_start"], home.replace("\\", "\\\\") not in txt and logdir.replace("\\", "\\\\") not in txt)
LOG.stop()
rows.done("p_log_%s_%s" % (kind, tag))
RT.cache.finish(); pg.enabled = False; MV.unregister()
