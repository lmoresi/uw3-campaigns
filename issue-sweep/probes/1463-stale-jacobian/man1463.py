import sys, sympy, underworld3 as uw
from underworld3.utilities._jitextension import _pack_constants
sys.argv = ["j1463.py", "standard", sys.argv[1]]
src = open("j1463.py").read(); src = src[:src.index("def dense(")]
exec(src)
print("uw3:", uw.__file__)
st, eta = make(1.0, "a")
st.solve(zero_init_guess=True)
def show(tag):
    vals = _pack_constants(st.constants_manifest)
    ds = st.dm.getDS().getConstants() if hasattr(st.dm.getDS(), "getConstants") else None
    print(tag, [(i, str(getattr(e, "name", e))[:30], type(e).__name__, float(vals[i])) for i, e in st.constants_manifest])
    print("   ds:", None if ds is None else list(ds))
show("after first solve")
eta.sym = q(2e21, "Pa*s") if UNITS else sympy.Float(2.0)
show("after eta.sym = 2")
st._update_constants()
show("after _update_constants")
