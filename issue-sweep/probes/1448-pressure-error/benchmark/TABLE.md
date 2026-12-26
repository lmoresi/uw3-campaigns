# Pressure-error check: benchmark at a1214b72

W1, macOS laptop, serial, library defaults (Newton, tolerance 1e-4), medians of 3. Cold: zero initial guess. Warm: a re-solve from the converged state (0 iterations). True error is against a solve at 1e-10, relative to the dynamic pressure. Iteration counts are the same with the check on and off in every row.

| case | pressure nodes | cold / warm solve | check | % of cold / warm | estimate / true error | warns |
|---|---|---|---|---|---|---|
| 2-D box, jump 1e4 | 790 | 0.71 / 0.079 s | 1.7 ms | 0.2 / 2.0 | 0.483 / 0.493 | yes |
| annulus, stiff lid 1e3 | 1797 | 1.14 / 0.185 s | 4.0 ms | 0.4 / 2.2 | 0.0169 / 0.0123 | yes |
| 3-D box, jump 1e3 | 884 | 8.73 / 0.961 s | 2.2 ms | 0.03 / 0.2 | 0.0209 / 0.0186 | yes |
| 2-D box, jump 1e4, penalty 10 | 790 | 0.73 / 0.079 s | 1.9 ms | 0.3 / 2.0 | 0.871 / 0.270 | yes |
| annulus, rotated free-slip top | 1797 | 3.52 / 0.122 s | 56 ms | 1.6 / 46 | 0.0026 / 0.0017 | no |
| viscoelastic, jump 1e3, 5 steps | 790 | 1.27 s per step | 4.5 ms | 0.4 per step | step 1: 2.1e-4 / 4.0e-4 | no |
| free surface, 5 steps | 790 | 0.82 s per step | 7.3 ms | 0.9 per step | step 1: 0.059 / 0.049, then below 1e-4 | step 1 only |

The rotated route evaluates the residual afresh each time; the others reuse the converged one. In viscoelastic runs, error already carried in the stress history isn't measured.
