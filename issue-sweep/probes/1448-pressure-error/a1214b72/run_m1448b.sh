#!/bin/bash
H=$HYPERION_WORK; WT=$H/wt-h7-b90; R=$H/h7-stress/r1423
export PATH=$HOME/.pixi/bin:$PATH UW_NO_USAGE_METRICS=1 TMPDIR=$H/cache/tmp
cd $WT; git log -1 --format=%h
T="tests/test_1448_stokes_pressure_error_estimate.py"
run() { timeout 1500 taskset -c 87 pixi run -e dev python -m pytest -p no:cacheprovider -q -rf --tb=no -p no:warnings "$@" 2>&1 | grep -E "^FAILED|passed|failed|error" | cut -c1-200; }
echo "=== baseline"; run --basetemp=$H/cache/h3/pytest/h7-1448m-base $T
for m in no_tangent missing_tangent_estimates reuse_always reuse_any_type mass_never_rebuilt mass_key_topology_only; do
  echo "=== mutant $m"; H7_MUT=$m PYTHONPATH=$R/plug run -p m1448b --basetemp=$H/cache/h3/pytest/h7-1448m-$m $T
done
echo done
