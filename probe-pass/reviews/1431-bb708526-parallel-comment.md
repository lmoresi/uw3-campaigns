**Parallel adversarial review (np 1-4) of bb708526 — ready to merge on green from this review.**

The head is level with development deb4dccc and changes only Python files. Run as an overlay on a build of the identical compiled sources and lock, import paths checked first; development deb4dccc likewise for comparison. 96-thread Linux workstation (Xeon Gold 6240R, MPICH).

- **Tests under mpirun at np 2, 3 and 4:**
  - `test_1408_gravity_restoring_traction` 11/11. Development fails all 11.
  - `test_1405` 19/19, `test_1406` 9/9, `test_1404_integration_point_state_parallel` 2/2.
- **Partitions cutting the restoring boundary, and ranks that own none of it.** A floating column (load on Top, restoring traction on Top and Bottom, no vertical displacement condition), on both forms. It matches its closed form at np 1-4 to 1e-12 or better, the same on every rank. That includes np 3, where one of the three ranks owns Top facets, and np 4, where two of four do.
- **Internal interface.** A column on `BoxInternalBoundary` (simplex, interface at 0.4), with the restoring traction on `Internal` only. The interface displacement is the applied-once closed form, -Q/(M/H1 + k), at np 1-4 on both forms. The mixed form uses `p_continuous=False`, as the docstring asks. At np 4 every rank owns part of the interface.
  - Errors: 1e-13 at np 1-3 and 7e-10 at np 4, the solve's tolerance. Applied twice would be 14 % off.
  - The traction is (u·n̂)n̂, so its sign cannot depend on which cell's normal a rank reads.
- **Curved wall.** An annulus with the inner wall fixed, and a pressure and the restoring traction on the outer wall. The mean outer radial displacement (a boundary integral) and the integral of |u|^2 agree across np 1, 2, 3 and 4 to about 1e-14, on both forms. They sit 9.4e-4 from the plane-strain Lamé value, the faceting error the docstring states.
- **Units**, with reference quantities (1 km, 10 GPa, 1 kyr). A 1 km column with a 1 MPa load; the restoring weight is given as 3000 kg/m^3 x 10 m/s^2 on Top and as 3.3e4 Pa/m on Bottom. Run at np 2 and 3, with LinearElastic and Maxwell, on both forms.
  - `global_evaluate` of `stress`, `stress_deviator`, `pressure`, `law.flux` and `u` gives Pa and m before, after one and after two steps, the same on every rank.
  - The base displacement matches the elastic closed form, -15.8702 m.
  - Refused on every rank: a coefficient in Pa; a plain number; a density alone. A zero coefficient (0 Pa/m) is accepted.
- **The 73 parallel files touching units, evaluation, natural conditions or elasticity**, at np 2: 420 passed and 17 skipped on the head and on development, file for file.
