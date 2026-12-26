# Rotated free-slip annulus: the velocity sub-solve cap

Raised during #1461: on the rotated annulus (stiff lid 1e3, rotated free-slip top,
no-slip bottom, default tolerance) the velocity sub-solve stopped at its 200 cap 3
times per cold solve. `rot_cap.py` rewrites the rotated route's option table in its
own process (the library is not edited) so the cap reads a per-solver value, prints
every sub-solve's converged_reason, and compares loose solves against tolerance 1e-10
with a cap of 5000. `parse.py LOG` counts applications, iterations and cap hits.

Logs: `dev_*` ran development's rotated route (the GAMG fallback); `pr1457_*` ran the
build of the rotated automatic-multigrid branch. `c<cellSize>_r<refinement>`.

| mesh | velocity block | cap hits | most its per application | velocity error |
|---|---|---|---|---|
| cellSize 0.04, unrefined, cap 200 / 1000 | GAMG | 3 / 0 | 200 / 217 | 4.011e-4 / 4.011e-4 |
| cellSize 0.08, refinement 1, cap 200 / 1000 | GAMG | 13 / 0 | 200 / 272 | 3.442e-4 / 3.439e-4 |
| cellSize 0.08, refinement 1 | multigrid | 0 | 15 | 4.2e-5 |
| cellSize 0.16, refinement 2 | GAMG | 4 | 200 | 3.3e-4 |
| cellSize 0.16, refinement 2 | multigrid | 0 | 17 | 5.8e-5 |

The capped solves were a few per cent short of their tolerance and change neither the
velocity nor the pressure error measurably. Multigrid never reaches the cap and leaves
6 to 8 times less velocity error than GAMG at the same tolerance; the pressure error
is about 2e-3 either way.
