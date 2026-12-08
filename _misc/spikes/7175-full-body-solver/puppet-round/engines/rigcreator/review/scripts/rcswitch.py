"""RigG: the kit's Rig with a limb switch in an object-level property group (review code, outside the kit). See wrap_kit.py."""
import bpy
import numpy as np
import puppet as pp

ob = None


def _resolve(path):
    """(owner, attribute) of 'Group[0].prop' on the armature object"""
    head, attr = path.rsplit(".", 1)
    return bpy.data.objects[pp_map_armature[0]].path_resolve(head), attr


pp_map_armature = [None]


class RigG(pp.Rig):
    def __init__(self, map_path, tmp_dir):
        super().__init__(map_path, tmp_dir)
        pp_map_armature[0] = self.map["armature"]
        self.gsw = {ln: lm["switch_group"] for ln, lm in self.limbs.items() if lm.get("switch_group")}

    def _gget(self, sw):
        o, a = _resolve(sw["path"]); return float(getattr(o, a))

    def _gset(self, sw, v):
        o, a = _resolve(sw["path"]); old = getattr(o, a); setattr(o, a, type(old)(v)); return old

    def limb_mode_found(self, ln):
        sw = self.gsw.get(ln)
        if not sw or not (self.limbs[ln].get("ik") or {}).get("target"): return super().limb_mode_found(ln)
        v = self._gget(sw); return "fk" if abs(v - sw["fk"]) <= abs(v - sw["ik"]) else "ik"

    def set_mode(self, mode):
        ch = super().set_mode(mode)
        if mode == "keep" or not self.gsw: return ch
        modes = self.resolve_modes(mode)
        for ln, sw in self.gsw.items():
            new = sw["fk"] if modes[ln] == "fk" else sw["ik"]; old = self._gset(sw, new)
            if float(old) != float(new): ch.append(dict(bone="<object>", prop=sw["path"], old=old, new=new))
        self.vl.update()
        return ch

    def state_key(self, controls):
        k = super().state_key(controls)
        return np.concatenate([k, [self._gget(sw) for sw in self.gsw.values()]]) if self.gsw else k


