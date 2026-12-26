import sys, json, warnings, numpy as np, sympy, underworld3 as uw
warnings.simplefilter("ignore")
print("uw3:", uw.__file__, flush=True)
m = uw.meshing.UnstructuredSimplexBox(minCoords=(0., 0.), maxCoords=(1., 1.), cellSize=0.1, qdegree=3)
x, y = m.X
def mk(tag):
    v = uw.discretisation.MeshVariable(f"V{tag}", m, 2, degree=2); p = uw.discretisation.MeshVariable(f"P{tag}", m, 1, degree=1)
    st = uw.systems.Stokes(m, velocityField=v, pressureField=p)
    st.bodyforce = sympy.Matrix([[0, -sympy.sin(sympy.pi * x) * sympy.cos(sympy.pi * y)]])
    for w, c in (("Left", (0.0, None)), ("Right", (0.0, None)), ("Bottom", (None, 0.0)), ("Top", (None, 0.0))):
        st.add_dirichlet_bc(c, w)
    st.petsc_use_pressure_nullspace = True
    return st
def ti(st):
    st.constitutive_model = uw.constitutive_models.TransverseIsotropicFlowModel
    st.constitutive_model.Parameters.shear_viscosity_0 = 1.0
    st.constitutive_model.Parameters.shear_viscosity_1 = 0.01
    st.constitutive_model.Parameters.director = sympy.Matrix([0, 1])
def vp(st):
    st.constitutive_model = uw.constitutive_models.ViscoPlasticFlowModel
    st.constitutive_model.Parameters.shear_viscosity_0 = 1.0
    st.constitutive_model.Parameters.yield_stress = 0.1
def multi(st):
    sw = uw.swarm.Swarm(m); mat = uw.swarm.IndexSwarmVariable("mat", sw, indices=2, proxy_degree=1); sw.populate(fill_param=2)
    X = np.asarray(sw._particle_coordinates.data); mat.data[:, 0] = (X[:, 0] > 0.5).astype(int)
    a = uw.constitutive_models.ViscousFlowModel(st.Unknowns); a.Parameters.shear_viscosity_0 = 1.0
    b = uw.constitutive_models.ViscousFlowModel(st.Unknowns); b.Parameters.shear_viscosity_0 = 1e3
    st.constitutive_model = uw.MultiMaterialConstitutiveModel(st.Unknowns, mat, [a, b])
for name, f in (("transverse-isotropic", ti), ("viscoplastic", vp), ("multimaterial", multi)):
    try:
        st = mk(name[:2]); f(st)
    except Exception as exc:
        print(json.dumps(dict(model=name, setup="failed", err=str(exc)[:150]))); continue
    try:
        st.solve(zero_init_guess=True)
        print(json.dumps(dict(model=name, solve="ok", est=st.pressure_error_estimate, conv=bool(st._last_solve_converged))))
    except Exception as exc:
        print(json.dumps(dict(model=name, solve="RAISED", err=f"{type(exc).__name__}: {exc}"[:200], u_nonzero=bool(np.abs(np.asarray(st.u.array)).max() > 0))))
