#!/bin/bash
# run_scores.sh - score every out/<name>.skel.json with the shared scorer (system Python); writes out/scores.json
cd "$(dirname "$0")"
python score_one.py
