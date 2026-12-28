# SPDX-FileCopyrightText: 2026 Bforartists Authors
#
# SPDX-License-Identifier: GPL-2.0-or-later

# BFA - stand-in until slice 11 (#7201), replaced as a whole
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
