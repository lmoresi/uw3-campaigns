#!/bin/bash
H=$HYPERION_WORK; WT=$H/wt-h7-b90; R=$H/h7-stress/r1450
export PATH=$HOME/.pixi/bin:$PATH UW_NO_USAGE_METRICS=1 TMPDIR=$H/cache/tmp
cd $WT; git branch --show-current; git log -1 --format=%h; git status --short
taskset -c 87 pixi run -e dev python -c "import underworld3; print('uw3:', underworld3.__file__)"
echo "=== fixed test_1450"
taskset -c 87 pixi run -e dev python -m pytest -p no:cacheprovider -q -rf --tb=line -p no:warnings --basetemp=$H/cache/h3/pytest/h7-1450-fix tests/test_1450_a_warm_start_worse_than_zero_starts_from_zero.py 2>&1 | grep -E "^FAILED|passed|failed|error"
echo "=== mutant: the drop test with the old warm start (expect the error bound to fail)"
taskset -c 87 pixi run -e dev python -m pytest -p no:cacheprovider -q -s -rf --tb=line -p no:warnings --basetemp=$H/cache/h3/pytest/h7-1450-mut $R/mut1450_warm.py -k "load_drop" 2>&1 | grep -E "MUTANT|^FAILED|passed|failed|error"
