#!/bin/bash
H=$HYPERION_WORK; WT=$H/wt-h7-b90
export PATH=$HOME/.pixi/bin:$PATH UW_NO_USAGE_METRICS=1 TMPDIR=$H/cache/tmp
cd $H/h7-stress/r1423
for c in "$@"; do timeout 1800 taskset -c 87 pixi run --manifest-path $WT/pixi.toml -e dev python probe_1443.py $c > p1443_$c.txt 2>&1; echo "rc=$? $c"; grep -E '^\{|Error|error' p1443_$c.txt | cut -c1-400; done
