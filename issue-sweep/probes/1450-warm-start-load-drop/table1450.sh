#!/bin/bash
# #1450 four-rule table. Patches the INSTALLED rotated_bc.py for rules C/Cp (probe
# only), runs every case, then restores the installed file from the source and cmp's.
H=$HYPERION_WORK; WT=$H/wt-h7-b90; R=$H/h7-stress/r1450
export PATH=$HOME/.pixi/bin:$PATH UW_NO_USAGE_METRICS=1 TMPDIR=$H/cache/tmp
I=$WT/.pixi/envs/dev/lib/python3.12/site-packages/underworld3/utilities/rotated_bc.py
SRC=$WT/src/underworld3/utilities/rotated_bc.py
cd $WT; git branch --show-current; git log -1 --format=%h; git status --short
cmp $I $SRC && echo "installed rotated_bc == source"
sed -i 's/ref = max(r0, fnorm_rest) if fnorm_rest is not None else r0/ref = ((min(r0, fnorm_rest) if getattr(solver, "_probe_rule", None) == "C" else fnorm_rest if getattr(solver, "_probe_rule", None) == "Cp" else max(r0, fnorm_rest)) if fnorm_rest is not None else r0)  # H7 PROBE/' $I
echo "probe lines: $(grep -c 'H7 PROBE' $I)"
py() { timeout 1500 taskset -c 87 pixi run -e dev python $R/rules1450.py "$@" 2>&1 | grep -E "^ROW|^uw3|Error|error" | cut -c1-400; }
PART=${1:-all}
if [ "$PART" = annulus ] || [ "$PART" = all ]; then
for route in standard rotated; do
  for d in 10 100; do echo "=== drop $route n1 $d"; py drop $route n1 $d; done
  for d in 1.5 2 3 5 10 reverse; do echo "=== drop $route n3 $d"; py drop $route n3 $d; done
  for d in 1.5 2 3 5 reverse; do echo "=== drop $route yield $d 0.04"; py drop $route yield $d 0.04; done
  for rh in n1 n3; do echo "=== steps $route $rh"; py steps $route $rh; done
  echo "=== steps $route yield 0.04"; py steps $route yield 0.04
done
fi
if [ "$PART" = box ] || [ "$PART" = all ]; then
echo "=== convect 12 0.2"; py convect 12 0.2
for a in "0.02 1e-3 50" "0.03 1e-2 50" "0.05 1e-2 50"; do echo "=== hyield $a"; py hyield $a; done
fi
cp $SRC $I && cmp $I $SRC && echo "installed rotated_bc restored == source"
echo done
