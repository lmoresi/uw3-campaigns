#!/bin/bash
H=$HYPERION_WORK; WT=$H/wt-h7-b90; R=$H/h7-stress/r1423
export PATH=$HOME/.pixi/bin:$PATH UW_NO_USAGE_METRICS=1 TMPDIR=$H/cache/tmp
cd $WT; git log -1 --format=%h
taskset -c 87 pixi run -e dev python -c "import underworld3; print('uw3:', underworld3.__file__)"
T1="tests/test_07*.py tests/test_0033_adjoint_gradients_in_a_units_model.py tests/test_0034_transcript_adjoint_in_a_units_model.py tests/test_0012_snapshot_units_coords.py tests/test_0620_mesh_units_interface.py tests/test_0622_coordinate_units_label.py tests/test_0734_source_term_quantities.py"
T2=$(ls tests/test_0005_* tests/test_0104_* tests/test_0106_* tests/test_011[467]_* tests/test_0503_* tests/test_0565_* tests/test_08[0-5]*.py tests/test_1007_* tests/test_1011_* tests/test_1056_* tests/test_1059_* tests/test_1064_* tests/test_1070_* tests/test_1089_* tests/test_1162_* tests/test_1347_* tests/test_1351_* tests/test_1402_* | tr '\n' ' ')
run() { timeout 3500 taskset -c 87 pixi run -e dev python -m pytest -p no:cacheprovider -q --tb=line -p no:warnings "$@" 2>&1 | grep -E "^/|passed|failed|error" | sed 's|^/[^ ]*/tests/||' | cut -c1-220; }
echo "=== wider fix emulated, set 1"; PYTHONPATH=$R/plug run -p h7lazy2 --basetemp=$H/cache/h3/pytest/h7-1463-l2a $T1
echo "=== baseline, set 2"; run --basetemp=$H/cache/h3/pytest/h7-1463-b2 $T2
echo "=== wider fix emulated, set 2"; PYTHONPATH=$R/plug run -p h7lazy2 --basetemp=$H/cache/h3/pytest/h7-1463-l2b $T2
echo done
