#!/bin/bash
H=$HYPERION_WORK; WT=$H/wt-h7-b90; R=$H/h7-stress/r1423
export PATH=$HOME/.pixi/bin:$PATH UW_NO_USAGE_METRICS=1 TMPDIR=$H/cache/tmp
cd $WT; git log -1 --format=%h
taskset -c 87 pixi run -e dev python -c "import underworld3; print('uw3:', underworld3.__file__)"
T1="tests/test_07*.py tests/test_0033_adjoint_gradients_in_a_units_model.py tests/test_0034_transcript_adjoint_in_a_units_model.py tests/test_0012_snapshot_units_coords.py tests/test_0620_mesh_units_interface.py tests/test_0622_coordinate_units_label.py tests/test_0734_source_term_quantities.py"
T2=$(ls tests/ | grep -iE "^test_.*(quantit|unit|express|nondim)" | grep -v "^test_07" | grep -vE "^test_00(12|33|34)_|^test_062[02]_" | sed 's|^|tests/|' | tr '\n' ' ')
run() { timeout 3000 taskset -c 87 pixi run -e dev python -m pytest -p no:cacheprovider -q -rf --tb=no -p no:warnings "$@" 2>&1 | grep -E "^FAILED|passed|failed|error" | cut -c1-200; echo "rc=${PIPESTATUS[0]}"; }
echo "=== form 1 (scalar only), set 2"; PYTHONPATH=$R/plug run -p h7lazy --basetemp=$H/cache/h3/pytest/h7-1463-l1b $T2
echo "=== form 3, set 2, named"; PYTHONPATH=$R/plug run -p h7lazy3 --basetemp=$H/cache/h3/pytest/h7-1463-l3b $T2
echo "=== form 3, set 1, named"; PYTHONPATH=$R/plug run -p h7lazy3 --basetemp=$H/cache/h3/pytest/h7-1463-l3a $T1
echo done
