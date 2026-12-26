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
mut M1_no_rest_scale "    if atol_user is None and not zero_init_guess and (fnorm_rest is None or datum_active):" "    if False:"
cp rotated_bc.orig.py $F
cd $WT && git show 4dc9cd52:src/underworld3/utilities/rotated_bc.py | cmp - $F && echo RESTORED
