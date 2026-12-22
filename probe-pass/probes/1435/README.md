# #1435 / #1436: does model.save_state() refuse a model with an add_fault mesh?

Run from an underworld3 checkout's top directory, with that checkout's `tests/` on the path
(both scripts import `faulted_box` and `ve_stokes` from `tests/test_1107_stress_history_fault_guard.py`).

- `saveprobe.py dropped|kept DIR`: builds the faulted Maxwell shear two ways. `dropped` is
  test_1107's `faulted_box()`: the base `UnstructuredSimplexBox` is built inside the function and
  only `base.add_fault(("Flt", ...))` is returned. `kept` holds a reference to the base. No mesh is
  named by hand. Nothing is deleted or garbage-collected explicitly. It takes one VE step, prints
  `[m.name for m in model._live_meshes()]`, then calls `model.save_state(file=...)`.
- `snapve.py write|same|read DIR`: the save, load and continue probe used in the #1435 review
  (same version, and across versions).

Results on development b6b74b89 (overlay on a build of its compiled sources), np 1 and 2: both ways
**saved**. The live meshes before the save were the base's gmsh file name plus two (np 1) or three
(np 2) meshes named `plexmesh`, so duplicate `plexmesh` names were present, and there was no refusal.
