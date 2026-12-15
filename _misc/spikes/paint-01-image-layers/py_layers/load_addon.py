# SPDX-FileCopyrightText: 2026 Bforartists Contributors
#
# SPDX-License-Identifier: GPL-2.0-or-later
"""Loader for tests: makes the package importable from this folder and registers it (no install)."""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import bfa_paint_layers_spike as addon


def load():
    try:
        addon.unregister()
    except Exception:
        pass
    addon.register()
    return addon
