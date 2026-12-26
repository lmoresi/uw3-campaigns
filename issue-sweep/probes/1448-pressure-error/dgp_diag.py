import sys, json, numpy as np, sympy, warnings
sys.argv = ["acc1448.py", "dgp"]
src = open("acc1448.py").read(); src = src[:src.index("if CFG == \"cost\":")]
exec(src)
from underworld3.utilities import pressure_error as PE
from underworld3.utilities.rotated_bc import _gather_fields_to_global
mesh = mesh_for("dgp")
for c in (1e2, 1e4):
    for tol in (1e-5, 1e-7):
        st, v, p, _ = build(mesh, "dgp", c, False); st.tolerance = tol
        with warnings.catch_warnings():
            warnings.simplefilter("ignore"); st.solve(zero_init_guess=True)
        pis, pdm = st._subdict["pressure"]
        X = _gather_fields_to_global(st); F = X.duplicate(); st.snes.computeFunction(X, F)
        r = F.getSubVector(pis).copy(); ra = r.getArray().copy()
        Fu = F.getSubVector(st._subdict["velocity"][0]).copy()
        est0 = PE.estimate_pressure_error(st)[0]
        # the same estimate with the residual's constant part removed first
        orig = st.snes.computeFunction
        local = st.p.vec.duplicate(); pdm.globalToLocal(r, local)
        rl = local.getArray().copy()
        # mass-weighted constant removal: r - M1 1 * (sum r / sum M1 1)
        M1 = PE._assembled_mass(st._pressure_error_mass.plain)
        one = M1.createVecRight(); one.set(1.0); m1 = one.duplicate(); M1.mult(one, m1)
        print(json.dumps(dict(c=c, tol=tol, r_p=float(np.linalg.norm(ra)), r_u=float(Fu.norm()),
              sum_r=float(ra.sum()), n=int(ra.size), est=est0, snes_fnorm=float(st.snes.getFunctionNorm()))), flush=True)
