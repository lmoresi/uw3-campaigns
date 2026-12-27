src = open("why1463.py").read().split('show("before")')[0]
exec(src)
from underworld3.function.expressions import _a_held_named_quantity
P = st.constitutive_model.Parameters
e0 = P.shear_viscosity_0
print("Parameter object is the user's eta:", e0 is eta, "| type", type(e0).__name__, "| name", getattr(e0, "name", None),
      "| _sym type", type(getattr(e0, "_sym", None)).__name__, "| held named quantity:", _a_held_named_quantity(e0), flush=True)
print("user eta held named quantity:", _a_held_named_quantity(eta), "| eta._sym type", type(eta._sym).__name__)
K = st.constitutive_model.K
print("K:", type(K).__name__, getattr(K, "name", K), "| _sym:", type(getattr(K, "_sym", None)).__name__,
      "| held:", _a_held_named_quantity(K) if hasattr(K, "_sym") else None)
atoms = [a for a in st.constitutive_model.flux.atoms(sympy.Symbol) if "eta" in str(a)]
for a in atoms:
    print("flux atom:", type(a).__name__, a, "| _sym:", type(getattr(a, "_sym", None)).__name__,
          "| held:", _a_held_named_quantity(a), "| is eta:", a is eta)
r = 1 * e0
print("1 * Parameter ->", type(r).__name__)
