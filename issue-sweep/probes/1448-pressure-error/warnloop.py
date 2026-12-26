import sympy, underworld3 as uw
m = uw.meshing.UnstructuredSimplexBox(minCoords=(0., 0.), maxCoords=(1., 1.), cellSize=0.1, refinement=1, qdegree=3)
x, y = m.X
v = uw.discretisation.MeshVariable("V", m, 2, degree=2); p = uw.discretisation.MeshVariable("P", m, 1, degree=1)
st = uw.systems.Stokes(m, velocityField=v, pressureField=p)
st.constitutive_model = uw.constitutive_models.ViscousFlowModel
st.constitutive_model.Parameters.shear_viscosity_0 = sympy.Piecewise((1e4, x > 0.5), (1.0, True))
L = uw.function.expression("L", sympy.Float(1.0), "load")
st.bodyforce = L * sympy.Matrix([[0, -sympy.sin(sympy.pi * x) * sympy.cos(sympy.pi * y)]])
for w, c in (("Left", (0.0, None)), ("Right", (0.0, None)), ("Bottom", (None, 0.0)), ("Top", (None, 0.0))):
    st.add_dirichlet_bc(c, w)
st.petsc_use_pressure_nullspace = True
for k in range(6):
    L.sym = sympy.Float(1.0 + 0.1 * k)
    st.solve(zero_init_guess=(k == 0))
