"""#1433: power-law creep against closed forms, in parallel. argv: case n [form=disp|mixed]
 relax : a unit box held in simple shear (u = (g y, 0) on every wall) from t = 0, mu = 1,
         eta0 = 1, tau0 = mu g (so tau_i = tau0): tau_xy(t) = tau_i [1 + (n-1) t]^(-1/(n-1)).
         Steps to t = 1 at dt 0.1 and 0.05 (backward Euler): value, error, error ratio.
 steady: u = (gdot t y, 0) on every wall (simple shear at a constant rate), mu = 1, eta0 = 1,
         tau0 = 1; tau_xy levels at (eta0 gdot tau0^(n-1))^(1/n). Run to t = 12 tau_eff at
         gdot = 1 and 10; the slope d log tau / d log gdot against 1/n.
The stress read from the integration points (law.flux), gathered (max over points)."""
import sys
import numpy as np
import sympy
import underworld3 as uw
from mpi4py import MPI
from underworld3.systems._integration_point_state import evaluate_at_integration_points

case, n = sys.argv[1], float(sys.argv[2])
form = sys.argv[3] if len(sys.argv) > 3 else "mixed"


def model(bc_expr, tau0):
    uw.reset_default_model()
    mesh = uw.meshing.UnstructuredSimplexBox(minCoords=(0.0, 0.0), maxCoords=(1.0, 1.0), cellSize=0.25, regular=False, qdegree=3)
    s = (uw.systems.Elasticity_Mixed if form == "mixed" else uw.systems.Elasticity)(mesh, degree=2)
    s.constitutive_model = uw.constitutive_models.solid.PowerLawViscoelastic
    law = s.constitutive_model
    law.Parameters.shear_modulus = 1.0
    law.Parameters.bulk_modulus = 5.0 / 3.0
    law.Parameters.shear_viscosity = 1.0
    law.Parameters.reference_stress = tau0
    law.stress_exponent = n
    x, y = mesh.X
    for w in ("Top", "Bottom", "Left", "Right"):
        s.add_essential_bc((bc_expr * y, 0.0), w)
    s.tolerance = 1e-10
    return mesh, s, law


def sxy(mesh, law):
    v = evaluate_at_integration_points(law.flux, mesh)[..., 0, 1]
    hi = uw.mpi.comm.allreduce(float(v.max(initial=-np.inf)), op=MPI.MAX)
    lo = uw.mpi.comm.allreduce(float(v.min(initial=np.inf)), op=MPI.MIN)
    return hi, (hi - lo) / abs(hi)


out = []
if case == "relax":
    g = 1e-3
    exact = g * (1 + (n - 1) * 1.0) ** (-1 / (n - 1))
    errs = []
    for dt in (0.1, 0.05):
        mesh, s, law = model(sympy.Float(g), g)
        its = []
        for _ in range(int(round(1 / dt))):
            s.solve(timestep=dt)
            its.append(s.snes.getIterationNumber())
        val, spread = sxy(mesh, law)
        e = (val - exact) / exact
        errs.append(e)
        out.append(f"relax n={n:g} {form} dt={dt}: tau/tau_i {val / g:.12f} exact {exact / g:.12f} rel err {e:+.3e} spread {spread:.1e} newton its {sorted(set(its))}")
    out.append(f"relax n={n:g} {form}: error ratio on halving dt {errs[0] / errs[1]:.3f} (first order ~2)")
else:
    vals = []
    for gdot in (1.0, 10.0):
        tt = uw.expression(r"t_{bc}", 0.0, "time for the boundary")
        mesh, s, law = model(gdot * tt, 1.0)
        tau_ss = (gdot) ** (1 / n)
        teff = tau_ss / gdot             # eta_eff / mu
        dt = teff / 10
        t = 0.0
        for _ in range(120):
            t += dt
            tt.sym = t
            s.solve(timestep=dt)
        val, spread = sxy(mesh, law)
        vals.append(val)
        out.append(f"steady n={n:g} {form} gdot={gdot:g}: tau {val:.8f} closed form {tau_ss:.8f} rel {(val - tau_ss) / tau_ss:+.2e} (t = {t / teff:.0f} tau_eff, dt = tau_eff/10) spread {spread:.1e}")
    slope = np.log(vals[1] / vals[0]) / np.log(10.0)
    out.append(f"steady n={n:g} {form}: slope d log tau / d log gdot {slope:.6f} vs 1/n {1 / n:.6f}")
if uw.mpi.rank == 0:
    for l in out:
        print(f"PL np={uw.mpi.size} {l}", flush=True)
