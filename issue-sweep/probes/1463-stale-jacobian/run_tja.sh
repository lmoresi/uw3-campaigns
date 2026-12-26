#!/bin/bash
H=$HYPERION_WORK
cd $H/h7-stress/r1423
export PATH=$HOME/.pixi/bin:$PATH UW_NO_USAGE_METRICS=1 TMPDIR=$H/cache/tmp
PX="taskset -c 87 pixi run --manifest-path ../../wt-h7-b90/pixi.toml -e dev python"
for c in visc ve_dt; do for u in units nd; do
  timeout 900 $PX tj1463.py $c $u > tj1463_run_${c}_$u.txt 2>&1; echo "rc=$? tj $c $u"
done; done
timeout 1800 $PX a1463.py > a1463_run.txt 2>&1; echo "rc=$? a1463"
echo done
