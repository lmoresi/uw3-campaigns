#!/bin/bash
H=$HYPERION_WORK; WT=$H/wt-h7-b90
export PATH=$HOME/.pixi/bin:$PATH UW_NO_USAGE_METRICS=1 TMPDIR=$H/cache/tmp
cd $WT; git branch --show-current; git log -1 --format=%h; git status --short
taskset -c 87 pixi run -e dev python -c "import underworld3; print('uw3:', underworld3.__file__)"
run() { timeout 3000 taskset -c 87 pixi run -e dev python -m pytest -p no:cacheprovider -q -rf --tb=line -p no:warnings "$@" 2>&1 | grep -E "^FAILED|^/|passed|failed|error" | sed 's|^/[^ ]*/tests/||' | cut -c1-220; }
echo "=== new tests, branch"; run --basetemp=$H/cache/h3/pytest/h7-1463-fix-new tests/test_1463_named_chain_follows_reassignment.py
T1="tests/test_07*.py tests/test_0033_adjoint_gradients_in_a_units_model.py tests/test_0034_transcript_adjoint_in_a_units_model.py tests/test_0012_snapshot_units_coords.py tests/test_0620_mesh_units_interface.py tests/test_0622_coordinate_units_label.py tests/test_0734_source_term_quantities.py"
T2=$(ls tests/ | grep -iE "^test_.*(quantit|unit|express|nondim)" | grep -v "^test_07" | grep -vE "^test_00(12|33|34)_|^test_062[02]_|^test_1463_" | sed 's|^|tests/|' | tr '\n' ' ')
echo "=== set 1, branch"; run --basetemp=$H/cache/h3/pytest/h7-1463-fix-s1 $T1
echo "=== set 2, branch ($(echo $T2 | wc -w) files)"; run --basetemp=$H/cache/h3/pytest/h7-1463-fix-s2 $T2
echo "=== elastic and solid-law files, branch"; run --basetemp=$H/cache/h3/pytest/h7-1463-fix-el tests/test_140*.py tests/test_141*.py
echo done
