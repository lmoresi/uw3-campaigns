#!/bin/bash
H=$HYPERION_WORK; R=$H/h7-stress/r1477; WT=$H/wt-h7-b90
export PATH=$WT/.pixi/envs/dev/bin:$HOME/.pixi/bin:$PATH UW_NO_USAGE_METRICS=1 TMPDIR=$H/cache/tmp
cd $R; timeout 1700 taskset -c 87 $WT/.pixi/envs/dev/bin/python $R/pk.py "$@" 2>&1 | grep -E "^uw3:|^CASE|Error|Traceback|Segmentation"
