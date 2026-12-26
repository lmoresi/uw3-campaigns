#!/bin/bash
H=$HYPERION_WORK; WT=$H/wt-h7-b90
export PATH=$HOME/.pixi/bin:$PATH UW_NO_USAGE_METRICS=1 TMPDIR=$H/cache/tmp
cd $WT && git checkout -q --detach 8465312f && git log -1 --format='%H' && git status --short | head
touch src/underworld3/cython/*.pyx src/underworld3/function/*.pyx src/underworld3/*.pyx
taskset -c 87 pixi run -e dev build > $H/h7-stress/r1423/delta_build.log 2>&1; echo "build rc=$?"
SP=$WT/.pixi/envs/dev/lib/python3.12/site-packages/underworld3
for f in utilities/rotated_bc.py; do cmp src/underworld3/$f $SP/$f && echo "installed $f matches head"; done
diff -rq src/underworld3 $SP --exclude='*.so' --exclude='*.c' --exclude='*.cpp' --exclude=__pycache__ --exclude='*.pyx' --exclude='*.pxd' 2>&1 | grep -v "^Only in $SP" | head
cd $H/h7-stress/r1423
echo "=== tests at head"; ./run_tests.sh $WT d-head --tb=short -p no:warnings -rA tests/test_1423_rotated_load_scaled_floor.py | grep -E "PASSED|FAILED|ERROR|passed|failed|__file__|site-packages/underworld3/__init__"
./mutants_d.sh
