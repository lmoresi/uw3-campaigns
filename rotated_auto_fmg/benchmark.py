"""Rotated free-slip Stokes: geometric FMG on the mesh's own levels against GAMG.

One run builds one mesh and solves the same problem with each arm in turn:

  gamg    preconditioner="gamg" (what a refined mesh got before automatic FMG)
  auto    the default preconditioner (automatic FMG on a build that has it)
  manual  the levels registered by hand with custom_mg.set_custom_fmg
  lu      MUMPS direct solve of the rotated system (solver._rotated_use_lu),
          the reference where GAMG does not converge in its iteration caps

and reports, for each arm: converged or not; outer iterations; the velocity
and pressure sub-solve iterations, summed over every application (vel_solo =
the two standalone velocity solves per outer iteration, vel_inner = those
inside the Schur solve, pres = the Schur solve; each as its/solves); wall time,
split into setup (everything but the factorisation's three solves; pcsetup is
its PCSetUp part), time per velocity iteration and Schur time, from a PETSc
log stage per solve; and the velocity and pressure difference from the first arm in
global norms (the solver removes the rigid rotation; the pressure difference
has its integral mean taken out, since the direct arm pins one pressure value). With deform=1 the mesh is then moved and each arm's SAME solver
solves again, which tests that the levels follow and the transfers are rebuilt.

An untimed warm-up solve runs first, so the first timed arm does not carry
the JIT compile. Peak memory: run one arm per process with no warm-up
(arms=gamg warm=0, arms=auto warm=0) and read the MEM line; it is the largest
resident set over the ranks.

Parameters (PETSc options, -uw_<name> value):
  geom      annulus | shell | box2 | box3
  cell      coarse cell size
  refine    refinement levels (1, 2)
  eta       viscosity contrast (1 = constant)
  contrast  smooth | jump
  law       viscous | vp
  tauy      yield stress for law=vp
  deform    0 | 1
  tol       solver tolerance
  arms      comma list of gamg, auto, manual, lu (the first is the reference)
  warm      1 = an untimed warm-up solve first (0 for memory runs)
"""

import ctypes
import os
import re
import resource
import sys
import time

import numpy as np
import sympy

import underworld3 as uw
from petsc4py import PETSc
from underworld3.utilities import custom_mg

PETSc.Log.begin()        # the per-solve stages below need the default log

params = uw.Params(
    uw_geom=uw.Param("annulus", "annulus | shell | box2 | box3"),
    uw_cell=uw.Param(0.1, "coarse cell size"),
    uw_refine=uw.Param(1, "refinement levels"),
    uw_eta=uw.Param(1.0, "viscosity contrast"),
    uw_contrast=uw.Param("smooth", "smooth | jump"),
    uw_law=uw.Param("viscous", "viscous | vp"),
    uw_tauy=uw.Param(1.0, "yield stress for law=vp"),
    uw_deform=uw.Param(0, "move the mesh and solve again"),
    uw_tol=uw.Param(1.0e-8, "solver tolerance (0 = the library default)"),
    uw_arms=uw.Param("gamg,auto", "arms, the first is the reference"),
    uw_warm=uw.Param(1, "an untimed warm-up solve first (0 for memory runs)"),
)
geom = str(params.uw_geom)
cell = float(params.uw_cell)
refine = int(params.uw_refine)
eta_c = float(params.uw_eta)
contrast = str(params.uw_contrast)
law = str(params.uw_law)
tauy = float(params.uw_tauy)
deform = int(params.uw_deform)
tol = float(params.uw_tol)
arms = [a.strip() for a in str(params.uw_arms).split(",") if a.strip()]
warm = int(params.uw_warm)

RI, RO = 0.55, 1.0
if geom == "annulus":
    mesh = uw.meshing.Annulus(radiusInner=RI, radiusOuter=RO, cellSize=cell,
                              refinement=refine, qdegree=3)
elif geom == "shell":
    mesh = uw.meshing.SphericalShell(radiusInner=RI, radiusOuter=RO, cellSize=cell,
                                     refinement=refine, qdegree=3)
elif geom == "box2":
    mesh = uw.meshing.UnstructuredSimplexBox(minCoords=(0.0, 0.0), maxCoords=(1.0, 1.0),
                                             cellSize=cell, refinement=refine, qdegree=3)
elif geom == "box3":
    mesh = uw.meshing.UnstructuredSimplexBox(minCoords=(0.0, 0.0, 0.0),
                                             maxCoords=(1.0, 1.0, 1.0),
                                             cellSize=cell, refinement=refine, qdegree=3)
else:
    raise SystemExit(f"unknown geom {geom}")

dim = mesh.dim
X = mesh.X
curved = geom in ("annulus", "shell")
if curved:
    r = sympy.sqrt(sum(c**2 for c in X))
    rhat = sympy.Matrix([[c / r for c in X]])
    s01 = (r - RI) / (RO - RI)                    # 0 at the inner wall, 1 at the outer
    if dim == 2:
        th = sympy.atan2(X[1], X[0])
        rho = sympy.cos(3 * th) * sympy.sin(sympy.pi * s01)
    else:
        rho = (3 * X[2]**2 / r**2 - 1) * sympy.sin(sympy.pi * s01) + X[0] * X[1] / r**2
    force = -rho * rhat
    coord = s01
else:
    up = sympy.Matrix([[0] * (dim - 1) + [1]])
    rho = sympy.sin(sympy.pi * X[0]) * sympy.cos(sympy.pi * X[dim - 1])
    if dim == 3:
        rho = rho * sympy.cos(sympy.pi * X[1])
    force = -rho * up
    coord = X[0]

# viscosity: a contrast of eta_c across the domain, smooth (tanh) or a jump
if eta_c == 1.0:
    eta = sympy.Integer(1)
elif contrast == "smooth":
    eta = sympy.exp(sympy.log(eta_c) * (1 + sympy.tanh((coord - 0.5) / 0.1)) / 2)
else:
    eta = sympy.Piecewise((eta_c, coord > 0.5), (1.0, True))


def stokes(arm):
    v = uw.discretisation.MeshVariable(f"V_{arm}", mesh, dim, degree=2)
    p = uw.discretisation.MeshVariable(f"P_{arm}", mesh, 1, degree=1, continuous=True)
    s = uw.systems.Stokes(mesh, velocityField=v, pressureField=p)
    if law == "vp":
        s.constitutive_model = uw.constitutive_models.ViscoPlasticFlowModel
        s.constitutive_model.Parameters.shear_viscosity_0 = eta
        s.constitutive_model.Parameters.yield_stress = tauy
    else:
        s.constitutive_model = uw.constitutive_models.ViscousFlowModel
        s.constitutive_model.Parameters.shear_viscosity_0 = eta
        s.petsc_options["snes_type"] = "ksponly"
    s.saddle_preconditioner = 1.0 / eta
    s.bodyforce = force
    if curved:
        names = ("Lower", "Upper")
        for b in names:
            s.add_rotated_freeslip_bc(0, b, normal=rhat)
    else:
        names = ("Left", "Right", "Bottom", "Top") + (("Front", "Back") if dim == 3 else ())
        for b in names:
            s.add_rotated_freeslip_bc(0, b)
    s.petsc_use_pressure_nullspace = True
    if tol > 0:                      # tol=0 keeps the library default
        s.tolerance = tol
    if arm == "gamg":
        s.preconditioner = "gamg"
    elif arm == "manual":
        custom_mg.set_custom_fmg(s, mesh.multigrid_levels[:-1], field_id=0)
    elif arm == "lu":
        s._rotated_use_lu = True     # MUMPS direct solve: the reference where GAMG stalls
    return s, v, p


_EVENTS = ("PCSetUp", "KSPSolve", "KSPSolve_FS_0", "KSPSolve_FS_Schu", "KSPSolve_FS_Low")
# "solve converged due to ..." and "solve did not converge due to ..." alike
_LINE = re.compile(r"Linear (rotfs\d+_fieldsplit_(vel|pres)_) solve .*? due to \S+ iterations (\d+)")


def _petsc_stdout_to(path):
    """Send C-level stdout to a file (PETSc's converged-reason lines); return a restore()."""
    sys.stdout.flush()
    libc = ctypes.CDLL(None)
    libc.fflush(None)
    saved = os.dup(1)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o644)
    os.dup2(fd, 1)
    os.close(fd)

    def restore():
        sys.stdout.flush()
        libc.fflush(None)
        os.dup2(saved, 1)
        os.close(saved)
    return restore


def _split_counts(lines):
    """Velocity and pressure sub-solve iterations from the converged-reason lines.

    The rotated solve is a full Schur factorisation: per outer iteration, one
    velocity solve (KSPSolve_FS_0), the Schur solve with one velocity solve per
    Schur matrix product (the inner ones), then one velocity solve
    (KSPSolve_FS_Low). The two standalone solves give the time per velocity
    iteration; the inner ones are part of the Schur time.
    """
    out = dict(vel_solo=0, vel_solo_n=0, vel_inner=0, vel_inner_n=0, pres=0, pres_n=0)
    expect = "first"
    for m in (_LINE.search(x) for x in lines):
        if not m:
            continue
        its = int(m.group(3))
        if m.group(2) == "pres":
            out["pres"] += its
            out["pres_n"] += 1
            expect = "low"
        elif expect == "inner":
            out["vel_inner"] += its
            out["vel_inner_n"] += 1
        else:
            out["vel_solo"] += its
            out["vel_solo_n"] += 1
            expect = "inner" if expect == "first" else "first"
    return out


def solve(s, label):
    """One timed solve, with its setup and cycle times and the true sub-solve counts.

    Times come from a PETSc log stage for this solve alone (max over ranks):
      setup  = wall time less the three solves of the factorisation (assembly, the
               rotation, the transfers, every PCSetUp)
      pcsetup = the PCSetUp event (part of setup)
      t_vel_it = the standalone velocity solves' time over their iterations
      schur  = the Schur solve, including the velocity solves inside it
    """
    from underworld3.utilities import rotated_bc
    from mpi4py import MPI
    n0 = rotated_bc._ROT_SOLVE_COUNT
    opts = PETSc.Options()
    for n in range(1, n0 + 8):       # every prefix this solve can use or reuse
        for blk in ("vel", "pres"):
            opts[f"rotfs{n}_fieldsplit_{blk}_ksp_converged_reason"] = None
    stage = PETSc.Log.Stage(label)
    path = f"_reason_{label}_{os.getpid()}_{uw.mpi.rank}.txt"   # pid: runs share a directory
    restore = _petsc_stdout_to(path)
    stage.push()
    t0 = time.time()
    try:
        s.solve()
    finally:
        wall = time.time() - t0
        stage.pop()
        restore()
    with open(path) as f:
        lines = f.read().splitlines()
    os.remove(path)
    for x in lines:                                   # pass on anything that is not a count
        if not _LINE.search(x):
            print(x)
    ev = {}
    for e in _EVENTS:
        t = PETSc.Log.Event(e).getPerfInfo(stage.id)["time"]
        ev[e] = uw.mpi.comm.allreduce(t, op=MPI.MAX)
    wall = uw.mpi.comm.allreduce(wall, op=MPI.MAX)
    counts = _split_counts(lines) if uw.mpi.rank == 0 else None
    counts = uw.mpi.comm.bcast(counts, root=0)
    cycle = ev["KSPSolve_FS_0"] + ev["KSPSolve_FS_Schu"] + ev["KSPSolve_FS_Low"]
    solo_t = ev["KSPSolve_FS_0"] + ev["KSPSolve_FS_Low"]
    info = s._rotated_freeslip_info
    return dict(ok=bool(info.get("converged", info.get("ksp_reason", 0) > 0)),
                pc=info.get("velocity_pc") or ("LU" if getattr(s, "_rotated_use_lu", False) else None),
                outer=int(sum(k or 0 for k in (info.get("ksp_its") or [0]))),
                newton=int(info.get("nonlinear_iterations") or 0), wall=wall,
                setup=wall - cycle, pcsetup=ev["PCSetUp"], schur=ev["KSPSolve_FS_Schu"],
                t_vel_it=solo_t / counts["vel_solo"] if counts["vel_solo"] else 0.0,
                **counts)


def diff(a, b, tag):
    """Global relative difference ||a - b|| / ||b|| of two variables on this mesh."""
    d = uw.discretisation.MeshVariable(f"D_{tag}", mesh, a.num_components,
                                       degree=a.degree, continuous=a.continuous)
    d.array[...] = np.asarray(a.array) - np.asarray(b.array)
    if a.num_components == 1:
        # pressure: the direct arm pins one value, the iterative arms remove the
        # mean, so take the difference's integral mean out before measuring it
        d.array[...] -= (uw.maths.Integral(mesh, d.sym[0]).evaluate()
                         / uw.maths.Integral(mesh, 1.0).evaluate())
    nb = b.norm(1)
    nb = float(nb[0] if isinstance(nb, tuple) else nb)
    nd = d.norm(1)
    nd = float(nd[0] if isinstance(nd, tuple) else nd)
    return nd / max(nb, 1e-300)


def peak_rss_mb():
    rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    rss = rss / 2**20 if sys.platform == "darwin" else rss / 2**10
    from mpi4py import MPI
    return uw.mpi.comm.allreduce(rss, op=MPI.MAX)


tag = (f"{geom} cell={cell} refine={refine} eta={eta_c:g} {contrast} {law} "
       f"np={uw.mpi.size} levels={len(mesh.dm_hierarchy or ())}")
uw.pprint(f"CASE {tag}")
# an untimed solve first, so the first timed arm does not carry the JIT compile
if warm:
    # the warm-up uses the automatic arm: a GAMG warm-up on a high-contrast
    # two-refinement mesh ran for days before the first timed solve
    _w = stokes("warmup")
    _w[0].solve()
built = {arm: stokes(arm) for arm in arms}
phases = ["initial"] + (["deformed"] if deform else [])
for phase in phases:
    if phase == "deformed":
        coords = np.asarray(mesh.X.coords)
        if curved:
            rr = np.sqrt((coords**2).sum(axis=1))
            bump = 0.05 * (rr - RI) * (RO - rr) / ((RO - RI) / 2) ** 2
            mesh.deform(coords * (1.0 + bump)[:, None])
        else:
            shift = 0.03 * np.prod(np.sin(np.pi * coords), axis=1)
            moved = coords.copy()
            moved[:, 0] += shift          # zero on every wall, so the walls stay flat
            mesh.deform(moved)
    ref = None
    for arm in arms:
        s, v, p = built[arm]
        r = solve(s, f"{arm}_{phase}")
        if ref is None:
            ref = (v, p)
            dv = dp = 0.0
        else:
            dv = diff(v, ref[0], f"v{arm}{phase}")
            dp = diff(p, ref[1], f"p{arm}{phase}")
        uw.pprint(f"RES {tag} {phase} arm={arm} pc={r['pc']} ok={int(r['ok'])} "
                  f"newton={r['newton']} outer={r['outer']} "
                  f"vel_solo={r['vel_solo']}/{r['vel_solo_n']} "
                  f"vel_inner={r['vel_inner']}/{r['vel_inner_n']} "
                  f"pres={r['pres']}/{r['pres_n']} wall={r['wall']:.2f}s "
                  f"setup={r['setup']:.2f}s pcsetup={r['pcsetup']:.2f}s "
                  f"t_vel_it={1e3 * r['t_vel_it']:.2f}ms schur={r['schur']:.2f}s "
                  f"dv={dv:.2e} dp={dp:.2e}")
uw.pprint(f"MEM {tag} arms={','.join(arms)} peak_rss_mb={peak_rss_mb():.0f}")
