#!/bin/bash
H=$HYPERION_WORK; WT=$H/wt-h7-b90; R=$H/h7-stress/r1423
cd $R
export PATH=$HOME/.pixi/bin:$PATH UW_NO_USAGE_METRICS=1 TMPDIR=$H/cache/tmp
PX="taskset -c 87 pixi run --manifest-path $WT/pixi.toml -e dev python"
O=n0bdf
for c in visc visc_q buoy ve_dt; do H7_FIX=2 H7_PLUG=h7chain timeout 600 $PX r1463.py $c units > $O/r1463_${c}_units_chain.txt 2>&1; echo "rc=$? r $c chain"; done
for r in standard rotated; do H7_PLUG=h7chain timeout 600 $PX j1463.py $r units > $O/j1463_${r}_units_chain.txt 2>&1; echo "rc=$? j $r chain"; done
H7_PLUG=h7chain timeout 900 $PX tj1463.py visc units > $O/tj1463_visc_units_chain.txt 2>&1; echo "rc=$? tj chain"
cd $WT
T1="tests/test_07*.py tests/test_0033_adjoint_gradients_in_a_units_model.py tests/test_0034_transcript_adjoint_in_a_units_model.py tests/test_0012_snapshot_units_coords.py tests/test_0620_mesh_units_interface.py tests/test_0622_coordinate_units_label.py tests/test_0734_source_term_quantities.py"
T2=$(ls tests/ | grep -iE "^test_.*(quantit|unit|express|nondim)" | grep -v "^test_07" | grep -vE "^test_00(12|33|34)_|^test_062[02]_" | sed 's|^|tests/|' | tr '\n' ' ')
run() { timeout 3000 taskset -c 87 pixi run -e dev python -m pytest -p no:cacheprovider -q -rf --tb=no -p no:warnings "$@" 2>&1 | grep -E "^FAILED|passed|failed|error" | cut -c1-200; }
echo "=== baseline set 1"; run --basetemp=$H/cache/h3/pytest/h7-0bdf-b1 $T1
echo "=== chain set 1"; PYTHONPATH=$R/plug run -p h7chain --basetemp=$H/cache/h3/pytest/h7-0bdf-c1 $T1
echo "=== baseline set 2"; run --basetemp=$H/cache/h3/pytest/h7-0bdf-b2 $T2
echo "=== chain set 2"; PYTHONPATH=$R/plug run -p h7chain --basetemp=$H/cache/h3/pytest/h7-0bdf-c2 $T2
echo done
