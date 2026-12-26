#!/bin/bash
# usage: run1448.sh build | <case>...
H=$HYPERION_WORK; WT=$H/wt-h7-b90
export PATH=$HOME/.pixi/bin:$PATH UW_NO_USAGE_METRICS=1 TMPDIR=$H/cache/tmp
R=$H/h7-stress/r1423; TD=$H/cache/h7-1448-transcripts; mkdir -p $TD
if [ "$1" = build ]; then
  cd $WT && git checkout -q --detach 14ade2d3 && git log -1 --format=%h
  touch src/underworld3/cython/*.pyx src/underworld3/function/*.pyx src/underworld3/*.pyx
  taskset -c 87 pixi run -e dev build > $R/b1448_build.log 2>&1; echo "build rc=$?"
  SP=$WT/.pixi/envs/dev/lib/python3.12/site-packages/underworld3
  cmp src/underworld3/utilities/pressure_error.py $SP/utilities/pressure_error.py && echo "installed pressure_error.py matches head"
  exit
fi
cd $R
for c in "$@"; do for m in on off; do
  timeout 1200 taskset -c 87 pixi run --manifest-path $WT/pixi.toml -e dev python p1448.py $c $m $TD > p1448_${c}_$m.txt 2>&1; echo "rc=$? $c $m"
done; python3 cmp1448.py $c; done
