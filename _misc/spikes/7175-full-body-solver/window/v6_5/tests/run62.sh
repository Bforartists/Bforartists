#!/bin/bash
# V62: run62.sh <tag> <blend> <script> [args after --]   one headless Bforartists on a COPY of the blend; log in tests/logs/<tag>.log, output in tests/out/<tag>
exec bash $PUPPET_WORK/window/v6_5/tests/run60.sh "$@"
