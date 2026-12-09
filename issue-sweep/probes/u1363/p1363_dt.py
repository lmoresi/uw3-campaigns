"""#1363 impact on estimate_dt: the rotating-Gaussian example on a quad mesh, Q2 T.

estimate_dt (accuracy basis) uses max|V . grad T| at the vertices before the
first solve, with grad T from the Clement recovery; on a Q2 field that read
cell dofs as vertex values. The example sizes dt once and keeps it, so the
whole revolution runs at that step. Reports the first-step rate, the exact
rate (analytic max of |V . grad T0| over the vertices), dt, steps, and the
round-trip L2 error after one revolution.
"""
import numpy as np
import sympy
import underworld3 as uw

params = uw.Params(uw_res=32, uw_dt_fraction=0.02, uw_order=1, uw_theta=0.5,
                   uw_sigma=0.12, uw_degree=2, uw_quad=1, uw_steps=1)

if params.uw_quad:
    mesh = uw.meshing.StructuredQuadBox(elementRes=(params.uw_res, params.uw_res),
                                        minCoords=(-1.0, -1.0), maxCoords=(1.0, 1.0), qdegree=3)
else:
    mesh = uw.meshing.UnstructuredSimplexBox(minCoords=(-1.0, -1.0), maxCoords=(1.0, 1.0),
                                             cellSize=2.0 / params.uw_res, qdegree=3)
x, y = mesh.X
exact = uw.analytic.RotatingGaussian(mesh, sigma=params.uw_sigma, centre_radius=0.5,
                                     omega=1.0, diffusivity=0.0)
T = uw.discretisation.MeshVariable("T", mesh, 1, degree=int(params.uw_degree))
T.array[:, 0, 0] = uw.function.evaluate(exact.at(0.0), T.coords).reshape(-1)
velocity = sympy.Matrix([[-y, x]])

adv_diff = uw.systems.AdvDiffusion(mesh, T, velocity, order=int(params.uw_order),
                                   theta=params.uw_theta)
adv_diff.constitutive_model.Parameters.diffusivity = 0.0
for boundary in ("Left", "Right", "Top", "Bottom"):
    adv_diff.add_dirichlet_bc(0.0, boundary)

# exact rate at the vertices: grad of the analytic T0, V at the vertices
X = mesh.X.coords
T0 = exact.at(0.0)
adv = sympy.lambdify((x, y), velocity[0] * sympy.diff(T0, x) + velocity[1] * sympy.diff(T0, y))
from mpi4py import MPI
local_exact = float(np.abs(adv(X[:, 0], X[:, 1])).max()) if X.shape[0] else 0.0
exact_rate = uw.mpi.comm.allreduce(local_exact, op=MPI.MAX)   # every rank's vertices

rate = float(adv_diff._advective_rate())
period = float(exact.period)
dt_accuracy = float(adv_diff.estimate_dt(fraction=params.uw_dt_fraction))
if not params.uw_steps:
    uw.pprint(f"RES mesh={'quad' if params.uw_quad else 'simplex'} res={params.uw_res} degree={params.uw_degree} "
              f"| rate {rate:.4g} exact {exact_rate:.4g} ratio {rate / exact_rate:.3f}")
    raise SystemExit
n_steps = int(np.ceil(period / dt_accuracy))
dt = period / n_steps
t = 0.0
for step in range(n_steps):
    adv_diff.solve(timestep=dt)
    t += dt
err = exact.error(exact.at(t), T, norm="integral")
uw.pprint(f"RES mesh={'quad' if params.uw_quad else 'simplex'} res={params.uw_res} degree={params.uw_degree} "
          f"fraction={params.uw_dt_fraction} | rate {rate:.4g} exact {exact_rate:.4g} "
          f"| dt {dt_accuracy:.4g} steps {n_steps} | round-trip L2 {err:.3e} "
          f"| T range [{float(T.array.min()):.3f}, {float(T.array.max()):.3f}]")
