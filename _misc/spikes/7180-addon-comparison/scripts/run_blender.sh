#!/bin/bash
# plain upstream Blender daily, no add-ons: run_blender.sh <script.py> [args]
export BLENDER_USER_RESOURCES="D:\bfa_spikes_work\7180-addon-comparison\userres_plain"
export BLENDER_USER_EXTENSIONS="D:\bfa_spikes_work\7180-addon-comparison\userext_plain"
S="$1"; shift
"/d/Software/Blender/daily/blender-5.4.0-alpha+daily.fbe82a461016/blender.exe" -b --factory-startup --python "$S" -- "$@"
