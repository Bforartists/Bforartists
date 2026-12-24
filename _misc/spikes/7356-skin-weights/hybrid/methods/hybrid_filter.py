# What it is: experiment (issue #7356): the repaired surface weights, minus the bones that the volume solve places
#   too far in the skeleton from where a point belongs. It only removes and rescales repaired weights.
# Must never: use any distance through cubes, change mesh data, transforms, bones or selection, or save files.
"""compute_weights(mesh_obj, arm_obj, options=None) -> dict

Variant "strict" (A in PLAN.md): a repaired bone goes when it is STEPS or more bones from the point's
strongest volume bone. Variant "lead" (B, hybrid_lead.py): and the volume gives it no weight at all.
"volume": options handed to the volume core (the tests move its grid with grid_offset).
"""
import os
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(1, os.path.join(os.path.dirname(os.path.dirname(HERE)), "final", "methods"))
import base_repaired
import volume_heat
import volume_weights

STEPS = 2          # fixed in PLAN.md before any result
KEEP_LEAST = 0.05  # less repaired weight than this left: the filter is not believed, the point stays


def skeleton_steps(arm_obj, names):
    """Parent/child steps between deform bones; a bone's parent is its nearest deforming ancestor."""
    index = {n: i for i, n in enumerate(names)}
    steps = np.full((len(names), len(names)), 999)
    np.fill_diagonal(steps, 0)
    for name, i in index.items():
        parent = arm_obj.data.bones[name].parent
        while parent is not None and parent.name not in index:
            parent = parent.parent          # mechanism bones in between are not a step of their own
        if parent is not None:
            steps[i, index[parent.name]] = steps[index[parent.name], i] = 1
    for k in range(len(names)):             # all pairs; a few hundred bones at most
        steps = np.minimum(steps, steps[:, k:k + 1] + steps[k:k + 1, :])
    return steps


def volume_weights_of(meshes, arm_obj, options):
    """The patched candidate's core path with its own defaults; writes nothing."""
    merged = dict(volume_weights.DEFAULTS, **(options or {}))
    core = {k: merged[k] for k in volume_heat.DEFAULTS}
    reply = volume_heat.compute_weights(meshes, arm_obj, dict(core, write=False, keep=True))
    data = reply.pop("_data")
    return data["weights"].astype(np.float64), data["names"], reply


def read_weights(meshes, names):
    rows = []
    for ob in meshes:
        column = {g.index: names.index(g.name) for g in ob.vertex_groups if g.name in names}
        w = np.zeros((len(ob.data.vertices), len(names)))
        for v in ob.data.vertices:
            for g in v.groups:
                if g.group in column:
                    w[v.index, column[g.group]] = g.weight
        rows.append(w)
    return np.concatenate(rows)


def filtered(surface, volume, steps, variant):
    """(new weights, points that changed, fallback mask, points without volume weight). Pure arrays."""
    top = volume.max(1)
    dominant = volume >= (top - 1e-6)[:, None]
    near = np.zeros(surface.shape, bool)
    for bone in range(surface.shape[1]):    # near any of the dominant bones
        near[dominant[:, bone]] |= steps[bone] < STEPS
    if variant == "lead":
        near |= volume > 0
    kept = np.where(near, surface, 0.0)
    total, left = surface.sum(1), kept.sum(1)
    dropped = (surface > 0) & ~near
    unknown = top <= 0
    fallback = (total > 0) & dropped.any(1) & (unknown | (left < KEEP_LEAST * total))
    changed = dropped.any(1) & ~fallback & ~unknown
    out = surface.copy()
    out[changed] = kept[changed] / left[changed, None]
    return out, changed, fallback, unknown


def write_changed(meshes, names, surface, out, changed):
    """Only points that changed are touched: every other weight stays as the repair wrote it."""
    base = 0
    for ob in meshes:
        n = len(ob.data.vertices)
        for i, name in enumerate(names):
            group = ob.vertex_groups.get(name)
            here = changed[base:base + n]
            gone = np.flatnonzero(here & (surface[base:base + n, i] > 0) & (out[base:base + n, i] <= 0))
            if len(gone):
                group.remove([int(v) for v in gone])
            for v in np.flatnonzero(here & (out[base:base + n, i] > 0)):
                group.add([int(v)], float(out[base + v, i]), "REPLACE")
        base += n
        ob.data.update()


def compute_weights(mesh_obj, arm_obj, options=None, variant="strict"):
    start = time.perf_counter()
    o = dict(options or {})
    meshes = list(mesh_obj) if isinstance(mesh_obj, (list, tuple)) else [mesh_obj]
    # Volume first: it only reads, and it must see the meshes as the caller gave them.
    volume, names, vreply = volume_weights_of(meshes, arm_obj, o.get("volume"))
    volume_seconds = time.perf_counter() - start
    reply = base_repaired.compute_weights(meshes, arm_obj, {})
    repair_seconds = time.perf_counter() - start - volume_seconds
    t = time.perf_counter()
    surface = read_weights(meshes, names)
    out, changed, fallback, unknown = filtered(surface, volume, skeleton_steps(arm_obj, names), variant)
    write_changed(meshes, names, surface, out, changed)
    removed = np.where(changed[:, None], np.maximum(surface - out, 0), 0).sum(1) / np.maximum(surface.sum(1), 1e-20)
    lost_top = changed & (out[np.arange(len(out)), surface.argmax(1)] <= 0)
    reply.update(
        variant=variant, points=len(surface), points_changed=int(changed.sum()),
        points_fallback=int(fallback.sum()), points_no_volume=int((unknown & (surface.sum(1) > 0)).sum()),
        points_lost_strongest_bone=int(lost_top.sum()), weight_removed_mean=float(removed.mean()),
        volume_ok=vreply["ok"], volume_seconds=volume_seconds, repair_seconds=repair_seconds,
        filter_seconds=time.perf_counter() - t)
    reply["seconds"] = time.perf_counter() - start
    reply["message"] = "%s; volume filter: %d points changed, %d fell back" % (
        reply["message"], reply["points_changed"], reply["points_fallback"])
    return reply
