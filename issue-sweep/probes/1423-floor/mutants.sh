#!/bin/bash
H=$HYPERION_WORK
WT=$H/wt-h7-b90
F=$WT/.pixi/envs/dev/lib/python3.12/site-packages/underworld3/utilities/rotated_bc.py
cd $H/h7-stress/r1423
cp $F rotated_bc.orig.py
mut() {  # name, python replacement (old, new)
  cp rotated_bc.orig.py $F
  python3 - "$F" "$2" "$3" <<'PY'
import sys
p, old, new = sys.argv[1:]
s = open(p).read()
assert s.count(old) == 1, (old, s.count(old))
open(p, 'w').write(s.replace(old, new))
PY
  echo "=== mutant $1"
  ./run_tests.sh $WT mut$1 --tb=line -p no:warnings tests/test_1423_rotated_load_scaled_floor.py | grep -E "^/|passed|failed" | grep -v __init__ | cut -c1-240
}
mut M1_no_rest_scale "        s_rest = rest_scale()
" "        s_rest = None
"
mut M2_ignore_rtol "floor_c = min(_ROTATED_FLOOR_RELATIVE, rtol)" "floor_c = _ROTATED_FLOOR_RELATIVE"
mut M3_ignore_user_atol "    atol_user = atol
" "    atol_user = None
"
mut M4_no_datum_in_S "        if datum_active:
            _impose_normal_constraint(z, Q, Qt, normal_rows, datum_map)
        Fz = rotated_residual(z)
        n = Fz.norm()" "        Fz = rotated_residual(z)
        n = Fz.norm()"
mut M5_floor_c_1e7 "_ROTATED_FLOOR_RELATIVE = 1.0e-9" "_ROTATED_FLOOR_RELATIVE = 1.0e-6"
cp rotated_bc.orig.py $F
cd $WT && git show 4dc9cd52:src/underworld3/utilities/rotated_bc.py | cmp - $F && echo RESTORED
