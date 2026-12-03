#!/bin/bash
# Six serial sweeps (dips 20, 30, 45; spacing 0.005859375 = B30's, 0 = the 10 km focus cell),
# one arm label (before | after) for the log names. Run from the sweep worktree.
ARM=${1:?arm label}
D=$(cd "$(dirname "$0")" && pwd)
for dip in 20 30 45; do for sp in 0.005859375 0; do
  OMP_NUM_THREADS=1 pixi run -e runtime python "$D/near_surface_top_sweep.py" -uw_dip $dip -uw_spacing $sp \
     -uw_top_from 20 -uw_top_to 65 -uw_top_step 2.5 -uw_out "$D/out_${ARM}_dip${dip}_sp${sp}" \
     > "$D/logs/${ARM}_dip${dip}_sp${sp}.log" 2>&1 &
done; done
wait
echo ALL_DONE
