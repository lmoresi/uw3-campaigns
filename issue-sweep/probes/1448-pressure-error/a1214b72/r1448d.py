"""#1448 at a1214b72, the difference: residual reuse and the mass cache.

After every solve the hook's estimate (as taken, reuse and cache allowed) is
compared with one made at the same state with the residual evaluated afresh and
the mass rebuilt. Also logged: whether the residual was reused, and whether the
cached mass equals a fresh one.

usage: r1448d.py <group>   group = reuse | mass | free_surface
"""
import sys, json, warnings
import numpy as np, sympy
import underworld3 as uw
from underworld3.utilities import pressure_error as pe
from underworld3.utilities.rotated_bc import _gather_fields_to_global

warnings.simplefilter("ignore")
print("uw3:", uw.__file__, flush=True)
GROUP = sys.argv[1]
ROWS = []

_orig_report = pe.report_pressure_error
_orig_resid = pe._residual_of_the_solve


def check(solver, label):
    """At the state the hook just saw: reused?, estimate as taken vs afresh."""
    X = _gather_fields_to_global(solver)
    reused = _orig_resid(solver, X) is not None
    X.destroy()
    taken = solver.pressure_error_estimate
    cached = solver._pressure_error_mass
    # afresh: residual evaluated, mass rebuilt
    pe._residual_of_the_solve = lambda s, X: None
    solver._pressure_error_mass = None
    try:
        fresh = pe.estimate_pressure_error(solver)[0]
        fresh_rows = solver._pressure_error_mass[1]
    finally:
        pe._residual_of_the_solve = _orig_resid
    mass_diff = None
    if cached is not None:
        c = cached[1]
        mass_diff = float(np.abs(c - fresh_rows).max() / np.abs(fresh_rows).max()) if c.shape == fresh_rows.shape else "shape"
    solver._pressure_error_mass = cached            # leave the cache as the hook left it
    snes = solver.snes
    row = dict(label=label, its=snes.getIterationNumber(), reason=snes.getConvergedReason(),
               reused=reused, taken=taken, fresh=fresh,
               rel=(abs(taken - fresh) / abs(fresh) if taken is not None and fresh else None),
               mass_rel=mass_diff, skipped=solver.pressure_error_skipped,
               topo=solver.mesh._topology_version)
    ROWS.append(row)
    print("ROW", json.dumps(row, default=str), flush=True)


def box():
    return uw.meshing.UnstructuredSimplexBox(minCoords=(0.0, 0.0), maxCoords=(1.0, 1.0),
                                             cellSize=0.1, refinement=1, qdegree=3)


_n = [0]


def stokes_on(mesh, v=None, p=None, jump=1.0e4, nullspace=True, ls=None):
    _n[0] += 1
    x, y = mesh.X
    v = v or uw.discretisation.MeshVariable(f"V{_n[0]}", mesh, 2, degree=2)
    p = p or uw.discretisation.MeshVariable(f"P{_n[0]}", mesh, 1, degree=1)
    st = uw.systems.Stokes(mesh, velocityField=v, pressureField=p)
    P = dict(eta=uw.expression(f"eta{_n[0]}", jump, "jump"),
             f=uw.expression(f"f{_n[0]}", 1.0, "force"),
             ub=uw.expression(f"ub{_n[0]}", 0.0, "wall speed"))
    st.constitutive_model = uw.constitutive_models.ViscousFlowModel
    st.constitutive_model.Parameters.shear_viscosity_0 = sympy.Piecewise((P["eta"], x > 0.5), (1.0, True))
    st.bodyforce = sympy.Matrix([[0, -P["f"] * sympy.sin(sympy.pi * x) * sympy.cos(sympy.pi * y)]])
    if nullspace:
        for wall, cond in (("Left", (0.0, None)), ("Right", (0.0, None)),
                           ("Bottom", (None, 0.0)), ("Top", (None, 0.0))):
            st.add_dirichlet_bc(cond, wall)
    else:   # driven top: no pressure null space; a boundary value to change
        for wall, cond in (("Left", (0.0, 0.0)), ("Right", (0.0, 0.0)),
                           ("Bottom", (0.0, 0.0)), ("Top", (P["ub"], 0.0))):
            st.add_dirichlet_bc(cond, wall)
    st.petsc_use_pressure_nullspace = nullspace
    st.petsc_options["snes_type"] = "newtonls"
    st.tolerance = 1.0e-4                      # loose: the estimate is not trivially 0
    if ls:
        st.petsc_options["snes_linesearch_type"] = ls
    return st, P


def solve(st, label, **kw):
    st.solve(**kw)
    check(st, label)


if GROUP == "reuse":
    st, P = stokes_on(box())
    solve(st, "first", zero_init_guess=True)
    solve(st, "again, nothing changed (zero-iteration)")
    P["eta"].sym = 2.0e4
    solve(st, "viscosity jump x2")
    P["f"].sym = 3.0
    solve(st, "body force x3")
    st.petsc_options["snes_max_it"] = 0
    P["f"].sym = 1.0
    solve(st, "max_it 0 after a body-force change")
    st.petsc_options["snes_max_it"] = 1
    P["eta"].sym = 1.0e6
    solve(st, "max_it 1 after a big viscosity change")
    st.petsc_options["snes_max_it"] = 50
    solve(st, "picard 2 warm-up", picard=2)
    st.petsc_options["snes_stol"] = 0.5
    P["eta"].sym = 3.0e4
    solve(st, "converged on the step norm (stol 0.5)")
    st.petsc_options["snes_stol"] = 1e-8
    # boundary value, no null space
    sb, Pb = stokes_on(box(), nullspace=False)
    solve(sb, "driven lid, first", zero_init_guess=True)
    Pb["ub"].sym = 1.0
    solve(sb, "driven lid, wall speed 0 -> 1")
    Pb["ub"].sym = 2.0
    solve(sb, "driven lid, wall speed 1 -> 2")
    for ls in ("bt", "basic", "l2", "cp", "nleqerr"):
        try:
            sl, Pl = stokes_on(box(), ls=ls)
            solve(sl, f"line search {ls}", zero_init_guess=True)
            Pl["eta"].sym = 5.0e3
            solve(sl, f"line search {ls}, after change")
        except Exception as e:
            print("ROW", json.dumps(dict(label=f"line search {ls}", error=repr(e)[:200])), flush=True)
    # adjoint, then solve again
    m = box()
    sa, Pa = stokes_on(m)
    solve(sa, "adjoint case, first", zero_init_guess=True)
    try:
        J = sa.u.sym[0] ** 2 + sa.u.sym[1] ** 2
        sa.gradient(J, parameters=(Pa["eta"],))
        print("adjoint done", flush=True)
    except Exception as e:
        print("adjoint error", repr(e)[:200], flush=True)
    solve(sa, "after adjoint, solve again (no change)")
    Pa["f"].sym = 2.0
    solve(sa, "after adjoint, body force x2")
    # second solver on the same fields and mesh
    sA, PA = stokes_on(m)
    sB, PB = stokes_on(m, v=sA.u, p=sA.p, jump=1.0e2)
    solve(sA, "two solvers: A first", zero_init_guess=True)
    solve(sB, "two solvers: B on A's fields")
    solve(sA, "two solvers: A again")
    # a second solver on other fields between two of A's solves
    sC, PC = stokes_on(m, jump=10.0)
    solve(sC, "two solvers: C on its own fields", zero_init_guess=True)
    solve(sA, "two solvers: A after C")

elif GROUP == "nonlinear":
    # a viscosity of the velocity itself: not skipped, several Newton steps
    for ls in ("bt", "basic", "cp", "l2"):
        st, P = stokes_on(box(), ls=ls)
        st.constitutive_model.Parameters.shear_viscosity_0 = 1.0 + P["eta"] * (st.u.sym[0] ** 2 + st.u.sym[1] ** 2)
        P["eta"].sym = 1.0e3
        P["f"].sym = 30.0
        st.tolerance = 1.0e-5
        st.petsc_options["snes_max_it"] = 40
        solve(st, f"velocity-dependent viscosity, {ls}", zero_init_guess=True)
        P["f"].sym = 45.0
        solve(st, f"velocity-dependent viscosity, {ls}, force x1.5")
        st.tolerance = 1.0e-2
        P["eta"].sym = 2.0e3
        solve(st, f"velocity-dependent viscosity, {ls}, loose tolerance")

elif GROUP == "mass":
    m = box()
    st, P = stokes_on(m)
    solve(st, "first", zero_init_guess=True)
    X0 = np.asarray(m.X.coords).copy()
    new = X0.copy(); new[:, 1] = new[:, 1] + 0.05 * np.sin(np.pi * new[:, 0]) * new[:, 1]
    m.deform(new)
    solve(st, "after mesh.deform")
    # smoothing mover
    try:
        from underworld3.meshing.smoothing.api import smooth_mesh_interior
        smooth_mesh_interior(m)
        solve(st, "after smooth_mesh_interior")
    except Exception as e:
        print("smooth error", repr(e)[:300], flush=True)
    # a write through mesh.X.coords
    try:
        c = m.X.coords
        t0 = m._topology_version
        c[:, 0] = c[:, 0] * 1.0     # no-op write first
        c[:, 1] = c[:, 1] * 0.9
        print("X.coords write: topology", t0, "->", m._topology_version,
              "max y", float(np.asarray(m.X.coords)[:, 1].max()), flush=True)
        solve(st, "after a write to mesh.X.coords")
    except Exception as e:
        print("X.coords write refused:", repr(e)[:300], flush=True)
    # a direct write to the DM's coordinates (not an API path)
    dm = m.dm
    cl = dm.getCoordinatesLocal()
    a = cl.getArray().reshape(-1, m.cdim).copy()
    a[:, 0] *= 1.5
    t0 = m._topology_version
    cl2 = cl.duplicate(); cl2.setArray(a.ravel()); dm.setCoordinatesLocal(cl2)
    print("direct DM write: topology", t0, "->", m._topology_version, flush=True)
    solve(st, "after a direct DM coordinate write (x * 1.5)")
    st.is_setup = False
    solve(st, "direct DM write, then is_setup = False")
    # mmpde mover, if it runs on this box
    try:
        m2 = box()
        s2, P2 = stokes_on(m2)
        solve(s2, "mmpde case, first", zero_init_guess=True)
        from underworld3.meshing.smoothing import mmpde
        fn = [getattr(mmpde, n) for n in dir(mmpde) if n.startswith("mmpde") and callable(getattr(mmpde, n))]
        print("mmpde candidates", [f.__name__ for f in fn], flush=True)
    except Exception as e:
        print("mmpde error", repr(e)[:300], flush=True)

elif GROUP == "free_surface":
    L, H, res = 1.0, 0.25, 20
    mesh = uw.meshing.UnstructuredSimplexBox(minCoords=(0.0, 0.0), maxCoords=(L, H), cellSize=L / res, qdegree=3)
    x, y = mesh.X
    yhat = sympy.Matrix([[0, 1]])
    phi = uw.discretisation.MeshVariable("phi", mesh, vtype=uw.VarType.SCALAR, degree=3, continuous=True)
    phi.array[:, 0, 0] = np.asarray(uw.function.evaluate(sympy.sqrt((x - 0.5) ** 2 + (y - 0.107) ** 2) - 0.0179, phi.coords)).flatten()
    eps = 0.7 * (L / res)
    buoy = 0.5 * (1.0 - sympy.tanh(phi.sym[0] / eps))
    stokes = uw.systems.Stokes(mesh)
    stokes.constitutive_model = uw.constitutive_models.ViscousFlowModel
    stokes.constitutive_model.Parameters.shear_viscosity_0 = sympy.Piecewise((100.0, y > 0.2), (1.0, True))
    stokes.bodyforce = (30.3 * buoy - 1000.0) * yhat
    stokes.add_essential_bc((0.0, 0.0), "Bottom")
    stokes.add_rotated_freeslip_bc(0.0, "Left")
    stokes.add_rotated_freeslip_bc(0.0, "Right")
    stokes.petsc_options["snes_type"] = "newtonls"
    stokes.tolerance = 1.0e-4
    fs = uw.systems.FreeSurface(stokes, "Top", buoyancy_scale=1000.0, composition=phi, conserve=buoy,
                                driving_buoyancy=30.3 * buoy * yhat)
    for k in range(3):
        fs.solve()
        check(stokes, f"free surface step {k}, after solve")
        fs.advance(1.0)
        print("advanced; topology", mesh._topology_version, flush=True)
    fs.solve()
    check(stokes, "free surface, after the last advance")

print("SUMMARY", json.dumps(ROWS, default=str), flush=True)
