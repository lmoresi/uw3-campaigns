# Rotated free slip: automatic geometric FMG against GAMG

`benchmark.py` measures what a rotated free-slip Stokes solve gains or loses when
its velocity block takes the mesh's own refinement levels (geometric FMG) instead
of GAMG. It goes with the underworld3 branch `feature/rotated-freeslip-auto-fmg`;
build that branch before running it. On a build without the branch, the `auto`
arm is GAMG, which serves as a check of the driver.

## Running

Options are given as `-uw_<name> value`:

```bash
python benchmark.py -uw_geom annulus -uw_cell 0.1 -uw_refine 2 \
    -uw_eta 1e4 -uw_contrast jump -uw_deform 1 -uw_arms lu,auto,gamg
mpirun -np 4 python benchmark.py -uw_geom shell -uw_cell 0.3 -uw_refine 1 ...
```

| option | values | meaning |
|---|---|---|
| `geom` | annulus, shell, box2, box3 | domain; all walls take rotated free slip |
| `cell`, `refine` | | coarse cell size and number of refinements (levels = refine + 1) |
| `eta`, `contrast` | number; smooth or jump | viscosity contrast across mid-depth (curved) or mid-width (box) |
| `law`, `tauy` | viscous or vp | viscoplastic adds a yield stress and runs Newton |
| `deform` | 0 or 1 | move the mesh and solve again with the same solvers |
| `tol` | default 1e-8 | solver tolerance; 0 keeps the library default |
| `arms` | gamg, auto, manual, lu | the first is the reference for dv and dp |
| `warm` | 1 or 0 | an untimed solve first, so the JIT compile is not timed; 0 for memory runs |

The arms:

- `gamg` sets `preconditioner="gamg"`;
- `auto` keeps the default, which is the automatic FMG;
- `manual` registers the levels by hand with `custom_mg.set_custom_fmg`;
- `lu` is the rotated direct solve (`solver._rotated_use_lu`, MUMPS).

Use `lu` as the reference wherever GAMG struggles. At a 1e6 jump, GAMG ran
for more than 40 hours without finishing on a two-refinement mesh.

## Output

One `RES` line per arm and phase, then one `MEM` line:

- `outer`: outer Krylov iterations of the rotated saddle solve.
- `vel_solo`, `vel_inner` and `pres`: sub-solve iterations, summed over every
  application and written as `iterations/solves`.
  - `vel_solo` counts the two standalone velocity solves of each outer iteration.
  - `vel_inner` counts the velocity solves inside the Schur solve.
  - `pres` counts the Schur solve itself.
  - These are true totals. The solver's own `vel_its_last` is the last
    application only.
- `wall`: the whole solve.
  - `setup` is the wall time less the factorisation's three solves. It covers
    assembly, the rotation, the transfers and every PCSetUp; `pcsetup` is the
    PCSetUp part.
  - `t_vel_it` is the time per velocity iteration, from the standalone solves.
  - `schur` is the Schur solve, including the velocity solves inside it.
  - All are taken from a PETSc log stage per solve, and are the maximum over ranks.
- `dv` and `dp`: global relative differences from the reference arm.
  - The rigid rotation is removed by the solver.
  - The pressure difference has its integral mean removed, because the direct
    arm pins one pressure value.
- `MEM peak_rss_mb`: the largest resident set over the ranks, for the whole
  process. For one arm's memory, run that arm alone with `-uw_warm 0`.

Compare iteration counts first. Wall times are only meaningful one case at a time
on pinned cores.

Underworld development team with AI support from Claude Code
