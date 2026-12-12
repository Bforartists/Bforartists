#!/bin/bash
# V65: real offscreen GPU renders before (v6.4 code) and after (v6.5 code), then the side-by-side composites in pictures/
cd $PUPPET_WORK/window/v6_5/tests; T=$PUPPET_WORK/window/v6_5/tests/p65
PUPPET_CODE=$PUPPET_WORK/window/v6_4/code bash run60.sh p65_pics_old ../scenes/biped_steps.blend $T/pics65.py steps old
unset PUPPET_CODE; bash run60.sh p65_pics_new ../scenes/biped_steps.blend $T/pics65.py steps new
bash run60.sh p65_compose ../scenes/biped_steps.blend $T/compose65.py
