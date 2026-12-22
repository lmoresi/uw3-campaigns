**Parallel review (np 2/3) of 36d83ae5 — ready to merge on green from this review.**

Python only, so run as an overlay on a build of development 3e864c0c (the same compiled sources); development itself for comparison. 96-thread Linux workstation (Xeon Gold 6240R, MPICH).

- `tests/parallel/test_0701`: 2/2 at np 2 and np 3, three runs each. With development's library the same file fails 2/2 at np 2 and np 3 (the `SyntaxError` from the LaTeX-named symbol in the generated code).
- The original report's case (`global_evaluate` of a ViscoPlasticFlowModel's `_strainrate_inv_II`, a named expression with a LaTeX name): evaluates at np 2 and np 3; development raises the `SyntaxError` at both.
- The 22 other parallel test files that call `global_evaluate`, at np 2: 22/22 on the head and on development.
