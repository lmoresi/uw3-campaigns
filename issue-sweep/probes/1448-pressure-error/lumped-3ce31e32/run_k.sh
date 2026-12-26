#!/bin/bash
H=$HYPERION_WORK; WT=$H/wt-h7-b90; R=$H/h7-stress/r1423
export PATH=$HOME/.pixi/bin:$PATH UW_NO_USAGE_METRICS=1 TMPDIR=$H/cache/tmp
kr() { cd $R; timeout 1500 taskset -c 87 pixi run --manifest-path $WT/pixi.toml -e dev python k1448.py > k1448_$1.txt 2>&1; echo "rc=$? k $1"; }
bd() { cd $WT && git checkout -q --detach $1 && git log -1 --format=%h; touch src/underworld3/cython/*.pyx src/underworld3/function/*.pyx src/underworld3/*.pyx
  taskset -c 87 pixi run -e dev build > $R/build_k_$1.log 2>&1; echo "build $1 rc=$?"; }
kr 3ce31e32
bd 59970343; kr 59970343
bd 3ce31e32
cmp $WT/src/underworld3/utilities/pressure_error.py $WT/.pixi/envs/dev/lib/python3.12/site-packages/underworld3/utilities/pressure_error.py && echo "back on head"
