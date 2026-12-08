Adversarial review before opening, on the first two commits (f88e1b02). Findings and what was done with each:

1. Medium, fixed in f722cdd9. `migration_control`'s exit migrated where the rank's count was unchanged, a rank-local test before a collective. With `local_size` now 0 for a never-populated swarm, an add on rank 0 only left the other ranks at 0 == 0, and they would have migrated alone and hung in the agreement's allreduce. The exit now compares PETSc's own count and agrees the decision over the ranks.
2. Medium, fixed in f722cdd9. A restore into a fresh swarm (in memory, or from the disk sidecars) left a rank that saved nothing never populated while the others were populated. A write to a proxied or index variable then ran the collective proxy update on the populated ranks only. Both restore paths now agree the state after the re-add. Before this branch, that rank raised in `getField` instead.
3. Low, left as is. The PETSc < 3.24 branch in `_agree_never_populated` (an add of 1 for the old off-by-one) cannot run in our environments (`pixi.toml` pins `petsc>=3.25`) and is untested. It is the sixth copy of that workaround in the swarm code, and gathering them into one helper is outside this branch.
4. Low, fixed. A serial `batch 3` line for the parallel test ran nothing, because the file needs `--with-mpi`. The enumerated parallel phase already runs it.
5. Low, fixed. The parallel test built the mixed state only with a raw `addNPoints`. It now also covers the two public routes: an add inside `migration_control` on rank 0 only, and a restore with an empty rank.
6. Low, noted in the test. `migrate` returns before it reads `delete_lost_points`, so the serial test's three forms run one path. They are kept so that a reordering of `migrate` cannot bring one of them back.
7. Low, fixed. The flush error message printed PETSc's -1; it reads `local_size`.
8. Low, left as is. `_agree_never_populated` calls `uw.mpi.comm.allreduce` directly, as the code around it does.

Checked without finding a defect:
- every other caller of `migrate` and `_route_by_nearest_centroid` (all reached on every rank, or gated by an allreduce);
- `advection`'s agreement, which is its first statement;
- the early return in `migrate`, which leaves the same state as the path with no unclaimed points, apart from the informational population-generation bump;
- the readers listed in the body;
- the `test_0116` edit, which fails on the old code.

Issues in this territory:
- #702 is fixed in part by this branch: a never-populated swarm now migrates, counts and reads as empty, and the advection error it introduced is kept. The mixed state after a restart with an empty rank is fixed by finding 2.
- Nothing else open names `Swarm.migrate` on an unpopulated swarm.

Underworld development team with AI support from Claude Code
