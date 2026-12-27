#!/bin/bash
# usage: plain1463.sh <tag> <committed-test-copy>   build the worktree as it stands, run the test files
H=$HYPERION_WORK; WT=$H/wt-h7-b90; TAG=$1; CT=$2
export PATH=$HOME/.pixi/bin:$PATH UW_NO_USAGE_METRICS=1 TMPDIR=$H/cache/tmp
cd $WT; git branch --show-current; git log -1 --format=%h; git status --short
touch src/underworld3/cython/*.pyx src/underworld3/function/*.pyx src/underworld3/*.pyx 2>/dev/null
taskset -c 87 pixi run -e dev build > $H/h7-stress/r1423/build_$TAG.log 2>&1; echo build rc=$?
taskset -c 87 pixi run -e dev python -c "import underworld3; print('uw3:', underworld3.__file__)" 2>&1 | grep uw3 | sed 's#/mnt/[^ ]*hyperion-work#$HYPERION_WORK#'
run() { timeout 3000 taskset -c 87 pixi run -e dev python -m pytest -p no:cacheprovider -q -rf --tb=line -p no:warnings "$@" 2>&1 | grep -E "^FAILED|^/|passed|failed|error" | sed 's|^/[^ ]*/tests/||' | cut -c1-260; }
if [ -n "$CT" ]; then cp $CT tests/_committed_1463_copy_test.py
  echo "=== the committed file (473b253b), $TAG"; run --basetemp=$H/cache/h3/pytest/h7-1463-c-$TAG tests/_committed_1463_copy_test.py
  rm tests/_committed_1463_copy_test.py; fi
echo "=== plain-number tests, $TAG"; run --basetemp=$H/cache/h3/pytest/h7-1463-p-$TAG tests/test_1463_named_chain_follows_reassignment.py -k "plain or number or a_solve_reads"
echo done
