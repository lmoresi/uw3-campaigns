**Parallel review (np 1-4) of c67dee4e: CHANGES. One collective that can hang in the material-moved notice; the fix itself holds in parallel.**

The head is level with development b6b74b89 and changes only Python files. Run as an overlay on a build of the identical compiled sources and lock, with development b6b74b89 for comparison. 96-thread Linux workstation (Xeon Gold 6240R, MPICH).

**Change needed: the notice's reset is decided per rank and calls a collective.**
- In `_notice_material_moved_off_the_store`, the reset runs when `held is None or held.shape != step.shape`, each rank deciding on its own local vector. It then calls `_cell_diameter_at_the_velocity_nodes()`, whose `dm.createSubDM` is collective. If the velocity's local vector changes size on some ranks and not others, only those ranks enter the collective, and the run hangs.
- Forced at np 2 by giving rank 0 alone a stale `_net_displacement` of another shape: no output for 120 s, with rank 0 in `_cell_diameter_at_the_velocity_nodes()` and rank 1 waiting in the notice's `allreduce`. With the change on every rank it solves normally.
- Agreeing the decision fixes it: `reset = held is None or held.shape != step.shape`, then `if uw.mpi.comm.allreduce(bool(reset), op=uw.MPI.LOR):` around the reset. Checked on a copy: the one-rank case then solves, the all-rank case still does, and `test_1314_split_fault_ve_slip_is_dt_independent` passes 6/6.

**What holds:**
- **`tests/parallel/test_1107_stress_history_fault_guard_parallel.py`**, run here for the first time: 5/5 at np 2, 3 and 4. Serially, `test_1314` and `test_1107` give 19 passed. On development the new `test_1314` fails 4 of 6 (the default slip and three notice tests).
- **The #1314 fixture in parallel**, with the centre slip taken from the fault pairs gathered over every rank. The test's own `argmin` is per rank. Run at np 1, 2, 3 and 4, at dt 0.05 and 0.025:
  - Final slip 6.0224963e-3 at every np and both steps, agreeing to about 1e-9.
  - Creep after the first step 1.50e-4 (dt 0.05) and 1.75e-4 (dt 0.025), as the test states.
  - At every np the fault's pairs, tips included, are held by a single rank (0, 0, 1, 3). The fault redistribution keeps them together, so a partition never cuts this fault here.
- **The notice**, on the faulted simple shear, at np 1, 2, 3 and 4:
  - The diameter array has one row per row of the velocity's local vector on every rank, with no zero diameter.
  - At dt 0.1 the notice fires once, at the first step, reporting 0.8 cell diameters at every np. It never fires at dt 1e-3.
  - A rank with no velocity nodes takes the empty branch and joins the `allreduce`. That is from reading the code; I could not produce such a partition.
- **Unfaulted defaults:** a Maxwell simple shear on the unfaulted box keeps `semi_lagrangian` and gives the same velocity and history hashes on every rank as development at np 2. At np 3 both builds vary in the last bits from run to run, as development already does at np 3.
- **Thin sheet:** `test_1075`, `test_1076`, `test_1077_thin_sheet_faults` (flat) and `test_1079_thin_sheet_sphere_faults` (curved) give 18 passed serially on the head and on development. `ptest_1094_thin_sheet_parallel` (faulted and unfaulted sheets) passes 4/4 at np 2, 3 and 4.
- **Checkpoints, `write_timestep` and `read_timestep`, on the faulted shear, written at np 1 or 2 and read in a fresh process at np 1 or 2:**
  - The head's discontinuous history comes back exactly (difference 0), including at points 0.01 either side of the fault.
  - Development's continuous history cannot be read back: `read_timestep` refuses it, because the split fault duplicates node coordinates and the file cannot say which side is which.
  - The velocity is refused the same way on both builds (the open fault-checkpoint issue).
  - So the change improves the history's round trip.
- **`model.save_state` / `load_state`** of the faulted run at np 2: the head restores exactly (the next step agrees to 0). Across versions, development's file into the head and the head's into development, the load is refused on every rank with "Nothing was loaded". The refusal comes from an evaluation scratch variable registered on one side and not the other, not from the history.
- **The 43 parallel files touching viscoelasticity, stress histories, faults or the thin sheet**, at np 2: 205 passed and 6 skipped on the head, against 203 and 6 on development. File for file the outcomes are the same, apart from the extended `test_1107` parallel file (5 tests against 3).
