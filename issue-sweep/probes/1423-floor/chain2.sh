#!/bin/bash
H=$HYPERION_WORK
WT=$H/wt-h7-b90
F=$WT/.pixi/envs/dev/lib/python3.12/site-packages/underworld3/utilities/rotated_bc.py
cd $H/h7-stress/r1423
export PATH=$HOME/.pixi/bin:$PATH UW_NO_USAGE_METRICS=1 TMPDIR=$H/cache/tmp
# M1 mutant on the VE load-drop probe
cp rotated_bc.orig.py $F
python3 - "$F" <<'PY'
import sys
p = sys.argv[1]; s = open(p).read()
old = "    if atol_user is None and not zero_init_guess and (fnorm_rest is None or datum_active):"
assert s.count(old) == 1
open(p, 'w').write(s.replace(old, "    if False:"))
PY
./run_probe.sh $WT m1 vedrop
cp rotated_bc.orig.py $F
git -C $WT show 4dc9cd52:src/underworld3/utilities/rotated_bc.py | cmp - $F && echo RESTORED
# slip benchmark: branch and dev, iterative default tolerance at scales 1, 1e-6, 1e-10; LU 1e-8 reference
for tag in br dev; do
  [ $tag = br ] && W=$WT || W=$H/wt-h6-dev72128
  for sc in 1 1e-6 1e-10; do
    timeout 1800 taskset -c 87 pixi run --manifest-path $W/pixi.toml -e dev python r1423_slip.py 1 1 0.05 $sc default 0 >> slip_$tag.jsonl 2>> slip_$tag.err
    echo "rc=$? slip $tag $sc"
  done
  timeout 1800 taskset -c 87 pixi run --manifest-path $W/pixi.toml -e dev python r1423_slip.py 1 1 0.05 1 1e-8 1 >> slip_$tag.jsonl 2>> slip_$tag.err
  echo "rc=$? slip $tag LU"
done
