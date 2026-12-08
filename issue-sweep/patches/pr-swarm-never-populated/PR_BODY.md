A swarm that has never been populated reads as an empty swarm, and migrates as one

## The defect

Until particles are added on a rank, PETSc reports that rank's DMSwarm local size as -1 (#702). `Swarm.migrate()` read the coordinate field first, and `DMSwarm.getField` on such a swarm died inside numpy with "negative dimensions are not allowed". Reading a swarm variable's `.array` died the same way, and `Swarm.local_size` returned -1, so a sum of it over the ranks came out negative.

## The fix

The state is split into two facts.

- `Swarm.local_size` is the number of particles on the rank: 0 for a never-populated swarm, never -1.
- `Swarm._never_populated` (rank-local) says that PETSc still holds the -1 state, in which no field can be read. Every site that used `local_size < 0` to mean "never populated" now reads this instead.

The state is rank-local: an add made on some ranks only leaves the others in it. So no collective path branches on it rank by rank. `Swarm._agree_never_populated()` sums it over the ranks. When no rank has added, `migrate`, `_route_by_nearest_centroid` and `advection` all take the never-populated branch on every rank. When some rank has added, a rank still unpopulated makes an add of no particles, as `add_particles_with_coordinates` does for an empty rank. It then takes part as an ordinary empty rank.

Never-populated behaviour:

- `migrate()` (no argument, `delete_lost_points=True` or `False`) does nothing.
- A variable reads as an empty array in its own dtype.
- Writing zero rows is a no-op; writing any rows raises an error that says the swarm has never been populated.
- Advecting it is still the clear #702 error, now raised on every rank or on none.

## Every site that reads the size or a field

Guarded in this change:

- `Swarm.local_size`
- `Swarm.migrate`
- `Swarm._route_by_nearest_centroid`
- `Swarm.advection`
- `Swarm.points` (and `Swarm.data`)
- `Swarm.snapshot_payload`
- `SwarmVariable.unpack_uw_data_from_petsc` (the `.array` read)
- `SwarmVariable.pack_uw_data_to_petsc` and `pack_raw_data_to_petsc`
- `checkpoint/disk_snapshot._write_swarm_to_sidecar`
- `visualisation.swarm_to_pv_cloud` (sized by `local_size`, reads `Swarm.data`)
- `Swarm.migration_control`'s exit: it migrated where the rank's count was unchanged, a rank-local test before a collective. With `local_size` now 0, an add on rank 0 only would have left the other ranks at 0 == 0, and they would have migrated alone (a hang). It now reads PETSc's own count and agrees the decision over the ranks: migrate only if no rank's count changed. That also removes the same asymmetry for a populated swarm whose count changed on some ranks only.
- `Swarm.apply_snapshot_payload` and `disk_snapshot._apply_swarm_sidecar`: a restore into a fresh swarm leaves a rank that saved nothing never populated while the others are populated. Both now agree the state after the re-add, so the variable writes that follow (and a proxied variable's collective update) run on every rank.
- The flush error message in `_flush_pending_petsc_sync` printed PETSc's -1; it reads `local_size`.

Already safe, unchanged:

- `SwarmVariable.unpack_raw_data_from_petsc` (guards `local_size <= 0`).
- The `max(getLocalSize(), 0)` sites:
  - in `swarm.py`: the tmp-swarm size, the array-shape check, the global count, the old-size count and the advection counts;
  - in `discretisation_mesh_variables.py`: four sites.
- The starvation checks `local_size <= 1` / `< 1` (proxy variables and level sets), `swarm_materials` (`<= 0`), the registration and populate guards (`local_size > 0`), and the migration-context size comparison (it compares one size to another, -1 with -1 before, 0 with 0 now).
- `add_particles_with_coordinates` and the second add path read the raw -1 on purpose, to size the first add (the PETSc < 3.24 off-by-one).
- The restore paths clear with `while getLocalSize() > 0` and read fields only after an add.

Not reachable in the never-populated state:

- `adaptivity` (swarm sized by `addNPoints` just before);
- `_function.pyx` (the evaluation swarm is added to on every rank before its fields are read);
- `populate` and `NodalPointSwarm.__init__` (read after their own add).

## Tests

- `tests/test_0118_swarm_migrate_with_no_particles.py` (level 1, tier B): `migrate()` in all three forms on a never-populated swarm, then populate and write a variable; `local_size` and a scalar and a vector variable's `.array` on such a swarm. On `development` all four fail: three with "negative dimensions are not allowed", one with `local_size == -1`.
- `tests/parallel/test_0118_swarm_populated_on_some_ranks_parallel.py` (np 2 and more, tier B):
  - rank 0 alone adds an empty array, then `migrate`, `_route_by_nearest_centroid` and `advection` run on every rank;
  - a swarm no rank has populated raises on every rank when advected;
  - two public routes to a mixed state: an add on rank 0 only inside `migration_control`, and a snapshot restore into a fresh swarm with a proxied variable where only rank 0 saved particles.
  
  It runs in `scripts/test.sh`'s enumerated parallel phase.
- `tests/test_0116_swarm_never_populated.py` (tier A): its `local_size < 0` assertion pinned the -1 sentinel, not the intended behaviour. It now asserts `local_size == 0` and `_never_populated`; the #702 advection-error assertion is unchanged. This is a correction, not a weakening.

Runs: the swarm files (`test_0111`-`test_0118`) and the snapshot files give 159 passed. The other 54 test files that build a swarm (advection, checkpoints, materials, integrals, reductions; level 3 deselected) give 454 passed, 8 skipped, 5 xfailed, all pre-existing. `scripts/check_test_coverage.py` passes. After the review fixes (third commit) the same serial sets give the same counts. The parallel results below are for the second commit; the rerun of the parallel file with the two new cases at np 2 and 3 is pending and will be posted here.

In parallel, at np 2 and 3 on every rank with no hang: the new parallel test passes 4 of 4, and test_0116 (1 of 1) and test_0118 (4 of 4) pass under `mpirun`. A reproducer covering six configurations, each with `migrate()` called with no argument and with `delete_lost_points=True` and `False`, behaves the same as before in five: one rank empty, every rank empty, emptied by migration with the particles reaching the last rank, an empty add everywhere, and the populated control. The sixth, a never-populated swarm, raised on `development` and now migrates as empty, with a local and global count of 0 on every rank.

Tolerances: none. Coordinate matches: none.

Underworld development team with AI support from Claude Code
