**Parallel review (np 1-4) of 2db84967 — ready to merge on green from this review. One Low.**

The head already contains current development b4f9890f. A fresh build of the head, its import path checked before any run; development b4f9890f on a build of its own compiled sources for comparison. 96-thread Linux workstation (Xeon Gold 6240R, MPICH).

- **`tests/parallel/test_1404_integration_point_state_parallel.py`:** 2/2 at np 2, at np 3 (three runs) and at np 4 (two runs). Under mpirun at np 2: `test_1404_integration_point_state` 12, `test_1400` 12, `test_1401` 23, `test_1403` 19, all passing.
- **The same values at every rank count.** A P2 field's gradient and a product of its components were stored by `update()` on an irregular simplex mesh, then gathered by integration point. At np 2, 3 and 4 they are bit-identical to np 1 at all 4872 points, including a second run at np 3. No point is held twice. The evaluation is per cell and has no reduction, so the last-bit variation seen elsewhere at np 3 does not reach it.
- **Restart across rank counts**, which the PR's parallel test doesn't cover (it reloads at the same np). A state written at np 2, 3 or 4 was read back on the mesh rebuilt from its file at a different np: 2 to 1, 2 to 3, 2 to 4, 3 to 2 and 4 to 3. Values set at the points come back exactly (error 0). A state made by `update()` from a field's gradient comes back to 4e-14. The point count is the same on every side.
- **Units, with reference quantities, at np 2 and 3.** Every result is the same on every rank.
  - A Pa state given 30 GPa stores 3 model units. A modulus times a displacement gradient stores 3.0 model units = 3.0e10 Pa, which `evaluate` of the same expression confirms.
  - A value in km is refused; so is a dimensionless gradient for a Pa state.
  - (Without reference quantities, a state declared in Pa is refused at creation under strict units, as a MeshVariable with units is.)
- **`_dmfield_wrapper.pyx`:**
  - `evaluate_on_cells` and `cell_geometry` take the height-0 stratum, which on these meshes holds no overlap cells; the point counts above confirm it.
  - Buffer shapes match `DMFieldEvaluateFE`'s layout.
  - A rank with no cells returns empty arrays, and nothing in either function is collective.
- **The 68 parallel files touching units or evaluation** (`global_evaluate`, `get_units`, `evaluate`, reference quantities, quantities, integration-point fields), at np 2: 396 passed and 17 skipped on the head, against 394 and 17 on development. File for file the outcomes are the same, apart from the new parallel test.

**Low: a plain `0` entry is refused in a state with units.**
- `update({"s": [[q(300, "MPa"), 0], [0, q(1, "GPa")]]})` on a Pa SYM_TENSOR raises "declared in Pa, and its value holds 1, of another dimension", because `get_units(0)` reads as dimensionless.
- So does a `sympy.Matrix` of named constants with zero off-diagonals.
- The same values with `q(0, "Pa")` off-diagonals are taken (0.03, 0.1).
- `_refuse_another_dimension`'s docstring says zero entries have no units. Skipping exact zeros there would fix it; it is the same rule as #1415's for matrices.
- It refuses valid input and never stores a wrong value, so it does not block.
