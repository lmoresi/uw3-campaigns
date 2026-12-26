import warnings, numpy as np, sympy, underworld3 as uw
from underworld3.utilities import pressure_error as PE
print("uw3:", uw.__file__)
for quad in (False, True):
    m = (uw.meshing.StructuredQuadBox(elementRes=(8, 8), minCoords=(0., 0.), maxCoords=(1., 1.), qdegree=4) if quad else
         uw.meshing.UnstructuredSimplexBox(minCoords=(0., 0.), maxCoords=(1., 1.), cellSize=0.15, qdegree=4))
    x, y = m.X
    v = uw.discretisation.MeshVariable(f"V{quad}", m, 2, degree=3); p = uw.discretisation.MeshVariable(f"P{quad}", m, 1, degree=2)
    st = uw.systems.Stokes(m, velocityField=v, pressureField=p)
    st.constitutive_model = uw.constitutive_models.ViscousFlowModel
    st.constitutive_model.Parameters.shear_viscosity_0 = sympy.Piecewise((1e2, x > 0.5), (1.0, True))
    st.bodyforce = sympy.Matrix([[0, -sympy.sin(sympy.pi * x) * sympy.cos(sympy.pi * y)]])
    for w, c in (("Left", (0.0, None)), ("Right", (0.0, None)), ("Bottom", (None, 0.0)), ("Top", (None, 0.0))):
        st.add_dirichlet_bc(c, w)
    st.tolerance = 1e-8
    d = None
    for k in range(3):
        with warnings.catch_warnings(record=True) as cw:
            warnings.simplefilter("always"); st.solve(zero_init_guess=(k == 0))
        if d is None:
            d = PE._lumped_mass(st)
        print("quad" if quad else "tri", "solve", k, "est", st.pressure_error_estimate, "conv", st._last_solve_converged,
              "warnings:", [str(w.message)[:260] for w in cw if "pressure error" in str(w.message)])
    print("  mass row sums: min", d.min(), "max", d.max(), "n<=1e-14*max", int((np.abs(d) <= 1e-14 * np.abs(d).max()).sum()), "neg", int((d < 0).sum()), "of", d.size)
