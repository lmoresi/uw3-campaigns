**Parallel re-review of 1ab55d3c (np 2/3/4) — ready to merge on green from this review.**

This follows the CHANGES on 634681cd. Neither later commit touches the library (no `src/` change since 634681cd), so the same overlay was used.

- `tests/parallel/test_1142_rotated_exact_mode_projected_pc_parallel.py` (fixed in 2a6add62: the factory annulus, and a PC-type check before `getPythonContext()`): 1/1 at np 2, 3 and 4. It no longer crashes.
- `tests/parallel/test_1064_rotated_freeslip_parallel.py` (1ab55d3c: the FMG annulus cases on the factory annulus at refinement 2, anchored to the circle): 7 passed and 2 skipped at np 2 and at np 3. Both FMG cases pass, as do the other five. The two skips are the shell accuracy anchors, which have no record for this machine's gmsh mesh; development skips the same two.
- Spot check, `tests/parallel/test_1168_rotated_given_normal_matches_default_parallel.py`: 1/1 at np 2, 3 and 4.

Everything else in the review of 634681cd stands: the direct-route test_1168 at np 2/3/4, the manufactured annulus and shell at np 1-4, and the 46-file rotated set.
