**Parallel review (np 2/3/4) of 43debab1 — ready to merge on green from this review.**

Python only, so run as an overlay on a build with the same compiled sources and lock; development 4b200846 (the merge base) for comparison. Run on a 96-thread Linux workstation (Xeon Gold 6240R, MPICH).

- `tests/test_0703_a_matrix_takes_the_units_its_entries_share.py` (under mpirun): 12/12 at np 2, 3 and 4. Development: 9 failed, 3 passed, at np 2. `test_0702` 10/10 at np 2 and 3.
- **Probe**, with reference quantities (1 km, 1 mm/s, 1 MPa s) and without. Eight matrices, each plain and named, through `evaluate` (at a point in each rank's own cells) and `global_evaluate` (shared points). Every result is the same on every rank and the same at np 2 and np 3:

  | matrix | head, with reference quantities | development |
  |---|---|---|
  | `[0, -rho g]`, and with a Float zero | Pa/m, (0, -3e4) | unitless -3e7; plain `global_evaluate` raises a lambdify SyntaxError; named `evaluate` raises "Cannot convert expression to float" |
  | `[v_x, v_y]` | m/s | m/s |
  | `[v_x, c]`, c in km/s | m/s, c converted (1e-3) | m/s, same |
  | `[U, v_x]`, U unitless | refused (MismatchedSumError, a ValueError; named: ValueError) | unitless, v_x read as 2 |
  | `[v_x, U]` | refused | m/s, U labelled m/s (4e-3) |
  | `[v_x, c_K]`, c_K in K | refused | m/s, the kelvin entry labelled m/s |
  | `[U, U]` | unitless, 4 | unitless, 4 |

  Without reference quantities the head matches development, except that both `[0, -rho g]` cases now evaluate (the named-constant substitution) where development raises.
- **The 66 parallel files calling `global_evaluate` or `get_units`, or setting a body force**, at np 2: 315 passed and 14 skipped on the head and on development, file for file.
