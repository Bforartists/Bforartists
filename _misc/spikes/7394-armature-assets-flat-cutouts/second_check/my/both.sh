#!/bin/bash
# both.sh <script> [args]: the same test on the build round's add-on and on the patched copy
P="$(cd "$(dirname "$0")" && pwd -W)"
S=$1; shift
RV_ADDON="$P/../code_patched" RV_TAG=_patched bash "$P/run.sh" - "$P/$S" "$@"
