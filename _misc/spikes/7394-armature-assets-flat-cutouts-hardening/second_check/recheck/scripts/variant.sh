#!/bin/bash
# variant.sh <add-on tag> <sets...>: measure one add-on on the named sets
cd "$(dirname "$0")"; v=$1; shift
for s in "$@"; do bash run.sh "$(cd ../addons/$v && pwd -W)" - "$(pwd -W)/measure.py" $s $v > ../logs/m_${s}_$v.log 2>&1; echo $v $s $?; done
