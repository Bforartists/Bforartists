# SPDX-FileCopyrightText: 2026 Bforartists Authors
#
# SPDX-License-Identifier: GPL-2.0-or-later
"""RVS1 memory: process private bytes over many solves, failing calls and created / destroyed objects (one recorded skeleton per rig). usage: python mem_rvs.py <build dir> <out json>"""
import sys, os, json, ctypes, ctypes.wintypes as wt, gc
import numpy as np
BUILD, OUT = sys.argv[1], sys.argv[2]; sys.path.insert(0, BUILD); sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.argv = [sys.argv[0], BUILD]
import puppet_native as PN
from boundary_poc import skel_settings, pose


class PMC(ctypes.Structure):
    _fields_ = [("cb", wt.DWORD), ("PageFaultCount", wt.DWORD), ("PeakWorkingSetSize", ctypes.c_size_t), ("WorkingSetSize", ctypes.c_size_t), ("QuotaPeakPagedPoolUsage", ctypes.c_size_t), ("QuotaPagedPoolUsage", ctypes.c_size_t),
                ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t), ("QuotaNonPagedPoolUsage", ctypes.c_size_t), ("PagefileUsage", ctypes.c_size_t), ("PeakPagefileUsage", ctypes.c_size_t), ("PrivateUsage", ctypes.c_size_t)]


_k = ctypes.WinDLL("kernel32", use_last_error=True)
_k.GetCurrentProcess.restype = wt.HANDLE
_k.K32GetProcessMemoryInfo.argtypes = [wt.HANDLE, ctypes.POINTER(PMC), wt.DWORD]; _k.K32GetProcessMemoryInfo.restype = wt.BOOL


def priv():
    c = PMC(); c.cb = ctypes.sizeof(c)
    if not _k.K32GetProcessMemoryInfo(_k.GetCurrentProcess(), ctypes.byref(c), c.cb): raise OSError(ctypes.get_last_error())
    return c.PrivateUsage / 1e6


sk, st, gl = skel_settings(60); N = 60; r = pose(N); sv = PN.NativePuppetSolver(sk, st, gl); tg = np.array([2.0, 1.0, 3.0])
marks = []
def phase(name, n, f):
    for i in range(n): f(i)
    gc.collect(); marks.append((name, round(priv(), 2)))
phase("warm", 200, lambda i: sv.solve(*r, [(0, r[4][0])], (N - 1, tg + 0.01 * (i % 7)), tol=1e-6))
for rep in range(3):
    phase("solves %d" % rep, 20000 // 3, lambda i: sv.solve(*r, [(0, r[4][0])], (N - 1, tg + 0.01 * (i % 7)), tol=1e-6))
    def bad(i):
        try: sv.solve(*r, [(0, r[4][0]), (999, r[4][0])], (N - 1, tg), tol=1e-6)
        except Exception: pass
        try: sv.solve(*r, [], (N - 1, tg), tol=1e-6, prior_to=1)
        except Exception: pass
    phase("errors %d" % rep, 10000 // 3, bad)
    phase("objects %d" % rep, 700, lambda i: PN.NativePuppetSolver(sk, st, gl).solve(*r, [], (N - 1, tg), tol=1e-4))
json.dump(dict(build=PN.BUILD, marks=marks), open(OUT, "w"), indent=1); print(PN.BUILD, marks)
