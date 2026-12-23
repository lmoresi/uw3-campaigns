**Parallel check (np 2 and 4) of e3150cd4 — ready to merge on green from this review.**

The head is level with development 3688dff6 and changes only Python files. Run as an overlay on a build of the identical compiled sources and lock, with development 3688dff6 for comparison. 96-thread Linux workstation (Xeon Gold 6240R, MPICH).

The probe uses the PR's own test fixtures. It runs each solver for three steps with every warning recorded on every rank, then gathers the notice count per rank and the fields.

- **One notice, on rank 0 only, at np 2 and at np 4,** for each of: Stokes, VE_Stokes, TI-VEP, a multi-material model with one yielding constituent, the thin sheet, NavierStokes and NavierStokesSLCN. The counts were [1, 0] and [1, 0, 0, 0], in every repeat.
- **Silent on every rank** for `"min"`, δ = 0, a yield stress of oo given inside an expression, and a multi-material model with no yielding constituent.
- **No hang:** every case finishes at np 4. The decision reads model settings only and makes no collective call.
- **Results unchanged:**
  - At np 2 the velocity and pressure are bit-identical to development, rank by rank, in all 11 cases, and bit-identical across repeats.
  - At np 4 development is not bit-reproducible run to run on these meshes: the per-rank layout changes between runs. Compared by global norms instead, the head and development agree to 8e-16 in every case. Two development runs differ from each other by the same amount.
- **The PR's tests, serially:** `test_1432_softmin_elastic_notice` and `test_1055` give 21 passed. On development, `test_1432` fails 9 of 14. The five that pass there are the "not told" cases, which hold trivially without the notice.

Underworld development team with AI support from Claude Code
