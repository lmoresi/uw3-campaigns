#!/bin/bash
H=$HYPERION_WORK; WT=$H/wt-h7-b90; R=$H/h7-stress/r1450; TAG=${1:-base}
export PATH=$HOME/.pixi/bin:$PATH UW_NO_USAGE_METRICS=1 TMPDIR=$H/cache/tmp
cd $WT; git branch --show-current; git log -1 --format=%h; git status --short
py() { timeout 1500 taskset -c 87 pixi run -e dev python "$@" 2>&1 | grep -vE "WARN the lock|^$"; }
echo "=== new test, $TAG"
timeout 1500 taskset -c 87 pixi run -e dev python -m pytest -p no:cacheprovider -q -rf --tb=line -p no:warnings --basetemp=$H/cache/h3/pytest/h7-1450-$TAG tests/test_1450_a_warm_start_worse_than_zero_starts_from_zero.py 2>&1 | grep -E "^FAILED|^/|passed|failed|error|Error" | sed 's|^/[^ ]*/tests/||' | cut -c1-240
for route in standard rotated; do
  for n in 1 3; do echo "=== drop $route n=$n d=10"; py $R/b1450.py drop $route $n 10; done
  echo "=== steps $route"; py $R/b1450.py steps $route
  echo "=== cost $route"; py $R/b1450.py cost $route
done
echo "=== ve"; py $R/b1450.py ve
echo done
