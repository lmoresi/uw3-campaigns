#!/bin/bash
H=$HYPERION_WORK; WT=$H/wt-h7-b90
export PATH=$HOME/.pixi/bin:$PATH UW_NO_USAGE_METRICS=1 TMPDIR=$H/cache/tmp
SP=$WT/.pixi/envs/dev/lib/python3.12/site-packages/underworld3; F=$SP/utilities/pressure_error.py
cd $H/h7-stress/r1423
cd $WT
run() { echo "=== $1"; taskset -c 87 pixi run -e dev python -m pytest -p no:cacheprovider --basetemp=$H/cache/h3/pytest/h7-1448-$1 -q --tb=line -p no:warnings tests/test_1448_stokes_pressure_error_estimate.py 2>&1 | grep -E "^/|passed|failed" | sed 's|^/[^ ]*/tests/||' | cut -c1-220; }
run base
cp $F $H/h7-stress/r1423/pe.orig.py
fm() { cp $H/h7-stress/r1423/pe.orig.py $F; python3 - "$F" "$2" "$3" <<'PY'
import sys; p,o,n=sys.argv[1:]; s=open(p).read(); assert s.count(o)==1,(o,s.count(o)); open(p,'w').write(s.replace(o,n))
PY
run $1; }
fm E2_no_demean '        error -= _global_sum(error.sum()) / count' '        pass'
fm E5_no_refresh '        self._refresh_viscosity()
' '
'
cp $H/h7-stress/r1423/pe.orig.py $F; git show fb620b8d:src/underworld3/utilities/pressure_error.py | cmp - $F && echo RESTORED
