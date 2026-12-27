#!/bin/bash
H=$HYPERION_WORK; WT=$H/wt-h7-b90; R=$H/h7-stress/r1423; LOG=$R/n0bdf/run_chain.log
until grep -q "=== chain set 1" $LOG; do sleep 15; done
pkill -f "run_chain.sh"; sleep 1; pkill -f "h7-0bdf-c1"; sleep 5
echo "stopped chain run after baseline set 1"; sed -n '/=== baseline set 1/,/=== chain set 1/p' $LOG
export PATH=$HOME/.pixi/bin:$PATH UW_NO_USAGE_METRICS=1 TMPDIR=$H/cache/tmp
cd $WT
echo "=== new tests on the unfixed build (0bdf2113 installed)"
timeout 3000 taskset -c 87 pixi run -e dev python -c "import underworld3; print('uw3:', underworld3.__file__)"
timeout 3000 taskset -c 87 pixi run -e dev python -m pytest -p no:cacheprovider -q -rf --tb=line -p no:warnings --basetemp=$H/cache/h3/pytest/h7-1463-new-base tests/test_1463_named_chain_follows_reassignment.py 2>&1 | grep -E "^FAILED|^/|passed|failed|error" | sed 's|^/[^ ]*/tests/||' | cut -c1-230
T2=$(ls tests/ | grep -iE "^test_.*(quantit|unit|express|nondim)" | grep -v "^test_07" | grep -vE "^test_00(12|33|34)_|^test_062[02]_|^test_1463_" | sed 's|^|tests/|' | tr '\n' ' ')
echo "=== baseline set 2 ($(echo $T2 | wc -w) files)"
timeout 3000 taskset -c 87 pixi run -e dev python -m pytest -p no:cacheprovider -q -rf --tb=no -p no:warnings --basetemp=$H/cache/h3/pytest/h7-0bdf-b2 $T2 2>&1 | grep -E "^FAILED|passed|failed|error" | cut -c1-200
echo done
