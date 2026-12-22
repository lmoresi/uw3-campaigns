**Parallel review (np 1-4) of 13391694 — ready to merge on green from this review.**

The head is level with development b6b74b89 and changes only Python files. Run as an overlay on a build of the identical compiled sources and lock, with development b6b74b89 for comparison. 96-thread Linux workstation (Xeon Gold 6240R, MPICH).

- **The PR's tests:**
  - `test_1436_snapshot_shared_mesh_names_parallel` (2) and `test_0079_snapshot_after_a_dropped_mesh_parallel` (2): pass at np 2, 3 and 4.
  - Serially, `test_1436_snapshot_shared_mesh_names` and `test_0077` give 27 passed. On development `test_1436` fails 15 of 18.
- **Two identical boxes, same name, each with a variable `T` of the same shape:**
  - At np 1-4 the head warns at save (on rank 0) and refuses the load on every rank, with the same message.
  - Development loads the same file without a word.
  - With 2 x 2-cell boxes (one of the three ranks owns no cell of either at np 3) the warning and the refusal reach the same decision.
  - When the second box is given its own name, the save is quiet and the load succeeds.
- **The faulted Maxwell shear,** with three live meshes named `plexmesh` at np 2-4 (two at np 1). The save is quiet and the load restores the velocity, at np 1, 2, 3 and 4.
  - At np 1 and 2 it is bit for bit.
  - At np 3 and 4 one velocity row on some ranks differs by 1.1e-16. Development gives exactly the same difference on the same rows, so it predates this PR.
- **Old and new files across builds, np 2:** a faulted file written by development loads on the head, and one written by the head loads on development.
- **A variable never accessed before the save:** saves on both builds at np 1-4. The new `global_size` record reads `_gvec` unconditionally, and that is safe here.
- **The 22 parallel files touching snapshots or checkpoints**, at np 2: 81 passed, 1 skipped and 2 collection errors on the head, against 79, 1 and 2 on development. File for file the outcomes are the same, apart from the new `test_1436`.
  - The errors and no-test files are the `ptest_*` scripts, which are not pytest files. Run directly at np 2, `ptest_0007_snapshot_inmemory`, `ptest_0010_snapshot_disk` (reconstructed-mesh field exact, 0.0), `ptest_0004_checkpoint_fmg_hierarchy` and `ptest_1079_diffusion_disk_restart` all pass on both builds.
