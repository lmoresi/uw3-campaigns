"""#1448: are the residual and the compiled kernels the same as development's?
Prints, per solver, a hash of the unwrapped F0/F1 and the source hashes of the JIT
modules compiled for it. Run on both builds and compare. Estimate switched off where
the attribute exists, so the comparison is of the solver alone."""
import sys, json, hashlib, warnings
import numpy as np, sympy
import underworld3 as uw
from underworld3.utilities import _jitextension as J
from underworld3.function.expressions import _unwrap_for_compilation as unwrap

warnings.simplefilter("ignore")
print("uw3:", uw.__file__, flush=True)
m = uw.meshing.UnstructuredSimplexBox(minCoords=(0., 0.), maxCoords=(1., 1.), cellSize=0.2, qdegree=3)
x, y = m.X
_K = [0]
SEEN = []
_agree = J._agree_source_across_ranks
def _log(*a, **k):
    out = _agree(*a, **k)
    SEEN.append(out[2])
    return out
J._agree_source_across_ranks = _log


def h(e):
    try:
        e = unwrap(sympy.sympify(e.sym if hasattr(e, "sym") else e), keep_constants=False, return_self=False)
    except Exception as exc:
        return f"unwrap failed {type(exc).__name__}"
    return hashlib.sha256(sympy.srepr(e).encode()).hexdigest()[:16]


def walls(st):
    for w, c in (("Left", (0.0, None)), ("Right", (0.0, None)), ("Bottom", (None, 0.0)), ("Top", (None, 0.0))):
        st.add_dirichlet_bc(c, w)


def fields(deg=2):
    _K[0] += 1
    k = _K[0]
    return (uw.discretisation.MeshVariable(f"Vk{k}", m, 2, degree=deg),
            uw.discretisation.MeshVariable(f"Pk{k}", m, 1, degree=1))


def eta():
    return sympy.Piecewise((1e2, x > 0.5), (1.0, True))


def stokes(pen):
    v, p = fields()
    st = uw.systems.Stokes(m, velocityField=v, pressureField=p)
    st.constitutive_model = uw.constitutive_models.ViscousFlowModel
    st.constitutive_model.Parameters.shear_viscosity_0 = eta()
    st.bodyforce = sympy.Matrix([[0, -sympy.sin(sympy.pi * x)]])
    st.penalty = pen
    walls(st)
    return st, {}


def ve(pen):
    v, p = fields()
    st = uw.systems.VE_Stokes(m, velocityField=v, pressureField=p, order=1)
    st.constitutive_model = uw.constitutive_models.ViscoElasticPlasticFlowModel
    st.constitutive_model.Parameters.shear_viscosity_0 = eta()
    st.constitutive_model.Parameters.shear_modulus = 1.0
    st.constitutive_model.Parameters.dt_elastic = 0.1
    st.bodyforce = sympy.Matrix([[0, -sympy.sin(sympy.pi * x)]])
    st.penalty = pen
    walls(st)
    return st, dict(timestep=0.1)


def ns(pen):
    v, p = fields()
    st = uw.systems.NavierStokes(m, velocityField=v, pressureField=p, rho=1.0)
    st.constitutive_model = uw.constitutive_models.ViscousFlowModel
    st.constitutive_model.Parameters.shear_viscosity_0 = eta()
    st.bodyforce = sympy.Matrix([[0, -sympy.sin(sympy.pi * x)]])
    st.penalty = pen
    walls(st)
    return st, dict(timestep=0.01)


def nsswarm(pen):
    v, p = fields()
    sw = uw.swarm.Swarm(m)
    st = uw.systems.NavierStokesSwarm(m, velocityField=v, pressureField=p, rho=1.0, DuDt=None) \
        if False else uw.systems.NavierStokesSwarm(m, velocityField=v, pressureField=p, rho=1.0)
    st.constitutive_model = uw.constitutive_models.ViscousFlowModel
    st.constitutive_model.Parameters.shear_viscosity_0 = eta()
    st.bodyforce = sympy.Matrix([[0, -sympy.sin(sympy.pi * x)]])
    st.penalty = pen
    walls(st)
    return st, dict(timestep=0.01)


def constrained(pen):
    v, p = fields()
    st = uw.systems.Stokes(m, velocityField=v, pressureField=p)
    st.constitutive_model = uw.constitutive_models.ViscousFlowModel
    st.constitutive_model.Parameters.shear_viscosity_0 = eta()
    st.bodyforce = sympy.Matrix([[0, -sympy.sin(sympy.pi * x)]])
    st.constraints = sympy.Matrix([st.div_u + p.sym[0] / 1.0e2])
    st.petsc_use_pressure_nullspace = False
    st.penalty = pen
    walls(st)
    return st, {}


for name, mk in (("stokes", stokes), ("ve_stokes", ve), ("navier_stokes", ns),
                 ("navier_stokes_swarm", nsswarm), ("stokes_constrained", constrained)):
    for pen in (0.0, 10.0):
        row = dict(solver=name, penalty=pen)
        try:
            st, kw = mk(pen)
            if hasattr(st, "check_pressure_error"):
                st.check_pressure_error = False
            st.petsc_options["snes_max_it"] = 1
            SEEN.clear()
            try:
                st.solve(zero_init_guess=True, **kw)
            except Exception as exc:
                row["solve"] = f"{type(exc).__name__}: {exc}"[:120]
            row["modules"] = list(SEEN)
            for attr in ("F0", "F1", "PF0", "PF1"):
                if hasattr(st, attr):
                    try:
                        row[attr] = h(getattr(st, attr))
                    except Exception as exc:
                        row[attr] = f"failed {type(exc).__name__}"
            if hasattr(st, "_u_f1"):
                row["_u_f1"] = h(st._u_f1)
            if hasattr(st, "stress"):
                try:
                    row["stress"] = h(st.stress)
                except Exception as exc:
                    row["stress"] = f"failed {type(exc).__name__}"
            row["u"] = hashlib.sha256(np.ascontiguousarray(st.u.array).tobytes()).hexdigest()[:16]
        except Exception as exc:
            row["setup"] = f"{type(exc).__name__}: {exc}"[:160]
        print("ROW", json.dumps(row), flush=True)
