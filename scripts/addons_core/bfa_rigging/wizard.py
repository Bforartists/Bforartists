# SPDX-FileCopyrightText: 2026 Bforartists Authors
#
# SPDX-License-Identifier: GPL-2.0-or-later

# BFA - stand-in until slice 11 (#7201), replaced as a whole
from types import SimpleNamespace

WZ = {}


def active(*_args, **_kwargs):
    return False


def wanted(*_args, **_kwargs):
    return False


def end(*_args, **_kwargs):
    pass


def step(*_args, **_kwargs):
    pass


def draw(*_args, **_kwargs):
    pass


def draw_header(*_args, **_kwargs):
    pass


def draw_sidebar(*_args, **_kwargs):
    pass


def register(*_args, **_kwargs):
    pass


def unregister(*_args, **_kwargs):
    pass


def begin(context, rig, subset=None):
    """Start New Asset from Selected Bones, until the guided steps exist: the asset details with a first guess. A guess
    for some of the bones reads only those, so that no joint lands on a bone that is not saved"""
    from . import contract, partedit
    c = None
    if subset:
        rig.update_from_editmode()
        chosen = [b for b in rig.data.bones if b.name in subset]
        c = contract.guess_from_armature(SimpleNamespace(name=rig.name, data=SimpleNamespace(bones=chosen)))
    partedit.begin(context, rig, c, subset=subset)
    if c is not None:
        partedit.PE["guessed"] = True
