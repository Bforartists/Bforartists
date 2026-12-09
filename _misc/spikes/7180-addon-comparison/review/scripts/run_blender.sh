#!/bin/bash
# review: headless Blender daily, private user folders under review/
export BLENDER_USER_RESOURCES="D:\bfa_spikes_work\7180-addon-comparison\review\userres_plain"
export BLENDER_USER_EXTENSIONS="D:\bfa_spikes_work\7180-addon-comparison\review\userext_plain"
S="$1"; shift
"/d/Software/Blender/daily/blender-5.4.0-alpha+daily.fbe82a461016/blender.exe" -b --factory-startup --python "$S" -- "$@"
