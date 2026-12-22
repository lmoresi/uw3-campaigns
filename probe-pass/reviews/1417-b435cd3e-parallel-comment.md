**Parallel re-check of b435cd3e (np 2/3) — ready to merge on green from this review.**

This head adds a development merge (5e9a678c) and the serial reviewer's final round on top of 1ab55d3c. Run as an overlay on a build whose compiled sources match the head and development; development 5e9a678c for comparison. 96-thread Linux workstation (Xeon Gold 6240R, MPICH).

- **Targets**, at np 2 and np 3:
  - `test_1064_rotated_freeslip_parallel`: 7 passed, 2 skipped. The skips are the shell anchors with no record for this machine's mesh, as on development.
  - `test_1142_rotated_exact_mode_projected_pc_parallel`: 1/1.
  - `test_1168_rotated_given_normal_matches_default_parallel`: 1/1.
  - `test_1168_rotated_direct_route_given_normal` (under mpirun): 1/1.
- **The 47 parallel files touching rotated free slip, at np 3**, including `test_1084_rotated_datum_collectives` (4/4): 225 passed, 1 failed and 7 skipped on the head, against 224, 1 and 7 on development.
  - File for file, the outcomes are the same, apart from the PR's new `test_1168` parallel file, which passes.
  - The one failure on both is `test_1114_mg_coarse_gamg_parallel`'s rotated case at np 3, a known iteration-cap failure that predates this PR.
