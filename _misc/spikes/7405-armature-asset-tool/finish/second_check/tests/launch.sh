#!/bin/bash
# SPDX-License-Identifier: GPL-2.0-or-later
# launcher self-checks on a copy
cd "$(dirname "$0")/../w" || exit 1
for a in "opengl skinned" "opengl rig" "opengl real" "vulkan body"; do set -- $a
 powershell -NoProfile -ExecutionPolicy Bypass -File "$(pwd -W)/launch_user_window.ps1" -Backend $1 -Subject $2 -SelfCheck; done
