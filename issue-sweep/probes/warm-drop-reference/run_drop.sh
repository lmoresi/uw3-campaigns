#!/bin/bash
H=$HYPERION_WORK
WT=$H/wt-h7-b90
export PATH=$HOME/.pixi/bin:$PATH UW_NO_USAGE_METRICS=1 TMPDIR=$H/cache/tmp
cd $H/h7-stress/r1423
echo "head $(git -C $WT log -1 --format=%h)"
for args in "$@"; do
  set -- $args
  timeout 2400 taskset -c 87 pixi run --manifest-path $WT/pixi.toml -e dev python drop.py $args > drop_${1}_${2}_${3:-0.1}.txt 2>&1
  echo "rc=$? $args"; grep '^{' drop_${1}_${2}_${3:-0.1}.txt
done
