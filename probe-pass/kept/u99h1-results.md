# UNFILED 99: serial checks of the shell warm-start defect

Measurement record, 2026-11-27. These are measurements, not a review. Everything here ran serially, one process per core, on a 96-thread Linux workstation (Intel Xeon Gold 6240R). Logs kept by the reviewer.

## Build and case

- **Build:** underworld3 at 3cb23ef3 (UNFILED 89's head). Its `.py` files are overlaid on a copy of a clean development install built at fbef72fa. The two commits differ outside `.py` files only in CHANGES.md. The pressure-floor scaffold was not applied: it is env-gated and was off in the original runs. Every log prints `underworld3.__file__`, which is the overlay.
- **Measurement gates:** the overlay's `rotated_bc.py` has four env-gated edits. With the gates unset it behaves exactly as 3cb23ef3.
  - `UW99_NOEXEMPT`: `_declared_mode_flags` returns no exemption.
  - `UW99_NOPROJ`: skips the rot_modes block in `rotated_residual`, and the iteration-0 re-projection that goes with it.
  - `UW99_ROW27`: row 27's `A_vv.setTransposeNullSpace(...)` line in `_project_exact_null_modes`.
  - A counter of total velocity and pressure sub-KSP iterations, added in the existing post-solve hook.
- **Instrumentation:** a wrapper on `_finalize_rotated_solution` records the solve's last iterate before and after the gauge removal.
- **Case:** spherical shell with radii 0.5 and 1, rotated free slip on both walls, viscosity 1 + T, and a radial body force (the original probe). Each run does three solves:
  - cold at T = 0, tol 1e-8;
  - T set to 1, then a warm re-solve, tol 1e-8;
  - a fresh solver at T = 1, tol 1e-10.
- **Annulus contrast:** the same case in 2-D, `Annulus(1, 0.5)`, with body force (xy + y²)/r² sin(2π(r − 0.5)) r̂.
- **Velocity preconditioner:** GAMG in every run. No multigrid hierarchy is registered, so no custom FMG is used.
- **Notation** (rotated frame, normal rows eliminated):
  - Â is the operator the solve uses.
  - m are the declared rotations with their normal rows zeroed. These are the null-space vectors the solve attaches, and M is their orthonormal basis.
  - D is the mean velocity diagonal.
  - b̂ is the rotated rest-state residual.
  - "gap" is warm vs fresh: velocity modulo the rigid rotations, pressure modulo its constant, both relative to the fresh answer.

## 1. The declared rotations against Â

Each m is normalised to unit length. "random" is ‖Â r‖ for a unit random velocity vector r with its normal rows zeroed (mean of 5). ‖N m‖ is the constraint violation the gauge report records.

| case | mode | ‖N m‖ | ‖Â m‖ | ‖Â m‖/‖Â‖₂ | ‖Â m‖/D | ‖Â m‖/‖Â r‖ | Jacobi max ratio |
|---|---|---|---|---|---|---|---|
| shell 0.3 (5934 dof; ‖Â‖₂ 11.0, D 2.01, ‖Â r‖ 2.48) | 1 | 1.50e-2 | 1.10e-2 | 1.0e-3 | 5.5e-3 | 4.4e-3 | 1.6e-2 |
| | 2 | 1.37e-2 | 9.87e-3 | 9.0e-4 | 4.9e-3 | 4.0e-3 | 1.8e-2 |
| | 3 | 1.16e-2 | 7.50e-3 | 6.8e-4 | 3.7e-3 | 3.0e-3 | 1.2e-2 |
| shell 0.2 (12792 dof; ‖Â‖₂ 7.88, D 1.60, ‖Â r‖ 1.98) | 1 | 9.68e-3 | 5.01e-3 | 6.4e-4 | 3.1e-3 | 2.5e-3 | 2.0e-2 |
| | 2 | 8.88e-3 | 4.37e-3 | 5.5e-4 | 2.7e-3 | 2.2e-3 | 1.3e-2 |
| | 3 | 6.32e-3 | 2.82e-3 | 3.6e-4 | 1.8e-3 | 1.4e-3 | 5.9e-3 |
| annulus 0.3 (454 dof) | 1 | 1.8e-10 | 1.0e-9 | 3.1e-11 | 8.1e-11 | 6.5e-11 | 3.0e-10 |
| annulus 0.2 (768 dof) | 1 | 1.1e-10 | 5.7e-10 | 1.9e-11 | 4.5e-11 | 3.8e-11 | 1.5e-10 |
| annulus 0.1 (2994 dof) | 1 | 2.6e-11 | 1.3e-10 | 4.4e-12 | 1.0e-11 | 8.9e-12 | 6.3e-11 |

- **Unconstrained J:** the same modes give 3e-16 against the unconstrained J (op_viol in the gauge report). That test cannot see the elimination.
- **Shell:** the declared modes are not null vectors of Â. ‖Â m‖/D is about 0.3 to 0.4 of ‖N m‖, and a random vector of the same norm is only 230 to 700 times larger. The same holds for the exact rotation without its normal rows zeroed (‖Â t‖/D = 1.50e-2, 1.37e-2, 1.14e-2 at cell 0.3).
- **Annulus:** at this commit the annulus is not the O(h²) contrast the brief expected. Its rotation satisfies the constraint to round-off (1e-10 to 3e-11), and Â m is at round-off too. So it shows the exact-mode case, not a faceted 2-D mode.

## 2. Warm re-solve: variants

Variants:
- **(a)** baseline;
- **(b)** declared-mode exemption off;
- **(c)** exemption on, residual not projecting the modes;
- **(d)** both off;
- **r27**: row 27 alone, or with (b) or (c).

Columns:
- **outer:** Krylov iterations per Newton increment.
- **vel/pres:** total sub-KSP iterations over the solve.
- **cap:** velocity sub-solves that stopped at their 200 cap.
- **rot:** each rigid rotation's share of ‖v‖ in the answer.
- **reason:** 3 for every row except shell 0.2 (b)/(d) fresh, which is 2.

### Shell, cell 0.3

| variant | gap v / p | warm: conv, outer, vel/pres, cap, s | fresh: conv, outer, vel/pres, cap, s | rot (warm ≈ fresh) | agree to tol? |
|---|---|---|---|---|---|
| (a) | 1.77e-2 / 2.08e-2 | yes, [1], 2128/13, 0, 13 | yes, [1], 3164/15, 6, 15 | < 2e-16 | no |
| (b) | 2.40e-9 / 2.40e-9 | yes, [1], 2240/13, 0, 14 | yes, [1], 3230/15, 8, 19 | 0.27, 0.39, 0.67 | yes |
| (c) | 1.77e-2 / 2.08e-2 | **no**: stalls at rel 2.8e-4; [1,1], 2207/16 | **no**: [1,1,1], 3318/21, 6 | < 3e-16 | no |
| (d) | identical to (b), bit for bit | | | | yes |
| r27 | identical to (a), bit for bit | | | | no |
| r27 + (b) | identical to (b) | | | | yes |
| r27 + (c) | identical to (c) | | | | no |

### Shell, cell 0.2

| variant | gap v / p | warm: conv, outer, vel/pres, cap, s | fresh: conv, outer, vel/pres, cap, s | rot | agree? |
|---|---|---|---|---|---|
| (a) | 1.09e-2 / 1.65e-2 | yes, [1], 2489/12, 7, 35 | yes, [2], **44246/214, 191**, 450 | < 3e-16 | no |
| (b) | 3.16e-9 / 4.28e-9 | yes, [1], 5807/30, 21, 72 | yes, [1], 3127/14, 13, 44 | 0.59, 0.036, 0.30 | yes |
| (c) | 1.09e-2 / 1.65e-2 | **no**: rel 2.4e-4, [1,2], 2677/18 | **no**: rel 2.75e-5, [2,2,1], 44775/223, 202, 484 | < 3e-16 | no |
| (d) | identical to (b) | | | | yes |
| r27 | identical to (a): same gap, same iteration counts | | | | no |
| r27 + (b) | identical to (b) | | | | yes |
| r27 + (c) | identical to (c) | | | | no |

### Annulus (all variants, warm vs fresh gap v / p)

| cell | (a) | (b) | (c) | (d) | r27 | r27+(b) | r27+(c) |
|---|---|---|---|---|---|---|---|
| 0.3 | 4.9e-4 / 2.5e-4 | 7.5e-4 / 2.5e-4 | 2.9e-4 / 1.5e-4 | 4.4e-4 / 1.5e-4 | = (a) | = (b) | = (c) |
| 0.2 | 7.1e-6 / 5.6e-6 | 1.1e-5 / 5.6e-6 | 1.2e-5 / 9.5e-6 | 1.9e-5 / 9.5e-6 | = (a) | = (b) | = (c) |
| 0.1 | 1.1e-10 / 3.5e-11 | 1.1e-10 / 3.5e-11 | same | same | same | same | same |

- **Which answer is off:** on the annulus it is the fresh one, in every variant. The warm answer matches the multiplier reference below to 1e-10 at every cell size. The fresh answer is off from it by 4.4e-4 at cell 0.3, 1.1e-5 at 0.2, and 4e-11 at 0.1.
- **Why the fresh solves drift:**
  - Before the gauge removal, the fresh iterate carries a rotation component 6.9e4 times the answer's norm at cell 0.3, and 2.2e3 times at 0.2. At 0.1 it is 5e-3.
  - The fresh solve at cell 0.3 does not converge: 5 increments, rel 5.8e-10 against 1e-10, and 22 capped velocity sub-solves.
  - This is a separate defect from the shell's: GAMG drifts along an exact null mode. None of the variants removes it. The gap moves by a factor of at most 2.6 either way.
- **Annulus under (b):** the mode still passes the constraint test, so it is still admitted. (b) changes only the finalize step, which then removes the unzeroed exact rotation. That takes the fresh answer's residual after the gauge removal from 6.9e-5 to 1.1e-10 (absolute). It does not change the gap materially.
- **Row 27:** a no-op on every case here, bit for bit. `_project_exact_null_modes` runs only with a custom FMG hierarchy (`custom_Pl`). These solves fall back to GAMG, and projected_null_modes is 0. On the shell the modes would also fail its exactness threshold: the Jacobi ratio is 6e-3 to 2e-2, against a threshold of at most 1e-6.

## 3. What the warm and fresh answers are (baseline, shell)

Two references come from a direct factorisation of Â, with the pressure constant bordered:
- **"full":** every equation enforced, `Â u = −b̂`.
- **"multiplier":** the declared gauge as a constraint, `Â u + M λ = −b̂` with `Mᵀ u = 0`. This is the unique state that satisfies the quotient equations and is orthogonal to the modes.

| quantity | cell 0.3 | cell 0.2 |
|---|---|---|
| quotient residual of the last iterate before the gauge removal, warm / fresh (rel ‖b̂‖) | 8.1e-11 / 2.1e-12 | 1.4e-10 / 3.3e-15 |
| residual component along M left by the solve (rel ‖b̂‖) | 2.8e-4 | 2.4e-4 (warm), 2.8e-5 (fresh) |
| warm vs fresh before the gauge removal, v / p | 1.31 / 2.1e-2 | 1.36 / 1.7e-2 |
| size of the gauge component removed (‖answer‖ 1.28 / 1.80): warm / fresh | 5.3e-2 / 9.7e-2 | 8.0e-2 / 9.2e-2 |
| quotient residual after the gauge removal, warm / fresh (rel ‖b̂‖) | 9.5e-3 / 1.7e-2 | 1.1e-2 / 1.2e-2 |
| warm − fresh: fraction along M | 4e-16 | 9e-16 |
| warm − fresh: fraction left after fitting span{M, pressure constant} | 1.00 | 0.81 |
| warm − fresh: fraction left after fitting span{Â⁻¹M, M, pressure constant} | **6.1e-9** | **1.1e-8** |
| warm / fresh vs multiplier answer, v | 6.3e-3 / 1.1e-2 | 5.3e-3 / 5.7e-3 |
| gauge removed along Â⁻¹M instead of M (u − W (MᵀW)⁻¹ Mᵀ u, W = Â⁻¹M), applied offline to each solve's pre-removal iterate: warm vs fresh, v / p | **1.2e-9 / 6.5e-10** | **3.4e-9 / 5.2e-9** |
| the same, each vs the multiplier answer, v (warm / fresh) | 1.1e-9 / 7.1e-11 | 3.4e-9 / 2.9e-13 |
| multiplier λ, rel ‖b̂‖ | 6e-5, 1.3e-4, 1.5e-4 | 1.2e-4, 5e-6, 2.3e-5 |
| (b)'s answer, the "full" one: rigid-rotation share of its velocity | 82 % | 66 % |
| "full" vs multiplier, rotation-free velocity, rel ‖full‖ | 2.0e-2 | 9.4e-3 |

Variant (b)'s answers equal the "full" factorised answer to 2e-8 at cell 0.3 and 3e-8 at 0.2.

## 4. Interpretation

**The mechanism is confirmed, with one refinement.**

- **Unenforced equations:** the residual projection drops one equation per declared mode, Mᵀ(Âu + b̂). On the shell that component is 2.8e-4 of ‖b̂‖, and the solve never reduces it.
- **Free directions:** the remaining (quotient) equations leave the state free along three directions, Â⁻¹M. Both solves converge in the quotient: 1e-10 and 2e-12. Their iterates still differ by 131 % in velocity along those directions, and Krylov history and the initial guess decide where each lands.
- **The gauge removal:** `_finalize_rotated_solution` then removes the iterate's component along M. On the shell M is not a null direction of Â: ‖Â m‖/D is 2e-3 to 5e-3, of the order of the constraint violation. So the removal is not a gauge change. It raises the quotient residual from 1e-10 to about 1e-2. What remains of the Â⁻¹M component depends on the start, and that is the 1e-2 warm-vs-fresh gap.
- **The gap lies in that subspace:** warm − fresh lies in span{Â⁻¹M, M, pressure constant} to 6e-9 at cell 0.3 and 1e-8 at 0.2.
- **Offline check:** removing the gauge along the quotient's own null directions instead makes warm and fresh agree to 1e-9 to 5e-9. Both then equal the multiplier answer, to 3e-9 or better.

**Which variant closes the gap, and at what cost:**

- **(b) or (d)** closes it: warm and fresh agree to 2e-9 to 4e-9, the solver's tolerance.
  - **Cost in rotation:** the answer is the fully enforced faceted problem. The faceted walls pin the rotations only weakly, so the answer carries a rigid rotation of 66 to 82 % of its velocity norm, and that share does not fall from cell 0.3 to 0.2. Modulo rotation, it differs from the multiplier answer by 1e-2 to 2e-2.
  - **Cost in iterations:** at cell 0.3, about 5 % more velocity iterations. At cell 0.2 the warm re-solve takes 2.3 times as many (5807 against 2489), and the fresh solve 14 times fewer (3127 against 44246, which had 191 capped sub-solves).
- **(c)** does not close the gap, alone or with row 27. The answers are unchanged, and the outer loop now stalls at rel 2.4e-4 to 2.8e-4 and reports not converged. It makes the defect visible; it does not remove it.
- **Row 27** changes nothing here, because there is no custom FMG on this route.
- **A gauge fix along Â⁻¹M**, or the equivalent multiplier formulation, also closes the gap and keeps the answer free of rotation. It was measured offline only, not as a solver change. It costs three extra solves with Â, which can be done once per operator.

**Annulus:** no variant makes it materially worse. Its own gap is a different defect: the fresh GAMG solve drifts along the exact rotation, 2e3 to 7e4 times the answer. It is present in every variant and gone at cell 0.1.

## Not run

- Anything in parallel. The np 3 run belongs to the investigating session.
- The scaffold patch (floor on or off). Its floor-off state is the 3cb23ef3 behaviour measured here.
- Shell cell 0.25.
- A route with a custom FMG hierarchy. That is the only route where row 27 acts.
- A faceted 2-D annulus with an O(h²) mode violation. The `Annulus` mesh at 3cb23ef3 gives a mode that is exact to round-off.
- The gauge fix along Â⁻¹M as a solver change. It was applied offline to the solves' iterates only.
- Variants (c), (d) and row 27 at cell 0.2 have no operator measurements; their gaps and iteration counts are from the solver.
