The JIT and the MPI supervisor leave nothing behind in the temporary directory; a JIT cache write that fails on one rank fails on every rank

## What was wrong
- **JIT.** `compile_and_load` built each extension in a directory under a hard-coded `/tmp`
  (ignoring `TMPDIR`) and nothing removed it: one `fn_ptr_ext_<hash>_<pid>_<time>_<n>` per compile
  per rank, a dozen or more inodes each (sources, `.c`, `.so`, a `build/` tree).
- **Supervisor.** `scripts/mpi_supervisor.py` left a handler directory (`uw-supervisor-*`) per job
  and, without `--artifacts`, a stacks directory (`uw-stacks-*`) holding an empty placeholder per
  Python process.

On a Linux server whose `/tmp` is a tmpfs of 1,048,576 inodes these filled it and stopped every
session on the machine. A developer laptop's `/tmp` held 2,866 build directories.

## What changes
- The build directory is made by `tempfile.mkdtemp`, so `TMPDIR` is honoured, and `getext`
  removes it once the module is loaded and stored in the disk cache. The loaded module does not
  need the file: the mapped `.so` survives its unlink on Linux and macOS (a solve after the
  removal is tested). The directory is kept with `UW_JIT_KEEP_BUILD=1` (kernels unchanged) or
  `debug=True`. A failed build removes its directory too, and its error carries the last
  lines of the compiler's output and says how to keep the sources; kept on request, the
  error names the directory. The removal is rank-local,
  best-effort and decides nothing, so the ranks cannot diverge on it.
- The supervisor removes its handler directory and the empty placeholders at exit, and its own
  stacks directory if that is then empty. Dumped stacks stay. After a kill the placeholders stay
  too: an empty one records a rank that did not answer.
- After a dump request, an empty stack file stays only for a process the request went to (the
  record of a rank that did not answer); one whose process had already exited (a rank's compiler
  or build) goes, so that record is not buried. Every Python process is armed, so pytest-xdist
  workers and ranks under a wrapper script keep theirs. The rank in a file's name is read from
  `OMPI_COMM_WORLD_RANK`, `PMIX_RANK`, `PMI_RANK`, `MV2_COMM_WORLD_RANK` or `SLURM_PROCID`,
  `unknown` otherwise.
- A Python job the supervisor starts itself (a serial job, no launcher) is asked for its stack
  too; before, only the job's descendants were, so a serial hang's file stayed empty. A launcher
  is not signalled.
- A SIGTERM or SIGHUP to the supervisor ends the job's process tree first and waits for it
  (bounded by the kill ladder), then tidies, then dies of the same signal, so its parent sees it.
  Before, mpirun and the ranks ran on for a minute or more.
- The testing guide recommends `--basetemp` on a real disk for long suites, one per concurrent run.

## A JIT cache write that fails on one rank
In `getext`'s branch for a multi-rank run whose disk cache is not enabled on every rank, a
compile that succeeded was stored with `store_module` on rank 0 alone, outside any agreement. If
that write raised, rank 0 raised alone and the other ranks went on into the solve's first
collective: a hang until a timeout, or an abort at finalize. `store_module` now runs inside a
try, and its outcome is agreed with `_raise_if_any_rank_failed(what="cache write")`, as the
build itself already is. Every rank raises "JIT build of <mod> succeeded but storing it in the
JIT cache failed on rank(s) [0], so it fails on every rank".

- **tests/parallel/test_0842**: the cache is off on ranks above 0, and rank 0's `store_module`
  is patched to raise; every rank must raise the same error. Before the change, at np 2 on a
  Linux workstation, rank 1 hit MPI_Abort at finalize within 4-7 s.

## Known, not changed
- A rank killed in the middle of a compile leaves its build directory. Nothing sweeps the
  temporary directory by age: that would delete other processes' files.
- With `TMPDIR` on NFS the client renames a mapped, unlinked `.so` to `.nfsXXXX`, so one empty
  directory stays per compile. Keep `TMPDIR` on a local disk.
- After the removal a debugger reads no symbols for frames inside a kernel, and tracebacks through
  `cy_ext.pyx` lose their source lines; `UW_JIT_KEEP_BUILD=1` keeps them.

## Tolerances
- test_0903's solve: u = x^2 - y^2 on a degree-2 field, solver tolerance 1e-12, nodal error
  asserted below 1e-9. The field reproduces a quadratic, so no mesh-dependent number enters.
- No coordinate matches.

## Tests
- **test_0903** (tier B): three compiles leave a private `TMPDIR` empty, with every build
  directory made under it; a Poisson solve on kernels whose build directory is gone is exact, and
  the module reached the disk cache first; `debug=True` and `UW_JIT_KEEP_BUILD=1` keep the
  directory. It fails before the change (directories under `/tmp`, and left there). A failed
  build (a compiler flag that does not exist) leaves the private `TMPDIR` empty and its error
  holds the compiler's complaint; with `UW_JIT_KEEP_BUILD=1` its one directory is kept and
  named. The first fails before its change (the failed build's directory was left).
- **test_0063**: three supervised jobs leave the temporary directory empty; a two-rank hang
  keeps the answering rank's stack and the silent rank's (it ignores SIGUSR1) empty file, and the
  rank's exited python subprocess leaves none; a serial supervised hang leaves one non-empty
  stack file; a supervisor ended by SIGTERM leaves no job process, its
  parent sees -15, the job's stack file was in place until the job ended, and nothing is left.
  All four fail before the change.
- **test_0063, separately**: a commit makes the fake gdb's frame counter portable. BSD `wc` pads
  its count, so the moved-between-samples test failed on macOS every time.
- **ptest_jit_cache** removes the fake build directories its flock test makes.
- **test_0004** removes the build directories its `debug=True` compiles keep.

On this branch, serial on macOS: test_0903, both test_0004 files, test_jit_cache, test_0063, and
tests/parallel/test_0842 and ptest_jit_cache at one rank give 42 passed and 4 skipped (test_0842's
three cases that need two or more ranks, and test_0063's gdb case on a machine without gdb).
`tests/test_00[0-4]*` and `tests/test_01*` exited 0 on the first version of the change.
`scripts/check_test_coverage.py` passes.
On a Linux workstation at 2 and 3 ranks, under the MPI supervisor: tests/parallel/test_0842 (4 of 4)
and ptest_jit_cache (5 of 5) pass on every rank, and leave the temporary directory clean; without the cache-write commit, test_0842's
cache-write case fails (rank 0 aborts alone at np 2; exit 134 at np 3).

Underworld development team with AI support from Claude Code
