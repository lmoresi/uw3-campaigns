#!/bin/bash
H=$HYPERION_WORK; R=$H/h7-stress/r1477; T=$1
cd $R
$R/runpk.sh write $R/branch > pk_write_branch_$T.log
$R/runpk.sh read $R/branch > pk_read_branch_on_$T.log
$R/runpk.sh read $R/base > pk_read_base_on_$T.log
$R/runpk.sh read $R/v320 s2,s3,q2,h3,ref > pk_read_v320_on_$T.log
for d in branch base v320; do for w in ctor perm; do
  if [ $w = perm ]; then arg=$R/$d/s2box_perm.msh; [ -f $arg ] || arg=$R/base/s2box_perm.msh; else arg=ctor; fi
  echo "== snap $d $w" ; $R/runpk.sh snap $R/$d $arg
done; done > pk_snap_on_$T.log
$R/runpk.sh cost $R/cost_$T > pk_cost_$T.log
echo chain-done
