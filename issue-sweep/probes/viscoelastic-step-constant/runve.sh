#!/bin/bash
H=$HYPERION_WORK; R=$H/h7-stress/rve; WT=$H/wt-h7-b90; TAG=$1; shift
export PATH=$WT/.pixi/envs/dev/bin:$HOME/.pixi/bin:$PATH UW_NO_USAGE_METRICS=1 TMPDIR=$H/cache/tmp
cd $R
for c in "$@"; do echo "=== $c ($TAG)"; timeout 1500 taskset -c 87 $WT/.pixi/envs/dev/bin/python $R/pve.py $c 2>&1 | grep -E "^uw3:|^CASE|Error|Traceback" | head -40; done
