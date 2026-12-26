#!/bin/bash
# usage: run_probe.sh <worktree> <tag> <case>
H=$HYPERION_WORK
WT=$1; TAG=$2; C=$3
export PATH=$HOME/.pixi/bin:$PATH UW_NO_USAGE_METRICS=1 TMPDIR=$H/cache/tmp
cd $H/h7-stress/r1423
echo "head $(git -C $WT log -1 --format=%h)"
rm -f out_${TAG}_${C}.jsonl
timeout 3000 taskset -c 87 pixi run --manifest-path $WT/pixi.toml -e dev python probe_1423.py $C out_${TAG}_${C}.jsonl > log_${TAG}_${C}.txt 2>&1
echo "rc=$? $TAG $C"
