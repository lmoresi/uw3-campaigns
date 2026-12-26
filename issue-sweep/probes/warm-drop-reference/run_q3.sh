#!/bin/bash
H=$HYPERION_WORK; WT=$H/wt-h7-b90
export PATH=$HOME/.pixi/bin:$PATH UW_NO_USAGE_METRICS=1 TMPDIR=$H/cache/tmp
cd $WT && git checkout -q --detach cda59426 && git log -1 --format=%h
touch src/underworld3/cython/*.pyx src/underworld3/function/*.pyx src/underworld3/*.pyx
taskset -c 87 pixi run -e dev build > $H/h7-stress/r1423/q3_build.log 2>&1; echo "build rc=$?"
cd $H/h7-stress/r1423
for a in "" cap; do timeout 1800 taskset -c 87 pixi run --manifest-path $WT/pixi.toml -e dev python q3.py $a > q3_${a:-uncap}.txt 2>&1; echo "rc=$? $a"; done
