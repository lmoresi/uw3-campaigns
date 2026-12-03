# C2's near-surface refusals: which split tops place, before and after the overlay

C2 and K1 reported "the ribbon's cavity reached the domain wall" for split tops at
25-60 km on the slab workbench (B30, `-uw_spacing 0.005859375`), and H1 reported
a 24 km top refused at `-uw_spacing 0` (10 km rungs, Q10s). This repeats the
workbench's placement on its own mesh and call, serial, on plain development
557e0c52 (before) and on the placement-series overlay, head cba81270 (after,
`patches/c2-overlay-557e0c52/`).

`near_surface_top_sweep.py` builds the workbench's focused annulus (drivers
copied at 1b6e733 into `drivers-1b6e733/`: cell 0.5, refinement 4, a 10 km box
750 km either side of a centre 150 km behind the trench, above 700 km, growth
0.3; 99328 cells). For each top it places a straight fault from the split top
dipping `uw_dip` to 400 km at the rung spacing S with
`FaultNetwork(...).build(realisation="split", mesher="ladder", seams="gather")`,
trying the driver's four attempts (margin_rings, clearance, width) = (1, 0.7, W),
(1, 0.7, 1.25 W), (2, 0.7, W), (1, 0.7, 1.5 W), W = 2 S. Tops 20 to 65 km in
2.5 km steps; dips 20, 30, 45 degrees; S = 16.992 km (B30's spacing) and 10 km.

    ./run_sweep.sh before     # from the sweep worktree, built at the arm's commit
    ./run_sweep.sh after

## Results (`logs/{before,after}_dip*_sp*.log`)

114 tops per arm.

| dip | S (km) | before: refused after all four attempts | before: placed on a retry | after |
|---|---|---|---|---|
| 20 | 16.99 | 32.5-50 (8) | 22.5, 25 (1); 27.5 (2); 30 (3) | all placed; 22.5, 25 on attempt 1 |
| 20 | 10 | 20-32.5 (6) | - | all on attempt 0 |
| 30 | 16.99 | 32.5-52.5 (9) | 25 (1); 27.5, 30 (2) | all placed; 25 on attempt 1 |
| 30 | 10 | 20-32.5 (6) | - | all on attempt 0 |
| 45 | 16.99 | 37.5-52.5 (7) | 25 (1); 27.5-35 (2) | all placed; 25 on attempt 1 |
| 45 | 10 | 22.5-32.5 (5) | 20 (2) | all on attempt 0 |

Before: 41 of 114 tops refused, every refusal "the ribbon's cavity reached the
domain wall". After: none refused.

After, four first attempts are refused by row 111's gap rule (a band's skin
less than 0.3 wall cells from the wall), each naming the gap, and the widened
second attempt places them:

| dip | S (km) | top (km) | gap on attempt 0 (wall cells) |
|---|---|---|---|
| 20 | 16.99 | 22.5 | 0.05 |
| 20 | 16.99 | 25 | 0.30 (just under the floor) |
| 30 | 16.99 | 25 | 0.17 |
| 45 | 16.99 | 25 | 0.09 |

The wall cells there are 0.0034 model units (9.9 km). No top in 25-60 km stays
refused under the driver's retries; the 25 km top at S = 16.99 km lands under
0.3 cells on the first attempt at every dip.

## Side observation

`after_dip20_sp0.log` carries five `fault_mg` warnings that the fault could not
be carried onto add-on level 0 of 1 and stays welded there (four "snapping
inverted N cells; snap_frac=0.1 is too large", one "the label meets itself at a
junction"). stderr is not interleaved with the RES lines, so which tops they
belong to is not recorded. Placement itself succeeded for every top.

Underworld development team with AI support from Claude Code
