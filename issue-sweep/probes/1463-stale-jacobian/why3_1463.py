import sys; sys.path.insert(0, "plug"); import h7chain
src = open("why1463.py").read()
exec(src.split('show("before")')[0])
from underworld3.function import expressions as E
P = st.constitutive_model.Parameters
r = 1 * P.shear_viscosity_0
print("with chain: 1 * Parameter ->", type(r).__name__, flush=True)
for i, e in st.constants_manifest:
    n = str(getattr(e, "name", e))
    if n.startswith("("):
        rec = getattr(e, "_recipe", None)
        print("slot", i, n, type(e).__name__, "recipe:", None if rec is None else [type(o).__name__ + ":" + str(getattr(o, "name", o)) for o in rec[1:]], flush=True)
show("before")
eta.sym = q(2e21, "Pa*s")
for i, e in st.constants_manifest:
    if isinstance(e, E._NamedProduct):
        print("slot", i, "value", e.value, "| _sym", e._sym, flush=True)
st._update_constants()
show("after ")
