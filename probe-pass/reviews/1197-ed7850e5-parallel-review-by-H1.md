# #1197 at ed7850e5: parallel review

Verdict: **READY** (ready to merge on green from this review).

Build: a fresh build of ed7850e5 (detached worktree, `pixi install --locked` and build). The import was checked (`underworld3.__file__` in that environment); the compiled solver module was rebuilt after the .pyx and contains `_refuse_dimensional_function_arguments`. Base: 3116fead, the same compiled sources (matched by blob ids), with 3116fead's Python files laid over. Runs on a 96-thread Linux workstation (Xeon Gold 6240R, MPICH).

## Requested tests, np 2 and np 3
- test_0789: 59 passed at both.
- test_0033: 7 passed at both.
- parallel test_0035: 4 passed at both.
- test_1291: 6 passed at both.
- test_0760: times out at np 2 and np 3 (a serial file with no mpi marker; the same dot pattern and timeout on older trees e883f22f and 2ab65959). Out of scope, per the hub.

## Stokes / body-force parallel set, np 2 against base
68 files: the files in tests/parallel matching Stokes(, the rotated free-slip and Nitsche BCs, or bodyforce. Head 68 of 68 pass; base 68 of 68 pass; no file differs.

## The solve-time refusal (`_refuse_dimensional_function_arguments`, in `_build`, so every solver at every solve)
Probe of 7 rows, at np 1/2/3, without and with reference quantities:
- Rows: Poisson f = H sin(pi x/W) with W 30 km, and with W 500 m (mixed unit); H exp(k) with the named k reassigned to 3 km after it was set; H exp(T), T in K (wrong dimension); H sin(x/t), t in s (wrong dimension); Stokes body force sin(pi x/L) with L reassigned to 1.0 after it was set; Stokes f cos(y/W).
- With references: the 2 dimensionless arguments and the cosine solve; the 4 dimensional ones are refused. The 2 reassignments are refused at the solve. The outcome is the same on every rank, at every np, with no hang.
- Without references: all 7 solve (the check is a no-op), at every np.

Logs: runs/2026-12-11-pr1197 (hyperion); probe probe/solve_refusal.py.
