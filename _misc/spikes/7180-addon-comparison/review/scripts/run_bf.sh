#!/bin/bash
# review: headless Bforartists, private user folders under review/
export BLENDER_USER_RESOURCES="D:\bfa_spikes_work\7180-addon-comparison\review\userres"
export BLENDER_USER_EXTENSIONS="D:\bfa_spikes_work\7180-addon-comparison\review\userext"
S="$1"; shift
"/c/3D_Stuff/bfa_build_windows_Release_x64_vc17_Release/bin/bforartists.exe" -b --factory-startup --python "$S" -- "$@"
