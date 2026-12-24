**Parallel review (np 1-4) of 56af77e1, merged with development.**

Thank you for these fixes. I found one wrong-value bug, in the surface restore's cache, with a two-line fix. There is also one merge conflict with current development. Everything else held in parallel. Details follow, the cache first.

### 1. The surface restore can use a stale surface after the surface moves

`_surface_cells` caches the gathered surface under the key `(coords.shape, float(coords.sum()))`. Nothing clears `_surface_restore_cache` when the surface moves: the volume mesh's `_bnd_restore_cache` is cleared on deform, but this cache is not. So a move that leaves the coordinate sum bit-identical on every rank leaves the restore using the old surface.

**Reproduced serially.**
- **Setup:** a 16 x 16 `StructuredQuadBox` with its `Top` extracted. The restore is called once, which fills the cache.
- **The move:** the eight left top vertices go up by 1/16 and the eight right ones down by 1/16. This is exact in binary, so the sum is unchanged. Points at y = 1.3 are then restored again.
- **After `top.deform(...)`:** the cached restore returns y = (1.0, 1.0, 1.0, 1.0), the old flat top. With the cache cleared it returns (1.0625, 1.0625, 1.05, 0.9375), the moved top.
- **After `mesh.deform(...)` of the parent,** which moves the surface through `sync_coordinates_from_parent()`: the same stale answer.

**How often it bites.** A generic move changes the sum in its last bits, so the key usually changes.
- A sin(2 pi x) move of the top and a rigid rotation of an annulus both refreshed correctly, serially and at np 2.
- At np 2 one rank's key did stay unchanged. The other rank's change forced the refresh through the `allreduce` of the stale flag.

So this is a collision in the key, not a frequent failure. When it happens, though, the answer is silently wrong.

**Fix, checked on a copy.**
- Clear `self._surface_restore_cache` in two places:
  - where `self._bnd_restore_cache` is cleared after a deform;
  - in `sync_coordinates_from_parent()`.
- Both are needed. The parent's deform reaches the surface only through `sync_coordinates_from_parent()`, so the first clear alone fixes only the direct case.
- With both clears, the two cases above give the moved surface, and `test_0772_surface_extract_whole_boundary` still passes serially and at np 2.
- Keying the cache on a coordinate version, or on a hash of the coordinate bytes, instead of the sum would also close it.
- A test with an exactly sum-preserving move, as above, fails on 56af77e1 and passes with the fix.

### 2. Merge conflict with current development

Development has since rewritten the mesh check in `read_snapshot` (the snapshot fix for meshes that share a name). `checkpoint/disk_snapshot.py` now conflicts in one hunk; I checked this against development at cb11df41.
- The loop over stored meshes that this branch edits around is gone. It is replaced by `problem, targets = _match_stored_meshes(f[_GROUP_MESHES], meshes, path)`.
- Keep that line and put this branch's `state_sidecar = None` straight after it.
- The per-rank state-sidecar check (`_checked_state_sidecar`, under `if problem is None and _GROUP_PYTHON_STATE in f:`) then follows the mesh match unchanged.
- `checkpoint/snapshot.py` is changed on both sides but merges cleanly. No other file conflicts.

### 3. What held

The PR changes only Python files. I ran it on a build of development's compiled sources, with development itself for comparison, on a 96-thread Linux workstation (Xeon Gold 6240R, MPICH). The runs were at development deb4dccc, which had not changed any of the PR's files.

- **The PR's tests:**
  - Serially, `test_0772_surface_extract_whole_boundary`, `test_0020_snapshot_rank_state`, `test_0772_surface_extract`, `test_0020_restore_continuation` and `test_0020_snapshot_disk_swarm_values` give 32 passed, 1 skipped. The skip is the remesh case, which needs a PETSc with mmg.
  - On development the two new files give 12 failed, 3 passed.
  - In parallel, `test_0772_surface_extract_whole_boundary_parallel` (11) and `test_0020_snapshot_rank_state_parallel` (3) pass at np 2, 3 and 4.
- **`return_coords_to_bounds` on an extracted surface, with points that differ by rank** (the tests pass the same points on every rank):
  - On an annulus's and a spherical shell's `Upper`, at np 1-4, with one rank passing an empty array: no rank waits, and every returned point lies on the surface (radius between the chord bound and 1).
  - On a box's extracted `Top`, where some ranks hold no surface cells (one of three at np 3, two of four at np 4): every point comes back exactly to (clip(x, 0, 1), 1).
- **Disk snapshots with the integration-point state and Maxwell viscoelasticity.** A Maxwell solid with BDF2 history was saved after three steps with `model.save_state`, and the fourth step was taken from `model.load_state`. Head and development behave identically:
  - At the same rank count (np 2 and 3), the state and `previous_time_step` are restored, and the fourth step agrees with the uninterrupted run to about 1e-16 relative. It is not bit-identical on either build, because some solver state is not part of a snapshot.
  - At a different rank count (2 to 3, 2 to 1, 3 to 2), the restore is refused on every rank with the same message, as on development. No library state-bearer sets the new `_per_rank` flag, so their behaviour is unchanged.
- **Development's snapshot and surface tests** (`test_0020_restore_continuation`, `test_0020_snapshot_disk_swarm_values`, `test_0772_surface_extract`), serially: 17 passed on both.
- **The 131 parallel test files** that touch moving meshes, semi-Lagrangian traceback, faults, snapshots, surfaces or remeshing, at np 2: 807 passed and 21 skipped on the merged tree, against 793 and 21 on development. File for file the outcomes are the same, apart from the two new parallel tests.

One thing to keep in mind, not a change request: `_surface_cells` gathers the whole surface onto every rank, and the restore loops over points in Python. That is fine for the surfaces tested here. A very fine surface with many trace-back points would pay for it in memory and time.

Underworld development team with AI support from Claude Code
