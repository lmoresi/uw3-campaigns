#!/bin/bash
H=$HYPERION_WORK; WT=$H/wt-h7-b90; TAG=$1
export PATH=$HOME/.pixi/bin:$PATH UW_NO_USAGE_METRICS=1 TMPDIR=$H/cache/tmp
cd $WT; git branch --show-current; git log -1 --format=%h; git status --short
taskset -c 87 pixi run -e dev python -c "import underworld3; print('uw3:', underworld3.__file__)"
run() { timeout 3000 taskset -c 87 pixi run -e dev python -m pytest -p no:cacheprovider -q -rf --tb=line -p no:warnings "$@" 2>&1 | grep -E "^FAILED|^ERROR|passed|failed|error" | sed 's|^/[^ ]*/tests/||' | cut -c1-220; }
S1="tests/test_1450_a_warm_start_worse_than_zero_starts_from_zero.py tests/test_0028_convergence_reference.py tests/test_0201_solver_has_solution_warmstart.py tests/test_0883_rotated_datum_lift_reference.py tests/test_1014_*.py tests/test_1068_picard_warmup_is_a_frozen_tangent_step.py tests/test_1131_*.py tests/test_1157_rotated_warm_resolve_at_roundoff.py tests/test_1423_rotated_load_scaled_floor.py tests/test_1450_poisson_vector_projection.py tests/test_1451_rotated_freeslip_auto_fmg.py"
S1=$(for f in $S1; do [ -e $f ] && echo $f; done | tr "\n" " ")
S2=$(ls tests/ | grep -iE "^test_.*rotated" | grep -vE "^test_(0883|1131|1157|1423|1451)_" | sed 's|^|tests/|' | tr '\n' ' ')
echo "=== named set, $TAG"; run --basetemp=$H/cache/h3/pytest/h7-1450-$TAG-s1 $S1
echo "=== other rotated files, $TAG ($(echo $S2 | wc -w) files)"; run --basetemp=$H/cache/h3/pytest/h7-1450-$TAG-s2 $S2
echo "=== elastic and solid-law files, $TAG"; run --basetemp=$H/cache/h3/pytest/h7-1450-$TAG-el tests/test_140*.py tests/test_141*.py
echo done
