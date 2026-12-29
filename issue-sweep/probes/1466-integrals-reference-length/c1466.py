"""#1466 caller probe: two library callers whose numbers are absolute, in a units model.
usage: c1466.py lift|levelset
  lift      cylindrical_pressure_lifting on an annulus built in km under references:
            its native_force_integral check compares Integral.evaluate() with model moments
  levelset  LevelSetSolver (slcn, mass correction on) in a km box under references:
            interface_volume, volume_drift, and any mass-correction warning over 10 steps
Serial."""
import sys, warnings, numpy as np, sympy
import underworld3 as uw
from underworld3.systems import level_set
q = uw.quantity
CASE = sys.argv[1]
print("uw3:", uw.__file__, "case", CASE, flush=True)
uw.reset_default_model()
uw.get_default_model().set_reference_quantities(
    domain_depth=q(1000, "km"), material_viscosity=q(1e21, "Pa*s"),
    plate_velocity=q(5, "cm/yr"), temperature_difference=q(1000, "K"))

if CASE == "lift":
    try:
        mesh = uw.meshing.AnnulusInternalBoundary(
            radiusOuter=q(2220, "km"), radiusInternal=q(2000, "km"), radiusInner=q(1220, "km"),
            cellSize_Inner=q(250, "km"), cellSize_Internal=q(250, "km"), cellSize_Outer=q(250, "km"),
            qdegree=2, degree=1)
        print("x units:", uw.get_units(mesh.X[0]), flush=True)
        v = uw.discretisation.MeshVariable("LV", mesh, 2, degree=2)
        p = uw.discretisation.MeshVariable("LP", mesh, 1, degree=1)
        st = uw.systems.Stokes(mesh, velocityField=v, pressureField=p)
        lift = st.cylindrical_pressure_lifting(interface="Internal", outer="Upper", wavenumber=2,
                                               amplitude=-1.0, quadrature_points=8)
        print("RESULT lift built; native_force_integral_error =",
              lift.checks["native_force_integral_error"], flush=True)
    except Exception as e:
        print("RESULT lift failed:", type(e).__name__, str(e)[:300], flush=True)

elif CASE == "levelset":
    try:
        mesh = uw.meshing.UnstructuredSimplexBox(minCoords=(q(0, "km"), q(0, "km")),
                                                 maxCoords=(q(1000, "km"), q(1000, "km")),
                                                 cellSize=q(1000 / 24, "km"), qdegree=3)
        x, y = mesh.X
        print("x units:", uw.get_units(x), flush=True)
        psi = uw.discretisation.MeshVariable("psi", mesh, 1, degree=2)
        eps = level_set.interface_thickness(mesh, psi, scale=2.0)
        c = np.asarray(psi.coords)
        c = np.asarray(getattr(c, "magnitude", c))
        L = float(np.max(c[:, 0]))
        print("coords max (as read):", L, getattr(psi.coords, "units", None), flush=True)
        dist = 0.15 * L - np.sqrt((c[:, 0] - 0.5 * L) ** 2 + (c[:, 1] - 0.75 * L) ** 2)
        level_set.initialise_psi(psi, eps, signed_distance=dist)
        vel = sympy.Matrix([[-(y - q(500, "km")), x - q(500, "km")]]) * uw.expression("omega_ls", q(1, "1/Myr"), "rate")
        solver = uw.systems.LevelSetSolver(psi, velocity=vel, epsilon=eps, advection="slcn",
                                           far_field=0.0, reini_steps=1, reini_frequency=5)
        v0 = solver.interface_volume()
        print("RESULT interface_volume:", v0, "domain:", solver._domain_volume(), flush=True)
        with warnings.catch_warnings(record=True) as w:
            warnings.simplefilter("always")
            for i in range(10):
                solver.solve(q(0.05, "Myr"))
            msgs = [str(m.message)[:160] for m in w if "Mass correction" in str(m.message)]
        print("RESULT volume_drift after 10 steps:", solver.volume_drift,
              "mass-correction warnings:", len(msgs), msgs[:1], flush=True)
    except Exception as e:
        import traceback; traceback.print_exc()
        print("RESULT levelset failed:", type(e).__name__, str(e)[:300], flush=True)
