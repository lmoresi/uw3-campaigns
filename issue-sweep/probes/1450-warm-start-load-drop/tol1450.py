"""test_1450's drop case: global relative error of the default and the explicit warm
solve, at solve tolerances 1e-4 and 1e-5 (the test's mesh, cellSize 0.15)."""
import sys, numpy as np, sympy, underworld3 as uw
sys.path.insert(0, sys.argv[1])
import importlib.util
spec = importlib.util.spec_from_file_location("t", sys.argv[1] + "/test_1450_a_warm_start_worse_than_zero_starts_from_zero.py")
t = importlib.util.module_from_spec(spec); spec.loader.exec_module(t)
print("uw3:", uw.__file__)
for route in ("standard", "rotated"):
    for drop in (10.0, 100.0):
        for tol in (1e-4, 1e-5):
            for mode in ("default", "warm"):
                st, v, A = t._annulus(route)
                uref = t._tight_then_loose(st, v)
                A.sym = sympy.Float(1.0 / drop)
                st.tolerance = tol
                st.solve(**({} if mode == "default" else dict(zero_init_guess=False)))
                print(f"ROW route={route} drop={drop:g} tol={tol:g} mode={mode} "
                      f"from_zero={t._started_from_zero(st)} err={t._relative_error(v, drop, uref):.3e}", flush=True)
