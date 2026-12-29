# SPDX-FileCopyrightText: 2026 Bforartists Authors
#
# SPDX-License-Identifier: GPL-2.0-or-later

"""
Waiting (not yet built) armature assets and unapplied handle edits are part of the file.

They are written as text onto their armature (the custom property KEY) whenever they change. That one property is what
makes them
  * saved with the file and there again after loading,
  * brought back by Ctrl+Z of a Build (the undo step taken before the Build holds it) and taken away again by redo,
  * safe on quit and file open: the file is marked as changed while something waits, so the usual question is asked.

The text is JSON with a few tagged types. It is deliberately NOT pickle: a file from somebody else must never be able to
run code. Only plain values, mathutils types, numpy arrays and references to objects by name are read back. A flat
character's picture reading (model["F"]) is not stored, only the artist's choices; the pictures are read again.
"""
import base64
import json
import zlib

import bpy
import numpy as np
from bpy.app.translations import pgettext_rpt as rpt_
from mathutils import Matrix, Quaternion, Vector

KEY = "bfa_rig_waiting"
PACK_AT = 20000          # characters: longer records are compressed
VIEW_KEYS = ("view_state",)          # rebuilt from the handles
TUBE_SKIP = ("acc",)                 # the finder's patch, only meaningful with the drag's caches


class _Unknown(Exception):
    pass


def _enc(x, model):
    if x is None or isinstance(x, (bool, str)):
        return x
    if isinstance(x, np.generic):
        return _enc(x.item(), model)
    if isinstance(x, (int, float)):
        return x
    if model is not None and x is model:
        return {"__": "model"}
    if isinstance(x, Vector):
        return {"__": "vec", "v": list(x)}
    if isinstance(x, Quaternion):
        return {"__": "quat", "v": list(x)}
    if isinstance(x, Matrix):
        return {"__": "mat", "v": [list(r) for r in x]}
    if isinstance(x, np.ndarray):
        packed = base64.b64encode(zlib.compress(np.ascontiguousarray(x).tobytes())).decode("ascii")
        return {"__": "np", "t": x.dtype.str, "s": list(x.shape), "v": packed}
    if isinstance(x, bpy.types.Object):
        try:
            return {"__": "obj", "v": x.name}
        except ReferenceError:          # the mesh was deleted while the asset waits: saving and Build must go on
            return None
    if isinstance(x, list):
        return [_enc(v, model) for v in x]
    if isinstance(x, tuple):
        return {"__": "tuple", "v": [_enc(v, model) for v in x]}
    if isinstance(x, (set, frozenset)):
        return {"__": "set", "v": [_enc(v, model) for v in x]}
    if isinstance(x, dict):
        if all(isinstance(k, str) for k in x) and "__" not in x:
            return {k: _enc(v, model) for k, v in x.items()}
        return {"__": "dict", "v": [[_enc(k, model), _enc(v, model)] for k, v in x.items()]}
    if hasattr(x, "to_dict"):
        return _enc(x.to_dict(), model)
    if hasattr(x, "to_list"):
        return _enc(x.to_list(), model)
    raise _Unknown(type(x).__name__)


def _dec(x, model):
    if isinstance(x, list):
        return [_dec(v, model) for v in x]
    if not isinstance(x, dict):
        return x
    tag = x.get("__")
    if tag is None:
        return {k: _dec(v, model) for k, v in x.items()}
    if tag == "model":
        return model
    if tag == "vec":
        return Vector(x["v"])
    if tag == "quat":
        return Quaternion(x["v"])
    if tag == "mat":
        return Matrix(x["v"])
    if tag == "np":
        dtype = np.dtype(x["t"])
        if dtype.hasobject:
            raise ValueError("object array")
        return np.frombuffer(zlib.decompress(base64.b64decode(x["v"])), dtype=dtype).reshape(x["s"]).copy()
    if tag == "obj":
        return bpy.data.objects.get(x["v"])
    if tag == "tuple":
        return tuple(_dec(v, model) for v in x["v"])
    if tag == "set":
        return set(_dec(v, model) for v in x["v"])
    if tag == "dict":
        return {_dec(k, model): _dec(v, model) for k, v in x["v"]}
    raise ValueError("unknown tag %r" % tag)


# --------------------------------------------------------------------------------------------- one waiting asset
def _part_record(p):
    model = p.get("model")
    out = {k: v for k, v in p.items() if k not in VIEW_KEYS and k not in ("model", "state")}
    st = dict(p["state"])
    prep = st.pop("_prep", None)
    st["tube"] = {k: v for k, v in (st.get("tube") or {}).items() if k not in TUBE_SKIP}
    if prep is not None:
        prep = _enc(dict(region=prep.get("region"), bind_mode=prep.get("bind_mode", "auto")), None)
    rec = dict(part=_enc(out, model), prep=prep)
    if model is not None:
        rec["n"] = [float(c) for c in model["F"].n]
        if model["F"].turn is not None:          # its (u, v) are those of a grid turned with a leaning body
            rec["up"] = list(model["F"].turn)
        rec["model"] = _enc({k: v for k, v in model.items() if k != "F"}, None)
    rec["state"] = _enc(st, model)
    return rec


def _part_from(context, rec):
    from . import session as A
    model = None
    if "model" in rec:
        from . import flat
        model = _dec(rec["model"], None)
        model["F"] = flat.scene_of(context.evaluated_depsgraph_get(), context.scene, rec["n"])
        if "up" in rec:          # no "up": read on the upright grid, as an upright limb and older files are
            model["F"] = model["F"].turned(rec["up"])
        have = {p.id for p in model["F"].pieces}
        if any(i not in have for i in model.get("chosen", ())):
            raise ValueError(rpt_("its pictures are gone or changed"))
    p = _dec(rec["part"], model)
    p["state"] = _dec(rec["state"], model)
    if model is not None:
        p["model"] = model
    st = p["state"]
    if rec.get("prep") is not None:
        prep = _dec(rec["prep"], None)
        t = st.get("tube") or {}
        if prep.get("bind_mode") == "proxy" and t.get("obj") is not None:
            from . import drop
            full = drop.prepare_build(context, st, t["obj"])
            full["region"] = prep.get("region")
        else:
            st["_prep"] = dict(region=prep.get("region"), proxy=None, bind_mode=prep.get("bind_mode", "auto"))
    A.sync_part(p)
    return p


# --------------------------------------------------------------------------- the record on the armature
def signature():
    """changes whenever what would be stored changes (cheap: read at every tick)"""
    from . import session as A
    out = [A.ADJ.get("rig"), A.ADJ.get("sel")]
    for p in A.pending():
        m = p.get("model")
        pos = tuple((n, tuple(round(c, 6) for c in v)) for n, v in sorted(p["pos"].items()))
        flat = None
        if m is not None:
            flat = (tuple(m.get("chosen", ())), repr(m.get("override")), repr(m.get("clicked")), m.get("flip"),
                    m.get("rev"))
        out.append((p["uid"], pos, tuple(sorted(p["moved"])), bool(p.get("flip_bend")),
                    tuple(sorted(p.get("objs", {}).items())), p.get("skin"), p.get("parent"), p.get("twin"),
                    p.get("side"), flat))
    return tuple(out)


def write(rig):
    """the waiting assets of the session, onto its armature; nothing waiting: the property is gone"""
    from . import session as A
    if rig is None or A.ADJ.get("rig") != rig.name:
        return
    if not A.pending():
        if KEY in rig:
            del rig[KEY]
        return
    try:
        built = [dict(coll=p["coll"], pos={k: list(v) for k, v in p["pos"].items()}, moved=sorted(p["moved"]),
                      flip=bool(p.get("flip_bend"))) for p in A.parts() if A.changed(p)]
        sel = next((i for i, p in enumerate(A.pending_new()) if p["uid"] == A.ADJ.get("sel")), None)
        data = dict(v=1, parts=[_part_record(p) for p in A.pending_new()], built=built, sel=sel,
                    snap=list(A.ADJ.get("snap", [])))
        text = json.dumps(data, separators=(",", ":"))
    except _Unknown:          # never silent: the artist is told that saving would not keep them
        from . import entry
        # names the armature: the unknown type's name would tell the artist nothing
        entry._say(rpt_("Waiting armature assets cannot be stored in the file: %s") % rig.name)
        return
    if len(text) > PACK_AT:
        text = "z:" + base64.b64encode(zlib.compress(text.encode("utf-8"))).decode("ascii")
    if rig.get(KEY) != text:
        rig[KEY] = text


def count(rig):
    """how many assets the armature's record holds"""
    d = _read(rig)
    return 0 if d is None else len(d["parts"]) + len(d["built"])


def _read(rig):
    text = rig.get(KEY) if rig is not None else None
    if not isinstance(text, str):
        return None
    try:
        if text.startswith("z:"):
            text = zlib.decompress(base64.b64decode(text[2:])).decode("utf-8")
        d = json.loads(text)
        return d if d.get("v") == 1 else None
    except (ValueError, zlib.error):          # load() says so; this is also read while drawing, where no report can be
        return None


# After Ctrl+Z of a Build the session is read from the record, which has no handle steps: the next Ctrl+Z would go past
# all of them and every waiting asset would be gone. So the steps are remembered here (this run of the program only) for
# the record they led to, and given back with it. Names and positions only, never an object: undo makes new ones
_STEPS = {}


def remember_steps(rig):
    """before a Build, the record is written"""
    from . import session as A
    if rig is None or not A.ADJ.get("undo") or not isinstance(rig.get(KEY), str):
        return
    _STEPS.pop(rig[KEY], None)
    _STEPS[rig[KEY]] = [dict({k: v for k, v in s.items() if k != "parts"},
                             uids=[p["uid"] if p["kind"] == "new" else p["coll"] for p in s["parts"]])
                        for s in A.ADJ["undo"]]
    while len(_STEPS) > 8:
        del _STEPS[next(iter(_STEPS))]


def _steps_back(rig, uid_of):
    """the steps with the assets as they are called now; a step with an asset that is not there any more ends the way
    back"""
    from . import session as A
    here = {p["coll"]: p for p in A.parts() if p["kind"] == "built"}
    here.update({old: A.part(new) for old, new in uid_of.items()})
    out = []
    for s in reversed(_STEPS.get(rig.get(KEY), ())):
        if any(u not in here for u in s["uids"]):
            break
        out.append(dict(parts=[here[u] for u in s["uids"]], sel=uid_of.get(s["sel"]),
                        selected={(uid_of[k[0]], *k[1:]) for k in s["selected"] if k[0] in uid_of},
                        flat_model={uid_of[u]: m for u, m in (s["flat_model"] or {}).items() if u in uid_of},
                        data=[(*d[:-1], uid_of.get(d[-1])) for d in s["data"]]))
    return out[::-1]


def load(context, rig):
    """the armature's record into the (freshly opened) session. -> how many came back, and words for the ones that
    could not"""
    from . import session as A
    data = _read(rig)
    if data is None:
        lost = isinstance(rig.get(KEY), str)          # there is a record, but it cannot be read
        return 0, rpt_("the record on %s cannot be read") % rig.name if lost else ""
    new, lost, uid_of = [], [], {}
    for rec in data["parts"]:
        try:
            p = _part_from(context, rec)
        except Exception as ex:
            import traceback
            traceback.print_exc()
            lost.append(str(ex))
            continue
        uid_of[p["uid"]] = p["uid"] = next(A._uid)
        new.append(p)
    built = {p["coll"]: p for p in A.parts() if p["kind"] == "built"}
    for p in new:
        p["twin"] = uid_of.get(p.get("twin"))
    back = 0
    for b in data["built"]:
        p = built.get(b["coll"])
        if p is None:
            continue
        p["pos"] = {k: Vector(v) for k, v in b["pos"].items()}
        p["moved"], p["flip_bend"] = set(b["moved"]), b["flip"]
        A.sync_part(p)
        back += 1
    A.ADJ["parts"] = [p for p in A.parts() if p["kind"] == "built"] + new
    A.ADJ["snap"] = data.get("snap", [])
    A.compute_links()
    A.ADJ["undo"] = _steps_back(rig, uid_of)
    if new:
        i = data.get("sel")
        A.select(new[i if i is not None and i < len(new) else -1]["uid"])
        from . import drop
        names = [n for p in new for n in p.get("objs", {}) if n in bpy.data.objects]
        drop.ensure_highlights(context.evaluated_depsgraph_get(), names)
    A.check_alive()
    return len(new) + back, (rpt_("%d could not be read back (%s)") % (len(lost), lost[0])) if lost else ""
