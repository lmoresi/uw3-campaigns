import underworld3 as uw, sympy
print("uw3:", uw.__file__)
mesh = uw.meshing.UnstructuredSimplexBox(minCoords=(0.,0.), maxCoords=(1.,1.), cellSize=0.25)
v = uw.discretisation.MeshVariable("V", mesh, 2, degree=2); p = uw.discretisation.MeshVariable("P", mesh, 1, degree=1)
st = uw.systems.Stokes(mesh, velocityField=v, pressureField=p)
st.constitutive_model = uw.constitutive_models.ViscousFlowModel
eta = uw.function.expression(r"\eta_{s}", 1.0, "visc", _unique_name_generation=True)
st.constitutive_model.Parameters.shear_viscosity_0 = eta
st.bodyforce = sympy.Matrix([0, -sympy.sin(sympy.pi*mesh.X[0])])
st.add_dirichlet_bc((0.,0.), "Bottom"); st.add_dirichlet_bc((0.,0.), "Top"); st.add_dirichlet_bc((0.,None),"Left"); st.add_dirichlet_bc((0.,None),"Right")
st.solve(); eta.sym = 1.0 + 3.0*mesh.X[0]
try:
    st.solve(); print("RESULT stokes: field via .sym accepted")
except Exception as e:
    print("RESULT stokes:", type(e).__name__, str(e)[:600])
