**Parallel delta of c6b1e958 on 600c7bd6 (np 2/3): ready to merge on green from this review.**

The new head adds a development merge (4fb0ebbf, via 16e6bdd6), two at-rest tests (2ce44e78), and the units fix (c6b1e958). Only Python files change on top of the build I reviewed, so this is an overlay on it.

- **`uw.function.evaluate` and `global_evaluate`** of `solver.stress`, `stress_deviator`, `pressure`, `strain` and `law.flux`, in a model with reference quantities (1 km, 10 GPa, 1 kyr). Each is read before any step, after one 100-year step and after two, for MaxwellViscoelastic on Elasticity and Elasticity_Mixed, with LinearElastic as the control, at np 2 and np 3.
  - On 600c7bd6, Maxwell's stress, stress_deviator and flux raised on both forms, before and after steps, and LinearElastic's evaluated.
  - On c6b1e958 every property evaluates in Pa, the same on every rank through `global_evaluate`.
  - The values are the closed form: sigma_xy = 30 MPa / 1.1 = 27.2727 MPa after one step (tau_M = 1 kyr), and 30 MPa / 1.21 = 24.7934 MPa after two, on both forms.
- **Tests under mpirun, at np 2 and np 3:** `test_1405` 19/19, which includes the new evaluate test; `test_1406` 9/9; `test_1403` 22/22, with the new at-rest case; `test_1404` 12/12.
- **The earlier probes, unchanged:** the relaxation against exp(-t mu/eta) (no reference quantities, so the state's units are stripped) and the units probe (steps in year, kyr and s; the refusals) give exactly the same output at np 3 as on 600c7bd6.

My first review of 600c7bd6 read the stress through `evaluate_at_integration_points(law.flux)`, which returns model units, and so missed what `uw.function.evaluate` does. From now on the probe reads every public stress property through `evaluate`.
