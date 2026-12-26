import underworld3 as uw, sympy
print("uw3:", uw.__file__, flush=True)
eta = uw.expression(r"\eta", uw.quantity(1e21, "Pa*s"), "visc")
two = uw.quantity(2.0, "dimensionless")
g = uw.quantity(9.81, "m/s**2")
cases = {"2*eta": lambda: 2*eta, "eta*2": lambda: eta*2, "1/eta": lambda: 1/eta, "eta/2": lambda: eta/2,
         "eta*q": lambda: eta*g, "q*eta": lambda: g*eta, "eta/q": lambda: eta/g, "q/eta": lambda: g/eta,
         "eta*eta": lambda: eta*eta}
res = {k: f() for k, f in cases.items()}
eta.sym = uw.quantity(2e21, "Pa*s")
for k, r in res.items():
    atoms = r.atoms(sympy.Symbol) if hasattr(r, "atoms") else set()
    inner = getattr(r, "_sym", None)
    live = eta in atoms or (isinstance(inner, sympy.Basic) and eta in inner.atoms(sympy.Symbol))
    print(f"{k:8s} type={type(r).__name__:14s} refs_eta={live} name={getattr(r,'name',r)}", flush=True)
