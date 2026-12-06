#!/bin/bash
# usage: run_bf.sh <script.py> [args after --]   headless Bforartists w/ private resources
W=/d/bfa_spikes_work/7180-addon-comparison
export BLENDER_USER_RESOURCES="D:\bfa_spikes_work\7180-addon-comparison\userres"
export BLENDER_USER_EXTENSIONS="D:\bfa_spikes_work\7180-addon-comparison\userext"
S="$1"; shift
"/c/3D_Stuff/bfa_build_windows_Release_x64_vc17_Release/bin/bforartists.exe" -b --factory-startup --python "$S" -- "$@"
