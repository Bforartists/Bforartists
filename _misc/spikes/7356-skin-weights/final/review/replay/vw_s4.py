# What it is: replay_core.py on stored volume_weights_measure weights, 4 passes (#7356 review). Must never: be taken for a method.
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import replay_core


def compute_weights(mesh_obj, arm_obj, options=None):
    return replay_core.run("volume_weights_measure", 4, mesh_obj, arm_obj)
