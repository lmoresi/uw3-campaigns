**Parallel review (np 1-4) of 56af77e1, merged with current development — ready to merge on green from this review.**

Thank you for these fixes. Development (deb4dccc) has moved on since the branch was tested, but none of the eight files the PR touches has changed there since its base, so the merge is clean and the merged files are exactly the head's. It changes only Python files, so I ran it on a build of development's compiled sources, with development itself for comparison. 96-thread Linux workstation (Xeon Gold 6240R, MPICH).

- **The PR's tests:**
  - Serial (`test_0772_surface_extract_whole_boundary`, `test_0020_snapshot_rank_state`, with `test_0772_surface_extract`, `test_0020_restore_continuation` and `test_0020_snapshot_disk_swarm_values`): 32 passed, 1 skipped. That skip is the remesh case, which needs a PETSc with mmg.
  - On development the two new files give 12 failed, 3 passed.
  - Parallel, `test_0772_surface_extract_whole_boundary_parallel` (11) and `test_0020_snapshot_rank_state_parallel` (3): all pass at np 2, 3 and 4.
- **`return_coords_to_bounds` on an extracted surface, with points that differ by rank** (the tests pass the same points on every rank):
  - On an annulus's and a spherical shell's `Upper`, at np 1-4, with one rank passing an empty array: no rank waits, and every returned point lies on the surface (radius between the chord bound and 1).
  - On a box's extracted `Top`, where some ranks hold no surface cells (one of three at np 3, two of four at np 4), every point comes back exactly to (clip(x, 0, 1), 1).
- **Disk snapshots with the integration-point state and Maxwell viscoelasticity that merged after this PR was tested.** A Maxwell solid with BDF2 history was saved after three steps with `model.save_state`, and the fourth step was taken from `model.load_state`. Head and development behave identically:
  - At the same rank count (np 2 and 3), the state and `previous_time_step` are restored, and the fourth step agrees with the uninterrupted run to about 1e-16 relative. (It is not bit-identical on either build: some solver state is not part of a snapshot.)
  - At a different rank count (2 to 3, 2 to 1, 3 to 2), the restore is refused on every rank with the same message, as development refuses it. No library state-bearer sets the new `_per_rank` flag, so this PR doesn't change their behaviour.
- **Development's snapshot and surface tests** (`test_0020_restore_continuation`, `test_0020_snapshot_disk_swarm_values`, `test_0772_surface_extract`), serial: 17 passed on both.
- **The 131 parallel files touching moving meshes, semi-Lagrangian traceback, faults, snapshots, surfaces or remeshing**, at np 2: 807 passed and 21 skipped on the merged tree, against 793 and 21 on development. File for file the outcomes are the same, apart from the two new parallel tests.

One thing to keep in mind, not a change request: `_surface_cells` gathers the whole surface onto every rank, and the restore loops over points in Python. That is fine for the surfaces tested here. A very fine surface with many trace-back points would pay for it in memory and time.
