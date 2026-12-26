# #1448 pressure-error estimate: review probes

Serial probes from the review of 14ade2d3 and fb620b8d. Paths use `$HYPERION_WORK`; the runners pin one core with `taskset -c 87` and use the dev pixi environment of a worktree (`WT`). Edit both for your machine.

## Accuracy against a tight solve (`acc1448.py`, `run_acc.sh`, `show_acc.py`)

`./run_acc.sh <config>...` writes `acc_<config>.txt`; `python3 show_acc.py acc_*.txt` prints the table. Results from 14ade2d3 are in `accuracy.jsonl`.

**Geometry and reference.** Unit box, `UnstructuredSimplexBox` cell size 0.1, refinement 1, qdegree 3. Body force (0, -sin(pi x) cos(pi y)), free-slip walls, ksponly. The reference is the default solver at 1e-11, checked against 1e-12 (the `ref_check` rows).

**The true error** is ||p - p_ref|| relative to the reference's dynamic pressure: demeaned where there is a nullspace, depth profile removed (the module's own reference rule). For `hydro` at tolerances 1e-3 and 1e-4 the rule falls back to the total pressure, so read those rows from `hydro_diag.py` instead.

| config | what | contrasts |
|---|---|---|
| cut | jump at x = 0.5, cutting elements | 1e2, 1e4, 1e6 |
| edge | the same jump on a `regular=True` mesh, along element edges | 1e2, 1e4, 1e6 |
| smooth | eta = exp(y log c) | 1e2, 1e4 |
| incl | disc r < 0.2 at (0.5, 0.5) | 1e3 |
| free | open top (no Top condition, no nullspace) | 1e2, 1e4 |
| dgp | discontinuous P1 pressure (P2/P1disc) | 1e2, 1e4 |
| penalty | `stokes.penalty = 10` | 1e4 |
| compr | constraint div u + p/100 | 1e2, 1e4 |
| hydro | body force -1e3 + the above (large hydrostatic part) | 1e2, 1e4 |
| cost | timing of the estimate against a warm solve, 2-D and 3-D | |

Tolerances 1e-3 to 1e-7 for each.

**The `lumped` column** is z_i = r_i (M_eta 1)_i / (M_1 1)_i^2. The constant is removed where there is a nullspace, and the column uses the same reference as the true error. (M_1 1)_i and (M_eta 1)_i are the assembled pressure mass matrices, unweighted and viscosity-weighted, applied to a vector of ones: the row sums, that is ∫ phi_i and ∫ eta phi_i at the solver's quadrature. The probe takes the matrices from the branch's `_PressureErrorMasses` (`pressure_error._assembled_mass`), so it needs a head that has them (14ade2d3 or fb620b8d). A prototype without solver objects computes the same two vectors directly as integrals of the pressure basis functions.

## On/off side effects (`p1448.py`, `cmp1448.py`, `run1448.sh`; `p1448b.py`, `run1448b.sh`)

`./run1448.sh <case>...` runs each case with the check on and off, in separate processes, and compares. The comparison covers sha of velocity and pressure, counts, reasons, solve_report, solver names, the transcript (timings stripped), PETSc option count, mesh variables and RSS. The cases are linear, nonlinear, ve, rotated, adjoint, two, levels, deform, deform2, adapt, delete and many.

`p1448b.py` (fb620b8d) covers:
- `numbering`: names after rebuilds and a deform, uniqueness of the private numbers;
- `raise`: an injected failure while building;
- `pstate`: the solver's pressure untouched;
- `key`: the estimate against a fresh solver after a mesh move.

## Diagnostics

- `dgp_diag.py`: r_p stalls while r_u falls (discontinuous P1).
- `hydro_diag.py`: the hydrostatic case's own norms.
- `models1448.py`: transverse isotropic, viscoplastic and multi-material models.
- `warnloop.py`: warning count over a 6-step loop.
- `t1448*.sh`: the branch tests and the mutants.
