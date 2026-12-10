#!/bin/bash
# hl_all.sh <CODEDIR> <LABEL> : tests_headless.py of that code dir on plain and Rigify (2 processes)
S=$PUPPET_WORK/window/v6_3/review/reg/scripts
bash $S/hl.sh $1 $2 plain & bash $S/hl.sh $1 $2 rigify & wait
