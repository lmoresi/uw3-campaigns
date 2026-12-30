#!/bin/bash
# snapshot (same_layout=True) path: ctor, and the permuted mesh loaded under the registered name
H=$HYPERION_WORK; R=$H/h7-stress/r1477
for d in branch base v320; do
  D=$R/$d
  echo "== snap $d ctor"; $R/runpk.sh snap $D ctor
  P=$D/s2box_perm.msh; [ -f $P ] || P=$R/base/s2box_perm.msh
  mv $D/s2box.msh $D/s2box.msh.orig; mv $D/s2box.msh.h5 $D/s2box.msh.h5.orig
  cp $P $D/s2box.msh
  echo "== snap $d perm-under-registered-name"; $R/runpk.sh snap $D $D/s2box.msh
  rm -f $D/s2box.msh.h5; mv $D/s2box.msh.orig $D/s2box.msh; mv $D/s2box.msh.h5.orig $D/s2box.msh.h5
done
