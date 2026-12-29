#!/bin/bash
# #1450 loss search: is there a case where starting from zero costs more than the warm start?
H=$HYPERION_WORK; WT=$H/wt-h7-b90; R=$H/h7-stress/r1450
export PATH=$HOME/.pixi/bin:$PATH UW_NO_USAGE_METRICS=1 TMPDIR=$H/cache/tmp
cd $WT; git branch --show-current; git log -1 --format=%h; git status --short
py() { timeout 1200 taskset -c 87 pixi run -e dev python $R/b1450.py "$@" 2>&1 | grep -E "^ROW|^uw3|Error|error" | cut -c1-300; }
echo "=== calibrate"; CAL=$(py calibrate); echo "$CAL"
export TAU_Y=$(echo "$CAL" | grep '^ROW' | sed 's/.*"q50": \([0-9.e+-]*\).*/\1/'); echo "TAU_Y=$TAU_Y"
for route in standard rotated; do
  for rheo in n3 yield; do
    for d in 1.5 2 3 5; do echo "=== $route $rheo drop $d"; py loss $route $rheo drop $d; done
    echo "=== $route $rheo reverse"; py loss $route $rheo reverse
    echo "=== $route $rheo steps"; py loss $route $rheo steps
  done
done
echo done
