"""scale_sync.py - V611 (R-SC): pose-bone SCALE is part of the solver's model.
Problem (user, biped_light): after limbs were scaled large (Alt+right drag = ScaleDrag, or the Scale mode) the solver's own skeleton (the white joint dots and lines while a drag runs) hung away from the scaled mesh and a drag acted on that wrong model.
Real cause: puppet.Rig keeps the REST segment lengths of the map (S.off, S.rest_len) and re-reads them from the rig only when the map flag `live_lengths` is on, which it is not by default (it is off because on Rigify it made starts with a moved
tweak control worse). The rig itself evaluates the scaled bones (joint_world reads pose-bone head / tail with scale and its inheritance), so read_pose gave a pose whose forward kinematics, built from the rest lengths, did not reach the rig's joints: the press
offset between the solver frame and the rig (Drag.offP) was 100 mm and more, the limb reach / swivel chains of the solver were built from the rest lengths, and the writer then fought the model.
Fix: sync(R) is called at the start of Rig.read_pose (every press without a remembered pose; the remembered pose is dropped by state_key as soon as the rig's joints move, which a scale does). When any read bone is scaled (or was, at the last sync) the lengths are re-read
from the rig (Rig.refresh_lengths: segment length = the rig's joint distance, scale and inheritance included, clipped to 0.5 .. 2 x rest). When the scale is gone again the same call puts the rest lengths back. R.lengths_epoch counts the changes; DragSession.press drops the
solver's length based caches when it sees a new epoch (drop_caches). No effect at all on a rig without pose scale: one cheap loop over the read bones."""
import numpy as np

CLIP = (0.05, 20.0)   # V611 (SC-2): ratio limits of the re-read lengths (tests set (0.5, 2.0) = the old limits, as a negative control)
ENABLED = True   # tests switch it off to show what the solver did before R-SC


def _scaled(R):
    """True when a read bone of the map has an evaluated scale (pose scale times inherited scale) other than 1"""
    pb = R.pb
    for rb in set(R.rorg):
        M = np.array(pb[rb].matrix)[:3, :3]; n = np.linalg.norm(M, axis=0)
        if np.abs(n - 1.0).max() > 2e-3: return True
    return False


def sync(R):
    """re-read the segment lengths from the rig when pose scale is (or was) in play; returns True when the lengths changed"""
    if not ENABLED or getattr(R, "live_lengths", False): return False          # the map's own switch already does it at every press
    s = _scaled(R); was = getattr(R, "_v611_scaled", False)
    if not s and not was: return False
    worst = R.refresh_lengths(lo=CLIP[0], hi=CLIP[1])   # V611 (SC-2): wide clip: a segment scaled 2.5 (or 8, the gesture's ceiling) is a real length, not a rig error to be cut at 2
    R._v611_scaled = s
    if worst > 1e-9: R.lengths_epoch = getattr(R, "lengths_epoch", 0) + 1; return True
    return False


def drop_caches(solver):
    """the staged solver's caches that hold lengths (limb chains, chain reach, the inner solvers with their direction lengths, frame cache)"""
    for a, v in (("_lc", None), ("_ch", {}), ("cache", {}), ("_fc", {})):
        if hasattr(solver, a): setattr(solver, a, v)
