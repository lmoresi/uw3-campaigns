**Serial review of 43debab1, merged with current development — ready to merge on green from this review.**

The head merged with development 5e9a678c (the branch is far behind). The merge is clean, and against development it changes only `function/expressions.py`, `units.py` and the new `test_0703`. Run on a build of development's compiled sources, which the merge doesn't change. 96-thread Linux workstation (Xeon Gold 6240R, MPICH).

- **Gates** on the merged tree: `check_deprecated_patterns.py` exit 0; `check_test_coverage.py` exit 0. All 597 test files are reachable, `test_0703` included.
- **`test_0703_a_matrix_takes_the_units_its_entries_share.py`:** 12/12 on the merged tree. On development: 9 failed, 3 passed.
- **The 226 serial test files that touch units or evaluation** (any of `get_units`, `set_reference_quantities`, `uw.quantity`, `global_evaluate`, `function.evaluate`), on the merged tree: 2752 passed, 21 skipped, 10 xfailed, 2 xpassed, no failures.
  - The xpasses are `test_0720 … test_mesh_coordinates_complex` and `test_1100_AdvDiffCartesian[mesh0]`, which also xpass on development.
  - In one run under xdist, `test_0850 … test_closure_complex_expression` also xpassed on the head only. Run alone, twice on each build, `test_0850` gives the same result on both (25 passed, 3 xfailed), and called directly `get_units` returns None for that expression on both. So it depends on test order, not on this change.
- **Read of the change:**
  - `_matrix_units_info` takes the dimension the entries share, skipping exact zeros of every kind (`0`, `0.0`, `Float(0.0)`, `S.Zero`) and the free markers (`oo`, `-oo`, `zoo`).
  - It refuses entries of different dimensions with a `MismatchedSumError` (a `ValueError`) that names both, and reads a matrix of unitless entries as dimensionless, as a single unitless entry reads.
  - `unwrap_for_evaluate` now substitutes named constants inside a matrix, as it did for a scalar.
  - The parallel review (np 2/3/4) showed the same behaviour on every rank.
