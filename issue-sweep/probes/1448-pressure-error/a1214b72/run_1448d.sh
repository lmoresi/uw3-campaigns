#!/bin/bash
H=$HYPERION_WORK
cd $H/h7-stress/r1423
export PATH=$HOME/.pixi/bin:$PATH UW_NO_USAGE_METRICS=1 TMPDIR=$H/cache/tmp
PX="taskset -c 87 pixi run --manifest-path ../../wt-h7-b90/pixi.toml -e dev python"
for g in reuse mass free_surface; do timeout 1500 $PX r1448d.py $g > r1448d_$g.txt 2>&1; echo "rc=$? $g"; done
echo done
