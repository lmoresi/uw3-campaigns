"""Crustal thickening of a thin viscous sheet against a rigid indenter, in the
indenter's frame, with the thickness carried either as a mesh field or on a swarm.

A non-dimensional rigid indenter in a thin viscous sheet, written on a fixed Eulerian
box that moves with the indenter. This is NOT the Houseman & England (1986) problem:
theirs has a fixed north edge and a domain that shortens as the indenter advances,
and this box matches it only at one instant. The box length is a parameter of this
problem (the peak thickness depends on it), not a far-field distance to converge.
The boundary conditions:

* the indenter face (the middle of the south edge) is at rest, u = 0, so no crust
  crosses it;
* the north edge carries the far field towards the indenter, u = (0, -U0), and crust
  enters there with S = 1;
* the south edge beside the indenter moves away at u = (0, -U0) (the far field
  passing the indenter), an outflow; a tanh taper joins it to the face;
* the side walls are free slip, u_x = 0.

In the frame of the far field these are the velocities of the fixed-wall driver
(indenter_thickening.py) minus U0 in y. The difference is what the box means: here the
north edge stays a fixed distance ahead of the indenter (uw_length).

uw_frame wall gives the fixed-wall boundary conditions instead, for the frame check
only: at the first step, with S = 1 everywhere, u(indenter) + U0 y must equal
u(wall) to solver tolerance. Each run writes its first-step velocity on a grid.

Thickness transport, dS/dt + u.grad S = -S div u:
* mesh: semi-Lagrangian advection-diffusion of a P2 field, S = 1 held on the north
  (inflow) edge;
* swarm: S on particles, S -> S exp(-div u dt) along each path, cells refilled after
  advection, new particles in the inflow strip along the north edge given S = 1.
"""
import numpy as np
import sympy
import underworld3 as uw

params = uw.Params(
    uw_carrier=uw.Param("mesh", description="thickness carrier: mesh | swarm"),
    uw_frame=uw.Param("indenter", description="indenter (the runs) | wall (frame check only)"),
    uw_n=uw.Param(1.0, description="power-law exponent n (viscosity ~ edot^(1/n - 1))"),
    uw_argand=uw.Param(1.0, description="Argand number Ar"),
    uw_cell=uw.Param(0.05, description="mesh cell size"),
    uw_length=uw.Param(1.0, description="box length, north edge to indenter face"),
    uw_tend=uw.Param(0.5, description="end time (indenter advance U0 t)"),
    uw_cfl=uw.Param(0.5, description="time step, as a fraction of cell size over the peak speed"),
    uw_kappa=uw.Param(1.0e-4, description="mesh carrier: diffusivity of S (numerical, small)"),
    uw_monotone=uw.Param("clamp", description="mesh carrier: trace-back bounding none | clamp | pick"),
    uw_fill=uw.Param(3, description="swarm carrier: populate lattice degree"),
    uw_eps=uw.Param(1.0e-3, description="strain-rate floor: the power law reads sqrt(edot^2 + eps^2)"),
    uw_taper=uw.Param(0.2, description="width of the indenter's tanh edges (resolve it: several cells)"),
    uw_proxy_degree=uw.Param(2, description="swarm carrier: proxy degree"),
    uw_proxy_sampling=uw.Param("reconstruct", description="swarm carrier: reconstruct | nearest"),
    uw_proxy_order=uw.Param(1, description="swarm carrier: nodal proxy order, 1 linear fit | 0 bounded weights"),
    uw_tol=uw.Param(1.0e-6, description="sheet tolerance: the solve stops at ||F|| < tol ||F(0)||"),
    uw_outflow_delete=uw.Param(1, description="swarm carrier: 1 deletes particles that cross the south edge; 0 lets the box snap them back onto it"),
    uw_out=uw.Param("frame", description="output file prefix"),
)

CARRIER = str(params.uw_carrier)
FRAME = str(params.uw_frame)
assert CARRIER in ("mesh", "swarm") and FRAME in ("indenter", "wall")
N_POWER = float(params.uw_n)
ARGAND = float(params.uw_argand)
CELL = float(params.uw_cell)
WIDTH, LENGTH = 2.0, float(params.uw_length)
U0 = 1.0
INDENTER_HALF_WIDTH = 0.5
EDGE_SHARPNESS = float(params.uw_taper)
OUT = str(params.uw_out)

mesh = uw.meshing.UnstructuredSimplexBox(
    minCoords=(0.0, 0.0), maxCoords=(WIDTH, LENGTH), cellSize=CELL, qdegree=3)
x, y = mesh.X

if CARRIER == "mesh":
    S_field = uw.discretisation.MeshVariable("S", mesh, 1, degree=2)
    S_field.array[...] = 1.0
    S_sym = S_field.sym[0]
else:
    swarm = uw.swarm.Swarm(mesh)
    S_part = uw.swarm.SwarmVariable("S", swarm, 1, proxy_degree=int(params.uw_proxy_degree),
                                    proxy_sampling=str(params.uw_proxy_sampling),
                                    proxy_order=int(params.uw_proxy_order))
    swarm.populate(fill_param=int(params.uw_fill))
    S_part.data[:, 0] = 1.0
    S_sym = S_part.sym[0]          # the nodal reconstruction the sheet reads

sheet = uw.systems.ThinSheet(mesh)
sheet.constitutive_model = uw.constitutive_models.ViscousFlowModel
edot = sheet.Unknowns.Einv2
EPS = float(params.uw_eps)
sheet.constitutive_model.Parameters.shear_viscosity_0 = (
    sympy.sqrt(edot ** 2 + EPS ** 2) ** (1 / N_POWER - 1))
sheet.thickness = S_sym
Gamma = ARGAND * S_sym ** 2 / 2    # depth-integrated lithostatic stress difference
sheet.bodyforce = sympy.Matrix([[-Gamma.diff(x) / S_sym, -Gamma.diff(y) / S_sym]])
sheet.tolerance = float(params.uw_tol)

centre = WIDTH / 2
profile = (sympy.tanh((x - centre + INDENTER_HALF_WIDTH) / EDGE_SHARPNESS)
           - sympy.tanh((x - centre - INDENTER_HALF_WIDTH) / EDGE_SHARPNESS)) / 2
shift = U0 if FRAME == "indenter" else 0.0      # subtract the indenter's velocity
sheet.add_essential_bc([0, U0 * profile - shift], "Bottom")
sheet.add_essential_bc([0, -shift], "Top")
sheet.add_essential_bc([0, None], "Left")
sheet.add_essential_bc([0, None], "Right")

if CARRIER == "mesh":
    monotone = None if str(params.uw_monotone) == "none" else str(params.uw_monotone)
    transport = uw.systems.AdvDiffusionSLCN(mesh, u_Field=S_field, V_fn=sheet.u,
                                            monotone_mode=monotone)
    transport.constitutive_model = uw.constitutive_models.DiffusionModel
    transport.constitutive_model.Parameters.diffusivity = float(params.uw_kappa)
    transport.f = -S_sym * mesh.vector.divergence(sheet.u.sym)
    if FRAME == "indenter":
        transport.add_dirichlet_bc(1.0, "Top")     # the inflow datum
else:
    divergence = mesh.vector.divergence(sheet.u.sym)
    if int(params.uw_outflow_delete):
        # A box mesh returns points that leave onto its wall (return_coords_to_bounds),
        # which is right at a closed wall. At the outflow (south) edge they must leave:
        # snapped back they pile up on the edge, keep thinning there, and spoil the
        # budget (-2 % over the run). Clamp the sides and the north edge as before and
        # leave points below the south edge outside, so advection deletes them.
        def _bounds_with_outflow(coords):
            coords[:, 0] = np.clip(coords[:, 0], 0.0, WIDTH)
            coords[:, 1] = np.minimum(coords[:, 1], LENGTH)
            return coords
        mesh.return_coords_to_bounds = _bounds_with_outflow
    INFLOW_STRIP = 2 * CELL

area = WIDTH * LENGTH
volume = uw.maths.Integral(mesh, S_sym)
volume0 = float(volume.evaluate())
NBX, NBY = int(round(WIDTH / CELL)), int(round(LENGTH / CELL))
BIN_AREA = (WIDTH / NBX) * (LENGTH / NBY)


def _bins(coords, weights=None):
    rng = [[0.0, WIDTH], [0.0, LENGTH]]
    h, _, _ = np.histogram2d(coords[:, 0], coords[:, 1], bins=[NBX, NBY], range=rng, weights=weights)
    return h


def particle_total():
    """total S from the particles alone (bin mean times bin area), independent of the
    proxy; and the number of empty bins (counted, not filled)"""
    c = np.asarray(swarm.coords)
    tot, cnt = _bins(c, S_part.data[:, 0]), _bins(c)
    full = cnt > 0
    return float((tot[full] / cnt[full]).sum() * BIN_AREA), int((~full).sum())


def particle_area(coords):
    """area per particle: its bin's area over the bin's particle count"""
    cnt = _bins(coords)
    ix = np.clip((coords[:, 0] / WIDTH * NBX).astype(int), 0, NBX - 1)
    iy = np.clip((coords[:, 1] / LENGTH * NBY).astype(int), 0, NBY - 1)
    return BIN_AREA / cnt[ix, iy]


edge_x = np.linspace(0.0, WIDTH, 2001)
north_pts = np.column_stack([edge_x, np.full_like(edge_x, LENGTH - 1.0e-9)])
south_pts = np.column_stack([edge_x, np.full_like(edge_x, 1.0e-9)])


def edge_fluxes():
    """(in, out): crust entering through the north edge, -int S u_y, and leaving
    through the south edge, -int S u_y (the side walls hold u_x = 0). In the wall
    frame 'out' is negative: the indenter pushes crust in through the south."""
    f = S_sym * sheet.u.sym[1]
    north = np.asarray(uw.function.evaluate(f, north_pts)).ravel()
    south = np.asarray(uw.function.evaluate(f, south_pts)).ravel()
    return -float(np.trapezoid(north, edge_x)), -float(np.trapezoid(south, edge_x))


gx, gy = np.meshgrid(np.linspace(0.01, WIDTH - 0.01, 199),
                     np.linspace(0.005, LENGTH - 0.005, int(round(100 * LENGTH)) - 1))
grid = np.column_stack([gx.ravel(), gy.ravel()])


def sample(expr, ncomp=1):
    v = np.asarray(uw.function.evaluate(expr, grid)).reshape(-1, ncomp)
    return v.reshape(gx.shape) if ncomp == 1 else v


time, cum_in, cum_out = 0.0, 0.0, 0.0
cum_out_particles = 0.0
if CARRIER == "swarm":
    ptotal0, _ = particle_total()
history = []
step = 0
TEND = float(params.uw_tend)
while time < TEND - 1.0e-12:
    sheet.solve(zero_init_guess=(step == 0))
    nl_its = int(sheet.snes.getIterationNumber())
    lin_its = int(sheet.snes.getLinearSolveIterations())
    reason = int(sheet.snes.getConvergedReason())
    f_zero = float(sheet._convergence_reference["F_0"])   # ||F(0)||, the cold-start residual
    f_final = float(sheet.snes.getFunctionNorm())
    if reason < 0:
        uw.pprint(f"WARNING step {step}: the sheet solve diverged, reason {reason}")
    if step == 0:
        u0 = sample(sheet.u.sym, 2)
        if uw.mpi.rank == 0:
            np.savez(f"{OUT}_u0.npz", x=gx, y=gy, ux=u0[:, 0].reshape(gx.shape),
                     uy=u0[:, 1].reshape(gx.shape), frame=FRAME, U0=U0)
    speed = np.sqrt((np.asarray(sheet.u.data) ** 2).sum(axis=1)).max()
    speed = uw.mpi.comm.allreduce(speed, op=uw.MPI.MAX)
    dt = min(float(params.uw_cfl) * CELL / max(speed, 1.0e-12), TEND - time)
    in_before, out_before = edge_fluxes()

    if CARRIER == "mesh":
        transport.solve(timestep=dt)
        added = 0
    else:
        coords = np.asarray(swarm._particle_coordinates.data)
        div_u = np.asarray(uw.function.evaluate(divergence, coords)).ravel()
        S_part.data[:, 0] = S_part.data[:, 0] * np.exp(-div_u * dt)
        pc = np.asarray(swarm.coords)
        uy_p = np.asarray(uw.function.evaluate(sheet.u.sym[1], pc)).ravel()
        leaving = pc[:, 1] + uy_p * dt < 0.0       # crossing the south edge this step
        cum_out_particles += float((S_part.data[:, 0] * particle_area(pc))[leaving].sum())
        swarm.advection(sheet.u.sym, dt, order=2)
        added, _removed = swarm.repopulate()
        if added and FRAME == "indenter":
            new_y = np.asarray(swarm._particle_coordinates.data)[-added:, 1]
            values = S_part.data[-added:, 0].copy()
            values[new_y > LENGTH - INFLOW_STRIP] = 1.0
            S_part.data[-added:, 0] = values

    in_after, out_after = edge_fluxes()
    cum_in += 0.5 * (in_before + in_after) * dt
    cum_out += 0.5 * (out_before + out_after) * dt
    time += dt
    vol = float(volume.evaluate())
    # mass balance: change in the integral of S against (in - out), relative to the
    # crust that came in
    imbalance = (vol - volume0 - (cum_in - cum_out)) / max(abs(cum_in), abs(cum_out), 1.0e-30)
    history.append((step, time, vol / area, speed, cum_in, cum_out, imbalance, nl_its, lin_its, reason,
                    f_zero, f_final, f_final / max(f_zero, 1.0e-300)))
    uw.pprint(f"step {step:3d}  t {time:.4f}  mean S {vol / area:.5f}  |u| max {speed:.3f}  "
              f"in {cum_in:.5f}  out {cum_out:.5f}  imbalance {imbalance:+.2e}  newton {nl_its} linear {lin_its} reason {reason}"
              f"  |F|/|F(0)| {f_final / max(f_zero, 1.0e-300):.2e} (|F(0)| {f_zero:.3e})"
              + (f"  particles +{added}" if CARRIER == "swarm" else ""))
    if CARRIER == "swarm":
        ptot, nempty = particle_total()
        uw.pprint(f"    budget: total S proxy {vol:.5f}  particles {ptot:.5f} (empty bins {nempty}); "
                  f"start + in - out: proxy {volume0 + cum_in - cum_out:.5f}  particles "
                  f"{ptotal0 + cum_in - cum_out:.5f}; outflow edge flux {cum_out:.5f}  "
                  f"particles leaving {cum_out_particles:.5f}")
    step += 1

s_grid = sample(S_sym)
u_grid = sample(sheet.u.sym, 2)
if uw.mpi.rank == 0:
    np.savetxt(f"{OUT}_history.txt", np.array(history),
               header="step time S_mean u_max cum_in cum_out mass_imbalance newton_its linear_its reason F0 F_final F_final_over_F0")
    k = np.unravel_index(np.argmax(s_grid), s_grid.shape)
    print(f"PEAK S {s_grid[k]:.4f} at x {gx[k]:.3f} y {gy[k]:.3f}; grid min "
          f"{s_grid.min():.4f}; t {time:.4f}; imbalance {history[-1][6]:+.2e}", flush=True)
    np.savez(f"{OUT}_fields.npz", x=gx, y=gy, S=s_grid,
             ux=u_grid[:, 0].reshape(gx.shape), uy=u_grid[:, 1].reshape(gx.shape),
             n=N_POWER, argand=ARGAND, time=time)
