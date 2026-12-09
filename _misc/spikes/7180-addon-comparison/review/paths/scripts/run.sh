#!/bin/bash
# headless Bforartists, private resources under review/paths
export BLENDER_USER_RESOURCES="D:\bfa_spikes_work\7180-addon-comparison\review\paths\userres"
export BLENDER_USER_EXTENSIONS="D:\bfa_spikes_work\7180-addon-comparison\review\paths\userext"
export BLENDER_USER_CONFIG="D:\bfa_spikes_work\7180-addon-comparison\review\paths\userres\config"
export BLENDER_USER_SCRIPTS="D:\bfa_spikes_work\7180-addon-comparison\review\paths\userres\scripts"
S="$1"; shift
"/c/3D_Stuff/bfa_build_windows_Release_x64_vc17_Release/bin/bforartists.exe" -b --factory-startup --python "$S" -- "$@"
