#!/bin/bash
# #1450 loss search, yielding rheology at yield stresses where the solves converge
# (at the median linear stress, 0.012, no solve converged on either route).
H=$HYPERION_WORK; WT=$H/wt-h7-b90; R=$H/h7-stress/r1450
export PATH=$HOME/.pixi/bin:$PATH UW_NO_USAGE_METRICS=1 TMPDIR=$H/cache/tmp
cd $WT; git branch --show-current; git log -1 --format=%h; git status --short
py() { timeout 900 taskset -c 87 pixi run -e dev python $R/b1450.py "$@" 2>&1 | grep -E "^ROW|^uw3|Error|error" | cut -c1-300; }
for tau in 0.04 0.025; do
  export TAU_Y=$tau
  for route in standard rotated; do
    for d in 1.5 2 3 5; do echo "=== tau $tau $route yield drop $d"; py loss $route yield drop $d; done
    echo "=== tau $tau $route yield reverse"; py loss $route yield reverse
    echo "=== tau $tau $route yield steps"; py loss $route yield steps
  done
done
echo done
