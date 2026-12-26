#!/bin/bash
H=$HYPERION_WORK
cd $H/h7-stress/r1423
export PATH=$HOME/.pixi/bin:$PATH UW_NO_USAGE_METRICS=1 TMPDIR=$H/cache/tmp
PX="taskset -c 87 pixi run --manifest-path ../../wt-h7-b90/pixi.toml -e dev python"
timeout 300 $PX q1463.py > q1463.txt 2>&1; echo "rc=$? q"
for u in units nd; do timeout 1800 $PX a1463.py visc $u > a1463_run_$u.txt 2>&1; echo "rc=$? a $u"; done
echo done
