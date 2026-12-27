"""On 0bdf2113: why the (1*eta) and (1/eta) slots stay at the old value."""
import sys, warnings
import numpy as np, sympy
import underworld3 as uw
from underworld3.function import expressions as E
from underworld3.utilities._jitextension import _pack_constants
warnings.simplefilter("ignore")
print("uw3:", uw.__file__, flush=True)
q = uw.quantity
uw.reset_default_model()
uw.get_default_model().set_reference_quantities(length=q(1000, "km"), velocity=q(1, "cm/year"),
                                                viscosity=q(1e21, "Pa*s"), temperature=q(1000, "K"))
eta = uw.expression(r"\eta", q(1e21, "Pa*s"), "visc")
# 1. the product alone
a = 1 * eta; b = 1 / eta
print("alone:", type(a).__name__, a.value, b.value)
eta.sym = q(2e21, "Pa*s")
print("alone after eta x2:", a.value, b.value, "| a._sym", a._sym, "| recipe", a._recipe is not None)
eta.sym = q(1e21, "Pa*s")
# 2. inside a solver
L = q(1000, "km")
m = uw.meshing.UnstructuredSimplexBox(minCoords=(0. * L, 0. * L), maxCoords=(L, L), cellSize=0.25 * L, qdegree=2)
v = uw.discretisation.MeshVariable("V", m, 2, degree=2, units="cm/year")
p = uw.discretisation.MeshVariable("P", m, 1, degree=1, units="MPa")
st = uw.systems.Stokes(m, velocityField=v, pressureField=p)
st.constitutive_model = uw.constitutive_models.ViscousFlowModel
st.constitutive_model.Parameters.shear_viscosity_0 = eta
x, y = m.X
st.bodyforce = sympy.Matrix([[0, -uw.expression("f", q(1e-3, "Pa/m"), "f") * sympy.sin(sympy.pi * x / uw.expression("Lx", L, "w"))]])
for w in ("Left", "Right", "Bottom", "Top"):
    st.add_dirichlet_bc((0.0, 0.0), w)
st.petsc_use_pressure_nullspace = True
if hasattr(st, "check_pressure_error"):
    st.check_pressure_error = False
st.solve(zero_init_guess=True)

def show(tag):
    vals = _pack_constants(st.constants_manifest)
    for i, e in st.constants_manifest:
        n = str(getattr(e, "name", e))
        if n.startswith("(") or n == r"\eta":
            extra = ""
            if isinstance(e, E._NamedProduct):
                r = e._recipe
                extra = f" recipe={'set' if r is not None else None}"
                if r is not None:
                    ops = r[1:]
                    extra += " operands=" + ",".join(f"{type(o).__name__}:{getattr(o,'name',o)}:{'IS eta' if o is eta else 'not eta'}" for o in ops)
                extra += f" ._sym={e._sym} .value={e.value}"
            print(f"{tag} slot {i}: {n:14s} type={type(e).__name__:14s} packed={vals[i]:.6g}{extra}", flush=True)

show("before")
eta.sym = q(2e21, "Pa*s")
st._update_constants()
show("after ")
