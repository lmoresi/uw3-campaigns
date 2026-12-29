"""Review probe for feature/viscoelastic-step-constant: a stale value the old per-step
re-derivation hid, and the timings.
usage: pve.py stale|units|restore|timing
  stale    twins (kept: the branch; derived: constants set as parameters, so forms are
           derived again every step) through changes between steps that do not go
           through a Parameters setter:
             a  a named modulus changed from a number to a field (1 + x)
             b  Parameters.shear_viscosity.sym set to a field directly
             c  a new essential condition added between steps
             d  the law swapped (Maxwell -> PowerLaw) between steps
  units    a units model: the same steps given in s and in yr give the same answer
  restore  model.save_state / load_state in memory, then the same step again
  timing   seconds per step after the first, Maxwell and power law, displacement form,
           a mesh of about 944 triangles
Serial. Prints CASE lines."""
import sys, time, types, json, numpy as np, sympy
import underworld3 as uw
CASE = sys.argv[1]
print("uw3:", uw.__file__, "case", CASE, flush=True)
q = uw.quantity


def out(**kw):
    print("CASE " + json.dumps(kw, default=str), flush=True)


def as_parameters(self, timestep, beta, alpha1, alpha2):
    P = self.Parameters
    P.time_step, P.rate_weight = timestep, beta
    P.history_weight, P.history_weight_previous = alpha1, alpha2


def box(cell=0.25):
    return uw.meshing.UnstructuredSimplexBox(minCoords=(0.0, 0.0), maxCoords=(1.0, 1.0), cellSize=cell)


def solver_for(mesh, law="MaxwellViscoelastic", order=2):
    s = uw.systems.Elasticity(mesh, degree=2)
    s.constitutive_model = getattr(uw.constitutive_models.solid, law)
    m = s.constitutive_model
    mu = uw.function.expression(r"\mu_{p}", 1.0, "modulus", _unique_name_generation=True)
    m.Parameters.shear_modulus = mu
    m.Parameters.bulk_modulus = 5.0 / 3.0
    m.Parameters.shear_viscosity = 2.0
    if law == "PowerLawViscoelastic":
        m.Parameters.reference_stress = 1.0e-2
    m.order = order
    s.tolerance = 1.0e-10
    X = mesh.X
    s.add_essential_bc((0.0, 0.0), "Bottom")
    s.add_essential_bc((0.02 * X[0], 0.01 * X[0] - 0.02 * X[1]), "Top")
    return s, mu


def diff(a, b):
    a, b = np.asarray(a.data), np.asarray(b.data)
    return float(np.abs(a - b).max() / max(np.abs(b).max(), 1e-300))


def twins(law="MaxwellViscoelastic"):
    mesh = box()
    k, muk = solver_for(mesh, law)
    d, mud = solver_for(mesh, law)
    d.constitutive_model._set_step = types.MethodType(as_parameters, d.constitutive_model)
    return mesh, (k, muk), (d, mud)


if CASE == "stale":
    lengths = (0.4, 0.6, 0.3, 0.5, 0.2)
    for change in ("a", "b", "c", "d"):
        try:
            mesh, (k, muk), (d, mud) = twins()
            x = mesh.X[0]
            for i, L in enumerate(lengths):
                if i == 2:
                    for s, mu in ((k, muk), (d, mud)):
                        if change == "a":
                            mu.sym = 1.0 + 3.0 * x
                        elif change == "b":
                            s.constitutive_model.Parameters.shear_viscosity.sym = 2.0 + 8.0 * x
                        elif change == "c":
                            s.add_essential_bc((None, 0.0), "Left")
                        elif change == "d":
                            s.constitutive_model = uw.constitutive_models.solid.PowerLawViscoelastic
                            m = s.constitutive_model
                            m.Parameters.shear_modulus = 1.0
                            m.Parameters.bulk_modulus = 5.0 / 3.0
                            m.Parameters.shear_viscosity = 2.0
                            m.Parameters.reference_stress = 1.0e-2
                            m.order = 2
                            if s is d:
                                m._set_step = types.MethodType(as_parameters, m)
                for s in (k, d):
                    s.solve(timestep=L)
                states = [diff(k.u, d.u)] + [diff(k.law_state[n], d.law_state[n])
                                             for n in k.law_state.names]
                out(change=change, step=i, length=L, rel_diff_u_and_state=states,
                    its=[k.snes.getIterationNumber(), d.snes.getIterationNumber()])
        except Exception as e:
            out(change=change, error=f"{type(e).__name__}: {str(e)[:300]}")

elif CASE == "units":
    def run(unit):
        uw.reset_default_model()
        uw.get_default_model().set_reference_quantities(
            domain_size=q(1, "km"), rock_rigidity=q(10, "GPa"), loading_time=q(1.0e9, "s"))
        uw.use_nondimensional_scaling(True)
        mesh = box()
        s = uw.systems.Elasticity(mesh, degree=2)
        s.constitutive_model = uw.constitutive_models.solid.MaxwellViscoelastic
        m = s.constitutive_model
        m.Parameters.shear_modulus = q(30, "GPa")
        m.Parameters.bulk_modulus = q(50, "GPa")
        m.Parameters.shear_viscosity = q(3.0e19, "Pa*s")
        m.order = 2
        s.tolerance = 1e-10
        X = mesh.X
        s.add_essential_bc((q(0, "m"), q(0, "m")), "Bottom")
        s.add_essential_bc((0.02 * X[0], 0.01 * X[0] - 0.02 * X[1]), "Top")
        sec = (1.0e9, 2.0e9, 0.5e9, 1.5e9)
        for t in sec:
            s.solve(timestep=q(t, "s") if unit == "s" else q(t, "s").to("year"))
        return np.array(s.u.data), np.array(s.law_state["viscous_strain"].data)
    try:
        a, b = run("s"), run("yr")
        out(what="units: steps in s vs in yr", rel_u=float(np.abs(a[0] - b[0]).max() / np.abs(a[0]).max()),
            rel_state=float(np.abs(a[1] - b[1]).max() / np.abs(a[1]).max()))
    except Exception as e:
        out(what="units", error=f"{type(e).__name__}: {str(e)[:300]}")
    try:
        uw.reset_default_model()
        uw.get_default_model().set_reference_quantities(
            domain_size=q(1, "km"), rock_rigidity=q(10, "GPa"), loading_time=q(1.0e9, "s"))
        mesh = box()
        s = uw.systems.Elasticity(mesh, degree=2)
        s.constitutive_model = uw.constitutive_models.solid.MaxwellViscoelastic
        m = s.constitutive_model
        m.Parameters.shear_modulus = q(30, "GPa"); m.Parameters.bulk_modulus = q(50, "GPa")
        m.Parameters.shear_viscosity = q(3.0e19, "Pa*s")
        s.add_essential_bc((q(0, "m"), q(0, "m")), "Bottom")
        s.add_essential_bc((0.02 * mesh.X[0], 0.0 * mesh.X[0]), "Top")
        s.solve(timestep=1.0)
        out(what="units: plain-number step", accepted=True)
    except Exception as e:
        out(what="units: plain-number step", refused=f"{type(e).__name__}: {str(e)[:160]}")

elif CASE == "restore":
    try:
        mesh = box()
        s, mu = solver_for(mesh)
        model = uw.get_default_model()
        for L in (0.4, 0.6):
            s.solve(timestep=L)
        snap = model.save_state() if hasattr(model, "save_state") else None
        s.solve(timestep=0.3)
        u1 = np.array(s.u.data); e1 = np.array(s.law_state["viscous_strain"].data)
        s.solve(timestep=0.9)                     # move on, with other weights
        model.load_state(snap)
        s.solve(timestep=0.3)
        u2 = np.array(s.u.data); e2 = np.array(s.law_state["viscous_strain"].data)
        out(what="restore in memory, then the same step", rel_u=float(np.abs(u1 - u2).max() / np.abs(u1).max()),
            rel_state=float(np.abs(e1 - e2).max() / np.abs(e1).max()))
    except Exception as e:
        out(what="restore", error=f"{type(e).__name__}: {str(e)[:300]}")

elif CASE == "timing":
    for cell in (0.052,):
        for law in ("PowerLawViscoelastic", "MaxwellViscoelastic"):
            mesh = box(cell)
            ncell = mesh.dm.getHeightStratum(0)[1] - mesh.dm.getHeightStratum(0)[0]
            s, mu = solver_for(mesh, law)
            s.tolerance = 1e-6
            s.solve(timestep=0.2)
            times = []
            for L in (0.2, 0.3, 0.25, 0.2, 0.3, 0.25):
                t0 = time.perf_counter(); s.solve(timestep=L); times.append(time.perf_counter() - t0)
            out(law=law, triangles=int(ncell), seconds_per_step=[round(t, 3) for t in times],
                median=round(float(np.median(times)), 3))
