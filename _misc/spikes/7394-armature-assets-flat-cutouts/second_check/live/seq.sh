#!/bin/bash
cd "$(dirname "$0")"; R=$RIG_WORK/7394_flat_cutouts
for b in opengl vulkan; do
export BFA_RIG_BASE=$R/second_check/code_patched; bash lr.sh $b path face P_a_face;  bash lr.sh $b reload face P_d_reload
export BFA_RIG_BASE=$R; bash lr.sh $b path face a_face
done; echo seqdone
