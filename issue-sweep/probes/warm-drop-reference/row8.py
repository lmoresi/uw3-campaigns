import numpy as np, sympy, underworld3 as uw; from underworld3.utilities.fault_contact import solve_with_fault
print("uw3:", uw.__file__)
m = uw.meshing.UnstructuredSimplexBox(minCoords=(-2.0, -1.0), maxCoords=(2.0, 1.0), cellSize=0.25, regular=False).add_fault(("Fault", np.array([[-0.5, 0.0], [0.5, 0.0]])))
st = uw.systems.Stokes(m, velocityField=uw.discretisation.MeshVariable("U", m, 2, degree=2), pressureField=uw.discretisation.MeshVariable("P", m, 1, degree=1))
st.constitutive_model = uw.constitutive_models.ViscousFlowModel; st.add_natural_bc(-sympy.Matrix([[0.01, 0.0]]), "Top"); st.add_dirichlet_bc((0.0, 0.0), "Bottom"); st.add_fault_bc(0, boundary="Fault")
st.petsc_options["snes_atol"] = 1.0e3                     # a floor that accepts the zero guess at once
st.solve(); print("solve():           iterations", st._rotated_freeslip_info["nonlinear_iterations"])   # 0: honoured
print("solve_with_fault(): iterations", solve_with_fault(st, zero_init_guess=True)["nonlinear_iterations"])  # >= 1: ignored
