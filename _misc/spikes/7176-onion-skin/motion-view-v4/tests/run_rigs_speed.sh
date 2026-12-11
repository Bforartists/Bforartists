#!/bin/bash
V1="$(cd "$(dirname "$0")/.." && pwd)"
EXE="${BFA_EXE:-$BFORARTISTS/bin/bforartists.exe}"
for f in rigify__biped_light rigify__biped_heavy arp__biped_heavy cloudrig__biped_heavy; do
  "$EXE" -b --factory-startup "${MV_RIGS:?set MV_RIGS to the folder with the rig files}/$f.blend" --python "$V1/tests/t10_rigs_speed.py" -- x "$f" 2>&1 | grep -E "RIGSPEED|Traceback|Error" 
done
