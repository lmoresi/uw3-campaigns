#!/bin/bash
H=$HYPERION_WORK; WT=$H/wt-h7-b90; R=$H/h7-stress/r1423
export PATH=$HOME/.pixi/bin:$PATH UW_NO_USAGE_METRICS=1 TMPDIR=$H/cache/tmp
cd $WT; git log -1 --format=%h
taskset -c 87 pixi run -e dev python -c "import underworld3; print('uw3:', underworld3.__file__)"
T="tests/test_07*.py tests/test_0033_adjoint_gradients_in_a_units_model.py tests/test_0034_transcript_adjoint_in_a_units_model.py tests/test_0012_snapshot_units_coords.py tests/test_0620_mesh_units_interface.py tests/test_0622_coordinate_units_label.py tests/test_0734_source_term_quantities.py"
echo "=== baseline"; timeout 3000 taskset -c 87 pixi run -e dev python -m pytest -p no:cacheprovider -q --tb=line -p no:warnings --basetemp=$H/cache/h3/pytest/h7-1463-base $T 2>&1 | grep -E "^/|passed|failed|error" | sed 's|^/[^ ]*/tests/||' | cut -c1-220
echo "=== lazy fix emulated"; PYTHONPATH=$R/plug timeout 3000 taskset -c 87 pixi run -e dev python -m pytest -p no:cacheprovider -p h7lazy -q --tb=line -p no:warnings --basetemp=$H/cache/h3/pytest/h7-1463-lazy $T 2>&1 | grep -E "^/|passed|failed|error" | sed 's|^/[^ ]*/tests/||' | cut -c1-220
