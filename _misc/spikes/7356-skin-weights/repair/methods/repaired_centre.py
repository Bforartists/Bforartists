"""Repaired automatic weights, work copy moved to the origin (issue #7356). A thin wrapper: native_repaired.py with one default changed. Must never change anything else."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import native_repaired


def compute_weights(mesh_obj, arm_obj, options=None):
    return native_repaired.compute_weights(mesh_obj, arm_obj, dict({"centre": True}, **(options or {})))
