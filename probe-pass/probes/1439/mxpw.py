"""Maxwell with a Piecewise viscosity of position: does the stress-history store step? (development and #1439)"""
import sys, os, sympy
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "treeh", "tests"))
import underworld3 as uw
import test_1410_elastoplastic as T
for kind in ("piecewise", "smooth"):
    uw.reset_default_model()
    mesh, solver = T._solver("mixed", 2)
    solver.constitutive_model = uw.constitutive_models.solid.MaxwellViscoelastic
    law = solver.constitutive_model
    law.Parameters.shear_modulus = 1.0; law.Parameters.bulk_modulus = 5.0 / 3.0
    X = mesh.X
    law.Parameters.shear_viscosity = sympy.Piecewise((1.0, X[0] < 0.5), (10.0, True)) if kind == "piecewise" else 1.0 + 9.0 * X[0]
    exact = sympy.Matrix(T.STRAIN[2]) * sympy.Matrix(mesh.X).reshape(2, 1)
    for wall in ("Left", "Right", "Bottom", "Top"):
        solver.add_essential_bc(exact.T, wall)
    try:
        solver.solve(timestep=0.1); solver.solve(timestep=0.1); out = "stepped"
    except Exception as e:
        out = f"{type(e).__name__}: {str(e)[:100]}"
    uw.pprint(f"MXPW {kind}: {out}")
