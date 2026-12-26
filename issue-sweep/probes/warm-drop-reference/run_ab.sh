#!/bin/bash
H=$HYPERION_WORK; WT=$H/wt-h7-b90
export PATH=$HOME/.pixi/bin:$PATH UW_NO_USAGE_METRICS=1 TMPDIR=$H/cache/tmp
cd $H/h7-stress/r1423
for a in "$@"; do set -- $a; timeout 600 taskset -c 87 pixi run --manifest-path $WT/pixi.toml -e dev python ab.py $1 $2 $3 > ab_$1_$2$3.txt 2>&1; echo "rc=$? $a"; done
