# Indenter thickening on a shortening mesh (thin viscous sheet), 26 Dec 2026

Built on underworld3 `development` 29643a57 (the #1397 merge). Runs were serial, one core each, on a 96-thread Linux workstation (Intel Xeon Gold 6240R, AVX-512; MPICH). This folder holds no library changes.

## Problem
- Plane-stress thin viscous sheet (`ThinSheet`), power law η = (ε̇² + ε²)^((1/n − 1)/2), ε = 1e-3, Argand number Ar = 1. Thickness S is carried on swarm particles with nodal proxy order 0.
- The box is 2 × 1.5. The north edge is fixed, the sides are free slip, and the south edge is fixed except for an indenter (half-width 0.5, tanh edges of width 0.2) that moves north at U0 = 1. The run ends at t = 0.5.
- The mesh follows the south edge through an analytic map, y = y_ref + d(x,t)(1 − y_ref/L0) with d = U0 t p(x), applied by `mesh.deform`.
- Each particle carries its area a, with S·a constant along its path. S and a are updated by the trapezoid rule in time, using div u at both ends of the step.
- These boundary types match the published set-up as described by Cohen & Morgan (NASA TM-86235, 1985), not the original paper (not yet read). We have not yet compared with that paper.

## Files
- `indenter_shortening.py`: the driver.
- `indenter_shortening_areatest.py`: a test copy, adding `uw_restore` and `uw_div` switches and an area-quadrature diagnostic.
- `indenter_frame.py`: the earlier driver, which works in the indenter's frame with an open south side. It is kept for comparison.
- `profile_compare.py` → `profile_compare.txt`: compares the two drivers' fields (`fields/`) along normals to the indenter.
- `shear_limit.py`: the largest mesh angle predicted from the map.
- `c3_compare.py`: the first-step velocity check.
- `logs/`: every log and per-step history named below.

## Checks
1. **Total S:** the particle total is conserved to 1e-15 in every run. The mesh (proxy) total stays within 4e-5 at n = 1 and 4e-4 at n = 3.
2. **Uniform shortening:** the whole south edge moves, so the exact answer is S = L0/(L0 − U0 t) = 1.5 at t = 0.5 (logs `sht_*`).

   | cell | CFL | dt | area and proxy-total error | worst particle |
   |---|---|---|---|---|
   | 0.05 | 0.5 | 0.025 | 2.89e-5 | 3.36e-5 |
   | 0.05 | 0.25 | 0.0125 | 7.23e-6 | 1.15e-5 |
   | 0.025 | 0.5 | 0.0125 | 7.23e-6 | 2.33e-5 |
   | 0.025 | 0.25 | 0.00625 | 1.81e-6 | 1.82e-5 |

   The error is second order in dt. The worst-particle floor comes from the solver tolerance: at tolerance 1e-10 it falls to 8.0e-6 (`sht_c025_f5_t10`).
3. **First step:** the velocity is identical to the indenter-frame driver's wall-frame velocity (max difference 0.0; runs `c3_short`: `indenter_shortening.py -uw_tend 0.02`; `c3_wall`: `indenter_frame.py -uw_frame wall -uw_carrier swarm -uw_proxy_order 0 -uw_length 1.5 -uw_tend 0.02`).
4. **Indenter, t = 0.5** (logs `shi_*`):

   | n | cell | CFL | peak S | at | Newton total |
   |---|---|---|---|---|---|
   | 1 | 0.05 | 0.5 | 1.5474 | x 1.2, on the wall | 20 |
   | 1 | 0.05 | 0.25 | 1.5465 | x 0.8 | 40 |
   | 1 | 0.025 | 0.5 | 1.5478 | x 0.8 | 40 |
   | 1 | 0.025 | 0.25 | 1.5479 | x 1.2 | 79 |
   | 3 | 0.05 | 0.5 | 1.7610 | x 0.73 | 105 |
   | 3 | 0.025 | 0.5 | 1.7653 | x 0.73 | 210 |

   x = 0.8 and 1.2 are a symmetric pair. For n = 3, the first step takes 14–15 Newton iterations and later steps about 5.

## Findings
- **This driver against the indenter-frame driver:** at n = 3, the indenter-frame driver's peak is 5% lower (1.677 and 1.670), and its field is thinner everywhere along the normals.
  - The gap is +0.06 to +0.09 at the face, +0.01 to +0.04 in mid-box, and +0.04 to +0.08 near the north edge.
  - The cause is the boundaries, not a loss at the wall. The frame driver lets about half of the incoming crust out through its open south side (mean S 1.16 against 1.20), and keeps its north edge 1.5 from the face. Here that distance shrinks to about 1.0.
  - Only the shortening set-up should be compared with the paper.
- **Area mismatch:** with the indenter, the particles' total area misses the domain area by about 1e-4 (7e-6 in the uniform case).
  - It comes from summing a·div u over the particles, which differs from the boundary flux by 5e-4 to 1.6e-3 of the rate. That accounts for the error added per step.
  - Putting back particles left outside the moved wall does not cause it: switching that off makes the error 2.5–4× larger.
  - The mesh map's divergence cannot replace div u: it is the divergence of the mesh motion, and the error rises to 7.5e-3 (logs `at_*`).
  - The driver is left as it is.
- **Particles on the moving wall:** after each mesh move, up to about 150 particles lie beyond the wall, 1e-3 deep at most. The mesh's restore puts them on its straight boundary segments, which lie within the chord sag (≤ 1.1e-3 at cell 0.05) of the analytic wall. None are lost.
- **Mesh shear:** at t = 0.5 the worst cell quality is 0.41 (cell 0.05) and 0.37 (cell 0.025), with largest angles of 133° and 143°.
  - From the map, the largest angle passes 150° at t ≈ 0.70 with the present taper. With 2× the taper that would be t ≈ 1.45, and with 4× not before t = 3.
  - So t = 1 needs a remesh. Widening the taper would change the problem, so it is not an option.

## Next
- Compare with Houseman & England (1986) once the paper is in hand.
- Then n = 10, and a remesh for t ≥ 0.7.
