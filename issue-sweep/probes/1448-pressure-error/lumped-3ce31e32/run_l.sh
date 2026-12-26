#!/bin/bash
# #1448 lumped head: gradient attack, then the on/off suite (snapshot read last, it needs both files).
H=$HYPERION_WORK; WT=$H/wt-h7-b90
export PATH=$HOME/.pixi/bin:$PATH UW_NO_USAGE_METRICS=1 TMPDIR=$H/cache/tmp
R=$H/h7-stress/r1423; TD=$H/cache/h7-1448l-transcripts; mkdir -p $TD; cd $R
SP=$WT/.pixi/envs/dev/lib/python3.12/site-packages/underworld3
cmp $WT/src/underworld3/utilities/pressure_error.py $SP/utilities/pressure_error.py && echo "installed pressure_error.py matches head"
timeout 1800 taskset -c 87 pixi run --manifest-path $WT/pixi.toml -e dev python p1448c.py > p1448c.txt 2>&1; echo "rc=$? p1448c"
for c in linear nonlinear ve rotated adjoint two levels deform deform2 adapt delete many snap snapw difficulty snapr; do
  for m in on off; do
    timeout 1200 taskset -c 87 pixi run --manifest-path $WT/pixi.toml -e dev python p1448.py $c $m $TD > l1448_${c}_$m.txt 2>&1; echo "rc=$? $c $m"
  done
done
