#!/bin/bash
H=$HYPERION_WORK; WT=$H/wt-h7-b90
export PATH=$HOME/.pixi/bin:$PATH UW_NO_USAGE_METRICS=1 TMPDIR=$H/cache/tmp
cd $H/h7-stress/r1423
for a in "$@"; do set -- $a; timeout 1200 taskset -c 87 pixi run --manifest-path $WT/pixi.toml -e dev python p1448b.py $1 $2 > p1448b_$1_$2.txt 2>&1; echo "rc=$? $a"; grep RESULT p1448b_$1_$2.txt | cut -c1-1500; grep -m2 -E "^[A-Za-z]*Error" p1448b_$1_$2.txt; done
