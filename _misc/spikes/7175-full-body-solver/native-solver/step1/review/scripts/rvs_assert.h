// SPDX-FileCopyrightText: 2026 Bforartists Authors
//
// SPDX-License-Identifier: GPL-2.0-or-later
// RVS1: force-included (/FI) in the review's CHECKED builds only. The module is built with the static CRT (cl's default /MT, no /MD in build_module.bat), so a failed assert() opened the
// "Microsoft Visual C++ Runtime Library" dialog of the module's own CRT and the process waited for a click. Here an Eigen assert prints one line and exits with code 3: no dialog, ever.
#pragma once
#include <cstdio>
#include <cstdlib>
#define eigen_assert(x) do { if (!(x)) { std::fprintf(stderr, "EIGEN ASSERT FAILED: %s (%s:%d)\n", #x, __FILE__, __LINE__); std::fflush(stderr); std::_Exit(3); } } while (0)
