"""Motion View v3: the session event log, so the next hands-on can be diagnosed.

What: one JSON line per event appended to `events_<stamp>.jsonl` in the launcher's log folder, flushed on every line. Events: every press that
reached the add-on (with what it hit; REVIEW4: in the gizmo route a press that hit nothing never reaches the add-on, Blender gives it to the
active tool, so it is not in the log: the 'hover' and 'gizmo_poll' lines show what the hit test saw and why the gizmo was not there),
gesture start / end / cancel with its kind, every refusal with its reason, key selections (by a click, or read back from the f-curves),
mode and selection changes that add or remove paths, changes of the Motion View settings, and any caught exception.
Why: the animator reported two things without a traceback ("could not select any keyframes", "could not grab the first frame"); a log of
what the tool saw and decided shows whether a press reached the add-on, what the hit test returned and why a gesture was refused.
Off unless the launcher starts it (`start(folder)`): then `log()` is one boolean test and nothing else, and nothing is written anywhere.

PROTOTYPE ONLY: a research aid. Native code would use the operator reports and the info log; there is no separate event file.
"""
import atexit
import json
import os
import time

_STATE = {"f": None, "path": None, "t0": 0.0, "n": 0}
_HOME = os.path.expanduser("~") if os.path.expanduser("~") not in ("~", "/", "") else ""


def start(folder):
    """open `events_<stamp>.jsonl` in `folder` (created if needed); returns the path. Called by the launcher script only."""
    stop()
    os.makedirs(folder, exist_ok=True)
    stamp = time.strftime("%Y%m%d_%H%M%S")
    p = os.path.join(folder, "events_%s.jsonl" % stamp)
    _STATE.update(f=open(p, "a", encoding="utf-8"), path=p, t0=time.time(), n=0)
    log("log_start", file=os.path.basename(p))       # REVIEW4: the file name only, not the user's absolute folder
    if not _STATE.get("atexit"):                     # REVIEW4: closed when Bforartists quits (and by the add-on's unregister)
        atexit.register(stop)
        _STATE["atexit"] = True
    return p


def stop():
    f = _STATE["f"]
    _STATE["f"] = None
    if f is not None:
        try:
            f.close()
        except Exception:   # already closed (the process is ending)
            pass


def enabled():
    return _STATE["f"] is not None


def log(kind, **data):
    """append one event; never raises (a log must not break the tool) and costs one test when off"""
    f = _STATE["f"]
    if f is None:
        return
    try:
        data["kind"] = kind
        data["t"] = round(time.time() - _STATE["t0"], 3)
        for k, v in data.items():                    # REVIEW4: tracebacks carry absolute paths: the user's home folder becomes "~"
            if isinstance(v, str) and _HOME and _HOME in v:
                data[k] = v.replace(_HOME, "~")
        f.write(json.dumps(data, default=str) + "\n")
        f.flush()
        _STATE["n"] += 1
    except Exception:   # disk full, closed file: drop the line, keep the tool working
        pass


def hit_info(hit):
    """a Hit as plain data for a log line"""
    if hit is None:
        return None
    return dict(hit_kind=hit.kind, frame=int(hit.frame), path=hit.spec.label, side=hit.side)
