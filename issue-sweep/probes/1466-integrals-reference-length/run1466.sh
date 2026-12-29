#!/bin/bash
H=$HYPERION_WORK; R=$H/h7-stress/r1466; WT=$H/wt-h7-b90; TAG=$1
export PATH=$WT/.pixi/envs/dev/bin:$HOME/.pixi/bin:$PATH UW_NO_USAGE_METRICS=1 TMPDIR=$H/cache/tmp
cd $R
for c in over mixed plainmesh noref late bitwise callers; do
  echo "=== $c ($TAG)"
  timeout 900 taskset -c 87 $WT/.pixi/envs/dev/bin/python $R/p1466.py $c 2>&1 | grep -E "^uw3:|^CASE|Error|Traceback" | head -40
done
