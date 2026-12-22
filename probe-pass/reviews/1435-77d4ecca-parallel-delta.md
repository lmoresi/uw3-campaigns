**Parallel delta of 77d4ecca on c67dee4e: ready to merge on green from this review.**

The new head adds the hang fix (d710b436), two doc lines and tests (77d4ecca). The library change is `_notice_material_moved_off_the_store`: both decisions, no step recorded and the vector changed size, are now reduced over the ranks before they are acted on. Python only; run as an overlay on the same build as before.

- **The forced one-rank case** (rank 0 alone with a stale count of another shape): the second solve returns on every rank at np 2 and np 3. On c67dee4e it hung, rank 0 in the cell-size read and the others in the notice's `allreduce`. With the change on every rank it still solves.
- **`tests/parallel/test_1107_stress_history_fault_guard_parallel.py`:** 7/7 at np 2, 3 and 4, including the two new tests (the notice restarts on every rank when one rank changes size; it waits on every rank when one rank has no step).
- **`tests/test_1314_split_fault_ve_slip_is_dt_independent.py`, serially:** 8/8, including the new exact-rate test (the slip follows the exact Maxwell creep law, at dt 0.1 and 0.05).
  - It is a serial file. Under mpirun at np 2 its first test errors on the rank that holds no fault pairs: its helper takes `np.argmin` over that rank's own, empty, pairs.
  - The library is not at fault: the same fixture with the pairs gathered over every rank gives the same slip at np 1-4 (the review of c67dee4e).
  - If the file is ever run in parallel, the helper should gather the pairs first.
