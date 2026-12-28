# SPDX-FileCopyrightText: 2026 Bforartists Authors
#
# SPDX-License-Identifier: GPL-2.0-or-later

# BFA - stand-in until slice 10 (#7201), replaced as a whole
PE = {}


def active(*_args, **_kwargs):
    return False


def end_session(*_args, **_kwargs):
    pass


def library_folder(*_args, **_kwargs):
    return ""


def _shown(*_args, **_kwargs):
    return False


def _draw_labels(*_args, **_kwargs):
    pass
