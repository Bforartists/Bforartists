# SPDX-FileCopyrightText: 2026 Bforartists Authors
#
# SPDX-License-Identifier: GPL-2.0-or-later

"""
What an operator run by a button of the guide says. The guide's buttons act on release, so their operator is called from
another operator, and Blender drops the reports of a called operator: they are kept here and said again by the caller.
Errors are not lost either way (a call raises them).
"""
import bpy

SAID = []          # [(report kind set, words)] of the call under way


class Heard:
    """mixin, before bpy.types.Operator: self.report as always, and noted"""

    def report(self, kind, words):
        SAID.append((set(kind), words))
        bpy.types.Operator.report(self, kind, words)
