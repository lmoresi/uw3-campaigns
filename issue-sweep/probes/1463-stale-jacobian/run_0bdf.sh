#!/bin/bash
H=$HYPERION_WORK; WT=$H/wt-h7-b90
cd $H/h7-stress/r1423
export PATH=$HOME/.pixi/bin:$PATH UW_NO_USAGE_METRICS=1 TMPDIR=$H/cache/tmp
PX="taskset -c 87 pixi run --manifest-path $WT/pixi.toml -e dev python"
O=n0bdf
(cd $WT; git log -1 --format=%h)
timeout 200 $PX q1463.py > $O/q1463.txt 2>&1; echo "rc=$? q"
timeout 300 $PX man1463.py > $O/man1463.txt 2>&1; echo "rc=$? man"
for c in visc visc_q buoy buoy_q ve_dt ve_eta yield; do timeout 600 $PX r1463.py $c units > $O/r1463_${c}_units.txt 2>&1; echo "rc=$? r $c units"; done
timeout 600 $PX r1463.py visc nd > $O/r1463_visc_nd.txt 2>&1; echo "rc=$? r visc nd"
for r in standard lu mg rotated; do timeout 600 $PX j1463.py $r units > $O/j1463_${r}_units.txt 2>&1; echo "rc=$? j $r"; done
timeout 900 $PX tj1463.py visc units > $O/tj1463_visc_units.txt 2>&1; echo "rc=$? tj"
cd $WT && timeout 600 taskset -c 87 pixi run -e dev python -m pytest -p no:cacheprovider -q -rf --tb=short -p no:warnings --basetemp=$H/cache/h3/pytest/h7-0bdf-0850 tests/test_0850_units_propagation.py 2>&1 | tail -15 > $H/h7-stress/r1423/$O/test_0850.txt; echo "rc=$? 0850"
cd $H/h7-stress/r1423
for u in units nd; do for o in 1 2; do for md in today norewire; do
  timeout 900 $PX dt1463.py $u $o $md > $O/dt1463_${u}_o${o}_${md}.txt 2>&1; echo "rc=$? dt $u o$o $md"
done; done; done
echo done
