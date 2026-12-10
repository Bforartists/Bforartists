"""V6 test helper: the short joint names (scen5.SHORT) of a biped, looked up in the map of any rig of the round (plain, rigify, arp, mixamo, cloudrig, rigcreator)."""
import numpy as np
import scen5 as SC


class Subj6(SC.Subject):
    def __init__(self, kind, S, fwd, up, rolemap):
        self.kind = kind; self.S = S; self.names = rolemap
        self.FWD = np.asarray(fwd, float); self.UP = np.asarray(up, float)
        r = S.P0[S.idx[self.names["RightArm"]]] - S.P0[S.idx[self.names["LeftArm"]]]; r = r - (r @ self.UP) * self.UP
        self.RIGHT = SC.unit(r); self.LEFT = -self.RIGHT


def make(kind, R):
    S = R.S
    if kind == "plain": nm = dict(SC.NAMES["plain"])
    else:
        nm = dict(SC.NAMES["rigify"]); ix = S.idx
        spines = sorted([n for n in ix if n.startswith("spine")]); chest = R.map.get("roles", {}).get("chest")
        if "spine3" not in ix and chest: nm["Spine2"] = chest; nm["Spine1"] = spines[-2] if len(spines) > 1 else spines[0]; nm["Spine"] = spines[0]
        for s_, n in list(nm.items()):
            if n not in ix: raise KeyError("subject %s: %s -> %s not in the map" % (kind, s_, n))
    return Subj6(kind, S, R.fwd, R.up, nm)
