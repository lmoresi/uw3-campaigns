"""Crustal thickening of a thin viscous sheet against a rigid indenter, on a mesh that
shortens with the indenter, with the thickness carried on particles.

All walls are closed and no crust crosses any of them:
* the north edge is fixed, u = 0;
* the south edge beside the indenter is fixed; the indenter segment moves north at
  U0, joined to the fixed parts by a tanh taper, u = (0, U0 profile(x));
* the side walls are free slip, u_x = 0.

The mesh follows the moving south edge and nothing else: each step its nodes take the
analytic map y = y_ref + d(x, t) (1 - y_ref / L0), d = U0 t profile(x), from their
positions at t = 0, through mesh.deform. The topology never changes; the north edge
stays put and the side walls stay vertical. This is not a Lagrangian mesh: the crust
moves through it.

The thickness S lives on particles: S -> S exp(-div u dt) along each path, with the
particle's area a -> a exp(div u dt), so S a is constant per particle and the sum of a
must equal the domain's area. div u is averaged along the step by the trapezoid rule
(second order in dt): the step applies its starting value, and after the next solve
a correction of (div_new - div_old) dt / 2 at the particle's new position; a final solve
closes the last step. Area, the previous div u and a particle index are swarm
variables, so they move with their particles whatever order the swarm keeps. The sheet reads S through the bounded nodal proxy
(proxy_order 0). After each mesh move, particles the moving wall left outside are put
back inside by the mesh's own restore, and counted.

uw_uniform 1 moves the whole south edge (profile = 1): the sheet shortens uniformly
with no lateral flow, and S = L0 / (L0 - U0 t) exactly.

Whether this matches a published indenter calculation is a separate question, not
settled here.
"""
import numpy as np
import sympy
import underworld3 as uw

params = uw.Params(
    uw_n=uw.Param(1.0, description="power-law exponent n (viscosity ~ edot^(1/n - 1))"),
    uw_argand=uw.Param(1.0, description="Argand number Ar"),
    uw_cell=uw.Param(0.05, description="mesh cell size"),
    uw_length=uw.Param(1.5, description="initial box length L0, north edge to the south edge"),
    uw_tend=uw.Param(0.5, description="end time (indenter advance U0 t)"),
    uw_cfl=uw.Param(0.5, description="time step, as a fraction of cell size over the peak speed"),
    uw_eps=uw.Param(1.0e-3, description="strain-rate floor: the power law reads sqrt(edot^2 + eps^2)"),
    uw_taper=uw.Param(0.2, description="width of the indenter's tanh edges"),
    uw_uniform=uw.Param(0, description="1: the whole south edge moves (closed-form check)"),
    uw_fill=uw.Param(3, description="populate lattice degree"),
    uw_proxy_order=uw.Param(0, description="nodal proxy order: 0 bounded weights | 1 linear fit"),
    uw_time_order=uw.Param(2, description="1: div u at the step's start | 2: trapezoid along the step"),
    uw_tol=uw.Param(1.0e-6, description="sheet tolerance: the solve stops at ||F|| < tol ||F(0)||"),
    uw_restore=uw.Param(1, description="1: put particles the moved wall left outside back in | 0: leave them (the solve deletes them; their area is counted)"),
    uw_div=uw.Param("fe", description="fe: div u of the solved velocity | map: exact divergence of the mesh map velocity"),
    uw_out=uw.Param("shortening", description="output file prefix"),
)

N_POWER = float(params.uw_n)
ARGAND = float(params.uw_argand)
CELL = float(params.uw_cell)
WIDTH, L0 = 2.0, float(params.uw_length)
U0 = 1.0
INDENTER_HALF_WIDTH = 0.5
TAPER = float(params.uw_taper)
UNIFORM = bool(int(params.uw_uniform))
OUT = str(params.uw_out)
centre = WIDTH / 2

mesh = uw.meshing.UnstructuredSimplexBox(
    minCoords=(0.0, 0.0), maxCoords=(WIDTH, L0), cellSize=CELL, qdegree=3)
x, y = mesh.X
X_REF = np.asarray(mesh.X.coords).copy()


def profile_np(xx):
    if UNIFORM:
        return np.ones_like(xx)
    return (np.tanh((xx - centre + INDENTER_HALF_WIDTH) / TAPER)
            - np.tanh((xx - centre - INDENTER_HALF_WIDTH) / TAPER)) / 2


def wall(xx, t):
    """the south edge's height at time t"""
    return U0 * t * profile_np(xx)


def mapped_coords(t):
    new = X_REF.copy()
    new[:, 1] = X_REF[:, 1] + wall(X_REF[:, 0], t) * (1.0 - X_REF[:, 1] / L0)
    return new


fine_x = np.linspace(0.0, WIDTH, 20001)


def domain_area(t):
    return WIDTH * L0 - float(np.trapezoid(wall(fine_x, t), fine_x))


swarm = uw.swarm.Swarm(mesh)
S_part = uw.swarm.SwarmVariable("S", swarm, 1, proxy_degree=2,
                                proxy_order=int(params.uw_proxy_order))
A_var = uw.swarm.SwarmVariable("a", swarm, 1, _proxy=False)      # particle area
D_var = uw.swarm.SwarmVariable("div_old", swarm, 1, _proxy=False)  # div u at the step's start
I_var = uw.swarm.SwarmVariable("index", swarm, 1, _proxy=False)    # to detect reordering
swarm.populate(fill_param=int(params.uw_fill))
S_part.data[:, 0] = 1.0
S_sym = S_part.sym[0]

# each particle's area at t = 0 (the box): its bin's area over the bin's count
pc = np.asarray(swarm.coords)
NBX, NBY = int(round(WIDTH / CELL)), int(round(L0 / CELL))
cnt, _, _ = np.histogram2d(pc[:, 0], pc[:, 1], bins=[NBX, NBY], range=[[0, WIDTH], [0, L0]])
ix = np.clip((pc[:, 0] / WIDTH * NBX).astype(int), 0, NBX - 1)
iy = np.clip((pc[:, 1] / L0 * NBY).astype(int), 0, NBY - 1)
A_var.data[:, 0] = (WIDTH / NBX) * (L0 / NBY) / cnt[ix, iy]
I_var.data[:, 0] = np.arange(len(pc), dtype=float)
TIME_ORDER = int(params.uw_time_order)

sheet = uw.systems.ThinSheet(mesh)
sheet.constitutive_model = uw.constitutive_models.ViscousFlowModel
edot = sheet.Unknowns.Einv2
EPS = float(params.uw_eps)
sheet.constitutive_model.Parameters.shear_viscosity_0 = (
    sympy.sqrt(edot ** 2 + EPS ** 2) ** (1 / N_POWER - 1))
sheet.thickness = S_sym
Gamma = ARGAND * S_sym ** 2 / 2
sheet.bodyforce = sympy.Matrix([[-Gamma.diff(x) / S_sym, -Gamma.diff(y) / S_sym]])
sheet.tolerance = float(params.uw_tol)

if UNIFORM:
    profile_sym = sympy.Integer(1)
else:
    profile_sym = (sympy.tanh((x - centre + INDENTER_HALF_WIDTH) / TAPER)
                   - sympy.tanh((x - centre - INDENTER_HALF_WIDTH) / TAPER)) / 2
sheet.add_essential_bc([0, U0 * profile_sym], "Bottom")
sheet.add_essential_bc([0, 0], "Top")
sheet.add_essential_bc([0, None], "Left")
sheet.add_essential_bc([0, None], "Right")

divergence = mesh.vector.divergence(sheet.u.sym)
volume = uw.maths.Integral(mesh, S_sym)
total0 = float(volume.evaluate())
ptotal0 = float((S_part.data[:, 0] * A_var.data[:, 0]).sum())
n0 = len(pc)

gx, gy = np.meshgrid(np.linspace(0.01, WIDTH - 0.01, 199),
                     np.linspace(0.005, L0 - 0.005, int(round(100 * L0)) - 1))
grid0 = np.column_stack([gx.ravel(), gy.ravel()])

time, step, history = 0.0, 0, []
TEND = float(params.uw_tend)
restored_total = 0
reordered_steps = 0
dt_prev = None


RESTORE = bool(int(params.uw_restore))
DIV_MODE = str(params.uw_div)
lost_area, lost_mass, lost_n = 0.0, 0.0, 0
last_a = np.zeros(n0); last_m = np.zeros(n0); counted = np.zeros(n0, bool)
DADT = -U0 * np.trapezoid(profile_np(fine_x), fine_x) if not UNIFORM else -U0 * WIDTH


def div_at(coords, t):
    if DIV_MODE == "map":
        pp = np.ones(len(coords)) if UNIFORM else profile_np(coords[:, 0])
        return -U0 * pp / (L0 - U0 * t * pp)
    return np.asarray(uw.function.evaluate(divergence, coords)).ravel()


def div_at_map(coords, t):
    pp = np.ones(len(coords)) if UNIFORM else profile_np(coords[:, 0])
    return -U0 * pp / (L0 - U0 * t * pp)


def correct_previous_step():
    """the trapezoid's second half for the previous step, from the div u just solved"""
    div_new = div_at(np.asarray(swarm.coords), time)
    if dt_prev is not None and TIME_ORDER == 2:
        half = 0.5 * (div_new - D_var.data[:, 0]) * dt_prev
        S_part.data[:, 0] = S_part.data[:, 0] * np.exp(-half)
        A_var.data[:, 0] = A_var.data[:, 0] * np.exp(half)
    return div_new


while time < TEND - 1.0e-12:
    idx_before = I_var.data[:, 0].copy(); a_before = A_var.data[:, 0].copy(); m_before = (S_part.data[:, 0] * A_var.data[:, 0]).copy()
    sheet.solve(zero_init_guess=(step == 0))
    nl_its = int(sheet.snes.getIterationNumber())
    reason = int(sheet.snes.getConvergedReason())
    f_ratio = float(sheet.snes.getFunctionNorm()) / max(float(sheet._convergence_reference["F_0"]), 1e-300)
    if reason < 0:
        uw.pprint(f"WARNING step {step}: the sheet solve diverged, reason {reason}")
    if step == 0 and uw.mpi.rank == 0:
        u0 = np.asarray(uw.function.evaluate(sheet.u.sym, grid0)).reshape(-1, 2)
        np.savez(f"{OUT}_u0.npz", x=gx, y=gy, ux=u0[:, 0].reshape(gx.shape), uy=u0[:, 1].reshape(gx.shape))
    speed = float(np.sqrt((np.asarray(sheet.u.data) ** 2).sum(axis=1)).max())
    dt = min(float(params.uw_cfl) * CELL / max(speed, 1.0e-12), TEND - time)

    # thicken each particle along its path, track its area, then move it
    if RESTORE and len(np.asarray(swarm.coords)) != n0:
        raise RuntimeError(f"particle count changed: {len(np.asarray(swarm.coords))} against {n0}")
    if RESTORE and np.any(I_var.data[:, 0] != np.arange(n0)):
        reordered_steps += 1
    div_u = correct_previous_step()
    samp = (float((A_var.data[:, 0] * np.asarray(uw.function.evaluate(divergence, np.asarray(swarm.coords))).ravel()).sum()) - DADT) / abs(DADT)
    samp_map = (float((A_var.data[:, 0] * div_at_map(np.asarray(swarm.coords), time)).sum()) - DADT) / abs(DADT)
    S_part.data[:, 0] = S_part.data[:, 0] * np.exp(-div_u * dt)
    A_var.data[:, 0] = A_var.data[:, 0] * np.exp(div_u * dt)
    D_var.data[:, 0] = div_u
    dt_prev = dt
    ids = I_var.data[:, 0].astype(int)
    last_a[ids] = A_var.data[:, 0]; last_m[ids] = S_part.data[:, 0] * A_var.data[:, 0]
    swarm.advection(sheet.u.sym, dt, order=2)

    # move the mesh with the south edge
    time += dt
    mesh.deform(mapped_coords(time))

    # particles the moved wall left outside: put back by the mesh's restore, and count
    pc = np.asarray(swarm.coords).copy()
    back = mesh.return_coords_to_bounds(pc.copy())
    moved = np.any(back != pc, axis=1)
    n_out = int(moved.sum())
    depth_out = float((wall(pc[moved, 0], time) - pc[moved, 1]).max()) if n_out else 0.0
    if n_out and RESTORE:
        swarm.coords = back
        restored_total += n_out
        inside_by = back[moved, 1] - wall(back[moved, 0], time)
        put_at = f"put {inside_by.min():+.1e} to {inside_by.max():+.1e} from the wall"
    else:
        put_at = ""
    pc2 = np.asarray(swarm.coords)
    still_out = int(np.any(mesh.return_coords_to_bounds(pc2.copy()) != pc2, axis=1).sum())

    present = np.zeros(n0, bool); present[I_var.data[:, 0].astype(int)] = True
    newly = (~present) & (~counted)
    counted |= newly
    lost_n += int(newly.sum()); lost_area += float(last_a[newly].sum()); lost_mass += float(last_m[newly].sum())
    total = float(volume.evaluate())
    area_p = A_var.data[:, 0]
    ptotal = float((S_part.data[:, 0] * area_p).sum())
    A_exact = domain_area(time)
    q = mesh.quality()
    s_p = S_part.data[:, 0]
    extra = ""
    if UNIFORM:
        exact = L0 / (L0 - U0 * time)
        extra = (f"  uniform: S particles {s_p.min():.6f}..{s_p.max():.6f} exact {exact:.6f} "
                 f"error {np.abs(s_p - exact).max() / exact:.2e}")
    history.append((step, time, dt, total, ptotal, float(area_p.sum()), A_exact, len(pc2),
                    n_out, depth_out, still_out, q["q_min"], q["angle_max_deg"], q["aspect_max"],
                    nl_its, reason, f_ratio))
    uw.pprint(f"step {step:3d} t {time:.4f} dt {dt:.4f}  total S: proxy {total:.6f} "
              f"({(total - total0) / total0:+.2e})  particles {ptotal:.6f} ({(ptotal - ptotal0) / ptotal0:+.2e})  "
              f"area: particles {area_p.sum():.6f} domain {A_exact:.6f} ({(area_p.sum() - A_exact) / A_exact:+.2e})  "
              f"n {len(pc2)}  outside after move {n_out} (deepest {depth_out:.1e}) {put_at} still out {still_out}  "
              f"q_min {q['q_min']:.3f} angle_max {q['angle_max_deg']:.1f} aspect_max {q['aspect_max']:.2f}  "
              f"newton {nl_its} reason {reason} |F|/|F(0)| {f_ratio:.1e}" + extra)
    uw.pprint(f"   AREA step {step} sum(a div_u)/|dA/dt|-1 fe {samp:+.2e} map {samp_map:+.2e}; lost so far n {lost_n} area {lost_area:.3e} mass {lost_mass:.3e}; area (particles + lost - domain)/domain {(area_p.sum() + lost_area - A_exact) / A_exact:+.2e}")
    step += 1

# close the last step: one more solve for div u at the end positions
sheet.solve(zero_init_guess=False)
correct_previous_step()
present = np.zeros(n0, bool); present[I_var.data[:, 0].astype(int)] = True
newly = (~present) & (~counted); counted |= newly
lost_n += int(newly.sum()); lost_area += float(last_a[newly].sum()); lost_mass += float(last_m[newly].sum())
total = float(volume.evaluate())
ptotal = float((S_part.data[:, 0] * A_var.data[:, 0]).sum())
s_p = S_part.data[:, 0]
closing = (f"after the closing correction: total S proxy {(total - total0) / total0:+.2e} particles "
           f"{(ptotal - ptotal0) / ptotal0:+.2e}; area particles {A_var.data[:, 0].sum():.6f} domain "
           f"{domain_area(time):.6f} ({(A_var.data[:, 0].sum() - domain_area(time)) / domain_area(time):+.2e}); "
           f"steps with particles reordered {reordered_steps}; lost n {lost_n} area {lost_area:.3e} mass {lost_mass:.3e}; "
           f"area with lost {(A_var.data[:, 0].sum() + lost_area - domain_area(time)) / domain_area(time):+.2e}")
if UNIFORM:
    exact = L0 / (L0 - U0 * time)
    closing += f"; uniform: S {s_p.min():.6f}..{s_p.max():.6f} exact {exact:.6f} error {np.abs(s_p - exact).max() / exact:.2e}"
uw.pprint("FINAL " + closing)

if uw.mpi.rank == 0:
    np.savetxt(f"{OUT}_history.txt", np.array(history),
               header="step time dt total_proxy total_particles area_particles area_domain n_particles "
                      "n_outside_after_move deepest still_outside q_min angle_max aspect_max newton reason F_ratio")
    inside = gy > wall(gx, time) + 0.002
    pts = np.column_stack([gx[inside], gy[inside]])
    s_grid = np.full(gx.shape, np.nan)
    s_grid[inside] = np.asarray(uw.function.evaluate(S_sym, pts)).ravel()
    k = np.unravel_index(np.nanargmax(s_grid), s_grid.shape)
    print(f"PEAK S {s_grid[k]:.4f} at x {gx[k]:.3f} y {gy[k]:.3f} (wall there {wall(gx[k], time):.3f}); "
          f"t {time:.4f}; total S change: proxy {(total - total0) / total0:+.2e} particles "
          f"{(ptotal - ptotal0) / ptotal0:+.2e}; restored after moves {restored_total}", flush=True)
    np.savez(f"{OUT}_fields.npz", x=gx, y=gy, S=s_grid, n=N_POWER, argand=ARGAND, time=time)
