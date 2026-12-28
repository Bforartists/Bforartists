# SPDX-FileCopyrightText: 2026 Bforartists Authors
#
# SPDX-License-Identifier: GPL-2.0-or-later

"""
The words the tool says about itself. Here so far: what Ctrl does, counted nouns and the caption of the Build button.
The guide at the bottom of the viewport is added to this module.
"""
from bpy.app.translations import pgettext_iface as iface_

from . import adjust as A


def ctrl_words(context):
    """what holding Ctrl does during a drag: the opposite of the Snap toggle"""
    return iface_("Ctrl: snap off") if context.scene.bfa_rig_snap else iface_("Ctrl: snap")


def plural(n, word="asset"):
    return "%d %s%s" % (n, word, "" if n == 1 else "s")


def build_text():
    n, changed = len(A.pending_new()), [p for p in A.parts() if A.changed(p)]
    if not n:
        return iface_("Apply")
    total = n + len(changed)
    return iface_("Build %d") % total if total > 1 else iface_("Build")
