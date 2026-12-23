# #1432 harder cases: the 3-D runs in parallel

These are `harder_cases.py` runs on development 3688dff6, on a 96-thread Linux workstation (Xeon Gold 6240R, MPICH), at np 4 and cell 0.1. One job ran at a time. Each run was capped (2 h) and finished well inside it.

The driver was run as is, except that a failed attempt prints its SNES and KSP reasons and the run prints its wall time. No attempt failed anywhere, so no reason line was printed.

**No step failed in any run: `failed 0`, `retries 0` in all twelve.** In particular, `"min"` from a warm start does not fail on the traction-held band at 0.95 of its yield stress.

## RES lines (np 4, cell 0.1)

| fixture | law | start | Newton (max/step) | failed | retries | wall |
|---|---|---|---|---|---|---|
| hsub3d, TRAC 0.95 | min | warm | 15 (4) | 0 | 0 | 468 s |
| hsub3d, TRAC 0.95 | min | zero | 12 (1) | 0 | 0 | 409 s |
| hsub3d, TRAC 0.95 | min | retry | 15 (4) | 0 | 0 | 461 s |
| hsub3d, TRAC 0.95 | softmin | warm | 31 (6) | 0 | 0 | 703 s |
| band3d | min | warm | 62 (4) | 0 | 0 | 1150 s |
| band3d | min | zero | 87 (5) | 0 | 0 | 1492 s |
| band3d | min | retry | 62 (4) | 0 | 0 | 1149 s |
| band3d | softmin | warm | 59 (4) | 0 | 0 | 1106 s |
| hsub3d (0.83) | min | warm | 17 (6) | 0 | 0 | 491 s |
| hsub3d (0.83) | min | zero | 12 (1) | 0 | 0 | 400 s |
| hsub3d (0.83) | min | retry | 17 (6) | 0 | 0 | 489 s |
| hsub3d (0.83) | softmin | warm | 30 (7) | 0 | 0 | 703 s |

The Krylov count equals the Newton count in every run, one outer linear solve per Newton step.

- **hsub3d:** the warm start's extra Newton steps all fall at step 1 (4 at TRAC 0.95, 6 at 0.83). Every later step takes 1. From zero, every step takes 1.
- **band3d:** the zero start costs 1.4 times the warm one. softmin costs about as much as min warm on band3d, and about twice as much on hsub3d.

## Partition independence

The short cases were run at cell 0.15, np 2 and np 4.

- **hsub3d, TRAC 0.95, min warm:** Newton 14 (max 3) at both, step for step.
- **band3d, min warm:** Newton 57 (max 4) at both, step for step. The wall time is 672-691 s at np 2 and 406-409 s at np 4.
- **The stress values:** with the probe read collectively (below), band 0.21428 against 0.21430 and host 0.18231 against 0.18232 at the last step. They agree to 2e-5 at every step.

## The driver's stress probe is rank-local

`stress()` calls `uw.function.evaluate`, which is rank-local, and prints rank 0's value. When rank 0 does not own the point, the value it returns is not the solution's. In band3d at cell 0.15 and np 4, the host stress read 0.14549 against 0.18232. The difference grew from 2% at step 3 to 20% at step 19, while the Newton counts were identical.

With `uw.function.global_evaluate` in `stress()`, the np 2 and np 4 values agree (above). So the `band` and `host` columns of the np 4 RES lines may not be the solution's values. They agree between starts of the same fixture, but that is the same mesh and partition every time.

The Newton counts, failures and retries are unaffected. For parallel runs, change the probe to `global_evaluate`.

Underworld development team with AI support from Claude Code
