# SPDX-FileCopyrightText: 2026 Bforartists Contributors
#
# SPDX-License-Identifier: GPL-2.0-or-later
"""Fix round 8, item 15: the layer keys of the macOS keymap follow that keymap's conventions. Group and Merge Selected use Cmd
(`oskey`) like its `node.group_make` and `object.join`; Shift+D, Delete, A and Alt+A are the same keys as the Windows / Linux
keymap (as `object.duplicate_move`, `object.delete`, `object.select_all` are in the macOS keymap). The keymap files are plain
Python data: they are read as text, so the test runs headless. Run: bforartists.exe -b --factory-startup --python test_keymap_macos.py"""
import os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault("BFA_LAYERS_LOG", os.path.join(os.environ.get("BFA_TEST_OUT", r"D:\bfa_wt\paint-spike\tmp_fix8\out"), "oplog_km.txt"))
import pcommon
from pcommon import Test

T = Test("keymap_macos")
D = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "..", "scripts", "presets", "keyconfig")


def layer_keys(path):
    txt = open(path, encoding="utf-8").read()
    out = {}
    for m in re.finditer(r'\("image\.bfa_layer_key", \{([^}]*)\}, \{"properties": \[\("action", \'(\w+)\'\)\]\}\)', txt):
        out[m.group(2)] = m.group(1)
    return out, txt


win, wtxt = layer_keys(os.path.join(D, "Bforartists.py"))
mac, mtxt = layer_keys(os.path.join(D, "Bforartists-macOS.py"))
T.check("all six layer keys exist in both keymaps", set(win) == set(mac) == {"GROUP", "MERGE_SELECTED", "DUPLICATE", "DELETE", "SELECT_ALL", "DESELECT_ALL"}, (sorted(win), sorted(mac)))
T.check("macOS GROUP is Cmd+G (oskey), as node.group_make", "'G'" in mac["GROUP"] and '"oskey": True' in mac["GROUP"] and '"ctrl"' not in mac["GROUP"], mac["GROUP"])
T.check("macOS MERGE_SELECTED is Cmd+J (oskey), as object.join", "'J'" in mac["MERGE_SELECTED"] and '"oskey": True' in mac["MERGE_SELECTED"] and '"ctrl"' not in mac["MERGE_SELECTED"], mac["MERGE_SELECTED"])
T.check("Windows / Linux GROUP and MERGE_SELECTED stay Ctrl+G / Ctrl+J", '"ctrl": True' in win["GROUP"] and '"ctrl": True' in win["MERGE_SELECTED"])
for act in ("DUPLICATE", "DELETE", "SELECT_ALL", "DESELECT_ALL"):
    T.check("%s is the same key in both keymaps" % act, win[act] == mac[act], (win[act], mac[act]))
# the conventions this keymap uses for the same actions of other editors
T.check("the macOS keymap's node.group_make is Cmd+G", re.search(r'"node.group_make", \{"type": \'G\', "value": \'PRESS\', "oskey": True', mtxt) is not None)
T.check("the macOS keymap's object.join is Cmd+J", re.search(r'"object.join", \{"type": \'J\', "value": \'PRESS\', "oskey": True', mtxt) is not None)
T.check("the macOS keymap's object.duplicate_move is Shift+D", re.search(r'"object.duplicate_move", \{"type": \'D\', "value": \'PRESS\', "shift": True', mtxt) is not None)
T.done()
