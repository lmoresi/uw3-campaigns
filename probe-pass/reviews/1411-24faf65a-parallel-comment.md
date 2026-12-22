**Parallel review (np 2/3) of 24faf65a — ready to merge on green from this review.**

Python only, so run as an overlay on a build with development 88a4c4db's compiled sources; development 88a4c4db for comparison. 96-thread Linux workstation (Xeon Gold 6240R, MPICH).

- `tests/test_0702` (under mpirun): 10/10 at np 2 and np 3. Development: 8 failed, 2 passed, at both.
- Units probe in a model with reference quantities (1000 km, 1e21 Pa s, 1 cm/year), v = (1, 2) in model units. Every result is the same on every rank, through both `evaluate` and `global_evaluate`, at np 2 and np 3:
  - named vector 2v: m/s, 6.337618e-10 and 1.267524e-09;
  - named tensor v v^T: m^2/s^2, 1.004135e-19 ... 4.016540e-19;
  - a named vector mixing units of the same dimension (2v + 1e-9 km/s): m/s, 1.000634e-06 (right);
  - a named vector summing m/s and K: refused.
  On development the same expressions come back without units as model numbers; the mixed one reads 3157.76 (wrong), and the wrong-dimension one is accepted silently.
- Without reference quantities: plain numbers, as before.
- The 24 parallel files calling `global_evaluate` or `get_units`, at np 2: 24/24 on the head and on development.
