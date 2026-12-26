"""#1448 at a1214b72, item 3: the skip walks the velocity tangent as well as K.
Which linear setups now skip (they should not), and is the tangent the solver's
current one after a model change or an adjoint?"""
import sys, json, warnings
import numpy as np, sympy
import underworld3 as uw
from underworld3.utilities import pressure_error as pe

warnings.simplefilter("ignore")
print("uw3:", uw.__file__, flush=True)
_n = [0]


def box():
    return uw.meshing.UnstructuredSimplexBox(minCoords=(0.0, 0.0), maxCoords=(1.0, 1.0),
                                             cellSize=0.1, refinement=1, qdegree=3)


def base(mesh, walls="dirichlet"):
    _n[0] += 1
    x, y = mesh.X
    v = uw.discretisation.MeshVariable(f"V{_n[0]}", mesh, 2, degree=2)
    p = uw.discretisation.MeshVariable(f"P{_n[0]}", mesh, 1, degree=1)
    st = uw.systems.Stokes(mesh, velocityField=v, pressureField=p)
    st.constitutive_model = uw.constitutive_models.ViscousFlowModel
    st.constitutive_model.Parameters.shear_viscosity_0 = sympy.Piecewise((1e2, x > 0.5), (1.0, True))
    st.bodyforce = sympy.Matrix([[0, -sympy.sin(sympy.pi * x) * sympy.cos(sympy.pi * y)]])
    if walls == "rotated":
        for w in ("Left", "Right", "Bottom", "Top"):
            st.add_rotated_freeslip_bc(0, w)
    else:
        for w, c in (("Left", (0.0, None)), ("Right", (0.0, None)), ("Bottom", (None, 0.0)), ("Top", (None, 0.0))):
            st.add_dirichlet_bc(c, w)
    st.petsc_use_pressure_nullspace = True
    st.petsc_options["snes_type"] = "newtonls"
    st.tolerance = 1e-4
    return st


def report(label, st, **kw):
    try:
        st.solve(zero_init_guess=True, **kw)
        row = dict(label=label, skipped=st.pressure_error_skipped, estimate=st.pressure_error_estimate,
                   G3_present=getattr(st, "_uu_G3", None) is not None,
                   G3_gradient=pe._holds_a_gradient(getattr(st, "_uu_G3", None)),
                   K_gradient=pe._holds_a_gradient(st.constitutive_model.K))
    except Exception as e:
        row = dict(label=label, error=repr(e)[:300])
    print("ROW", json.dumps(row, default=str), flush=True)
    return st


m = box(); x, y = m.X
report("linear viscous", base(m))
report("linear viscous, rotated walls", base(m, "rotated"))
st = base(m); st.penalty = 10.0; report("linear viscous, penalty 10", st)
st = base(m); st.constitutive_model = uw.constitutive_models.TransverseIsotropicFlowModel
P = st.constitutive_model.Parameters
P.shear_viscosity_0 = 1.0; P.shear_viscosity_1 = 0.1; P.director = sympy.Matrix([1, 1]) / sympy.sqrt(2)
report("linear transversely isotropic", st)
st = base(m); st.constitutive_model = uw.constitutive_models.ViscoElasticPlasticFlowModel(st.Unknowns, order=1)
P = st.constitutive_model.Parameters
P.shear_viscosity_0 = 1.0; P.shear_modulus = 10.0; P.dt_elastic = 0.1
report("linear viscoelastic order 1", st, timestep=0.1)
st = base(m); st.constitutive_model = uw.constitutive_models.ViscoElasticPlasticFlowModel(st.Unknowns, order=2)
P = st.constitutive_model.Parameters
P.shear_viscosity_0 = 1.0; P.shear_modulus = 10.0; P.dt_elastic = 0.1
report("linear viscoelastic order 2", st, timestep=0.1)
report("linear viscoelastic order 2, second step", st, timestep=0.1)
T = uw.discretisation.MeshVariable("Tk", m, 1, degree=1)
T.array[:, 0, 0] = np.asarray(T.coords)[:, 1]
st = base(m); st.constitutive_model.Parameters.shear_viscosity_0 = sympy.exp(-3 * T.sym[0])
report("viscosity of a temperature field", st)
st = base(m); st.constitutive_model.Parameters.shear_viscosity_0 = 1.0 + st.u.sym[0] ** 2
report("viscosity of the velocity (not its gradient)", st)
st = base(m); report("picard 2 then newton, linear", st, picard=2)
# a model changed between solves: power law -> linear; the tangent must follow
st = base(m)
edot = st.strainrate
second = sympy.sqrt(sum(edot[i, j] ** 2 for i in range(2) for j in range(2)) / 2 + 1e-12)
st.constitutive_model.Parameters.shear_viscosity_0 = 1.0 / (1.0 + second)
report("power law (should skip)", st)
st.constitutive_model.Parameters.shear_viscosity_0 = sympy.Piecewise((1e2, x > 0.5), (1.0, True))
report("same solver, back to linear (should estimate)", st)
# after an adjoint: the solver's tangent is the transposed one
st = base(m)
report("adjoint case, forward", st)
try:
    st.gradient(st.u.sym[0] ** 2, parameters=())
except Exception as e:
    print("gradient()", repr(e)[:200], flush=True)
try:
    eta = uw.expression("eta_adj", 1e2, "jump")
    st2 = base(m); st2.constitutive_model.Parameters.shear_viscosity_0 = sympy.Piecewise((eta, x > 0.5), (1.0, True))
    report("adjoint case 2, forward", st2)
    st2.gradient(st2.u.sym[0] ** 2, parameters=(eta,))
    print("gradient done; G3 holds a gradient:", pe._holds_a_gradient(st2._uu_G3), flush=True)
    st2.solve()
    print("ROW", json.dumps(dict(label="after gradient(), solve again", skipped=st2.pressure_error_skipped,
                                 estimate=st2.pressure_error_estimate)), flush=True)
except Exception as e:
    print("adjoint 2 error", repr(e)[:300], flush=True)
# missing tangent: what the skip says
st = base(m); report("tangent present, linear", st)
saved = st._uu_G3
st._uu_G3 = None
print("ROW", json.dumps(dict(label="tangent set to None by hand", skipped=pe.skip_reason(st))), flush=True)
st._uu_G3 = saved
