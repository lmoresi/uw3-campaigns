**Parallel check of the #1439 delta dcdb63b6 to d634c3a0 (head efc4b6cb, with development 3b19a2c9 merged in), np 2 and 4 — ready to merge on green from this review.**

Only Python files change. Run as an overlay on a build of the identical compiled sources and lock. 96-thread Linux workstation (Xeon Gold 6240R, MPICH).

- **A step repeated past the apex.** Drucker-Prager, friction angle 0.4, no hardening, displacement form, all walls imposed: a step pulled past the apex, then the same strain again.
  - At dcdb63b6 the repeat raised `FloatingPointError` on every rank, at np 1, 2 and 4.
  - At efc4b6cb both steps converge on every rank at np 2 and 4 (reason 2).
- **The retry after a failed step.** After two good steps (hardening 0.1), the hardening is removed and the load raised to 3 C, so every rank raises (reason -3 in the displacement form, -6 in the mixed form). The hardening is then put back and the step taken at 1.1 C. The comparison is a run that never failed, going straight to 1.1 C.
  - At efc4b6cb the retry takes 1 Newton iteration, as the run that never failed does, on every rank, in both forms.
  - At np 2 the displacement and the state are bit-identical to that run. At np 4 they agree to 2e-15, the run-to-run spread at np 4.
  - At dcdb63b6 the same retry took 2 iterations and was not bit-identical.
- **The PR's tests at np 2 and 4:** `test_1410_elastoplastic` 51/51, `test_1410_elastoplastic_parallel` 5/5, `test_1405_maxwell_viscoelastic` 35/35.
- **For the next round, not this delta:**
  - The step repeated past the apex at large strain (out of scope for this PR) fails in parallel as it does serially. At np 4 it raised `FloatingPointError` on two ranks and `RuntimeError` on the other two. Both raise, so nothing hangs, but a caller that catches one class parts the ranks.
  - The integration-point store raises `FloatingPointError` on the rank that saw the non-finite value and `RuntimeError` on the others, so this holds for any non-finite update. One class on every rank would close it.
  - The apex warning still prints on every rank.

Underworld development team with AI support from Claude Code
