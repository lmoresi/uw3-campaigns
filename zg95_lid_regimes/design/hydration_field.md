# A hydration field for the slab workbench (design note, draft 4)

K1 kaiju science, 17 Dec 2026. For Louis. Draft 2 folded in the hub's review (positivity, time step, budget); draft 3 its
second (no re-absorption, the random walk's drift, accumulation under the plate); draft 4 the sub-steps of the walk and
its drift.

Louis, 17 Dec: "introduce a hydration field which we could allow to have a flux term from the slab and a variable
diffusivity that would allow more rapid movement at high T and potentially vertical advection within the asthenosphere.
That might be an independent way to produce the weak corner but not one which imposes itself on the geometry."

## 1. Purpose

A weak mantle wedge that comes from where water goes, not from a region we draw. Billen (2008, Ann. Rev. Earth
Planet. Sci.) attributes wedge weakness mainly to water from the dehydrating slab ("probably plays a primary role in
reducing the viscosity of the mantle wedge", p. 344), sketches it as a band just above the slab under the arc (Fig. 7),
and gives about 10^18 against 10^20 Pa s (a factor of ~0.01). She cites Arcay et al. (2005, 2006) for models in which the
weak region grows from slab dehydration. The geometry must emerge from the source, the flow and the transport.

## 2. Carrier: water particles, not a mesh field

The obvious form is a mesh field H solved like T. Its risk is the one the damage already met: an SUPG-advected mesh field
with a sharp source undershot and made the streaky wedge fan (damage mode 0). H has a sharp source at the slab top and a
percolation front, the same case. So the water is carried the way the damage now is:

- Water is a swarm of water particles, each carrying a mass m_p (released water, in units of h_0 x crust area).
- Each step they move with v + w(T) r_hat (the mantle velocity plus the upward percolation velocity, section 4), by
  the library's swarm advection. The percolation is a property of the water, so the water swarm moves relative to the
  rock; the crust markers do not.
- Diffusion, where wanted, is a random walk with drift: each particle moves by grad(kappa_H) dt plus a Gaussian step of
  standard deviation sqrt(2 kappa_H(T) dt) per component. Without the drift the walk solves dH/dt = lap(kappa H), not
  div(kappa grad H), and water piles up where kappa drops: at the T_w switch, the lithosphere's base and the slab's
  halo (the hub, 17 Dec). With it the walk solves the diffusion equation in the form we mean. kappa_H(T) is a smooth
  (tanh) function of T, so grad(kappa) is bounded; it is evaluated at the particle from the T field. This keeps every
  particle's mass positive and conserved, and has no stability limit; but it is only valid if each step is short
  against the kappa structure, so it is sub-stepped (section 5).
- The rheology reads H, the water per unit area at the nodes, from the swarm through the library's lumped projection
  (proxy_sampling="project", the damage's route): each node's H is sum_p m_p N_i(x_p) / int N_i. H >= 0 by construction,
  with no added length.

Section 8 is the mesh-field alternative, kept for comparison in the toy.

## 3. The source: released from the crust markers

The oceanic-crust particles (`ocrust`, already carried with the slab) each carry a bound-water content b_p, set to h_0
when the crust is made at the ridge. Each step, a marker whose temperature is in the dehydration interval releases

    db_p = max(b_p - h_0 * g(T_p), 0),   g(T) = (1 - tanh((T - T_d) / dT_d)) / 2

(g falls from 1 to 0 through T_d), and a water particle of mass db_p x (the marker's crust area) is born at its place.
The clip at 0 means a marker that cools again after releasing (g rises) does not take water back: b_p only falls.
The release follows where the crust actually heats up and moves with the slab's thermal structure; nothing ties it to
the fault line or a chosen depth. (Option (b) of draft 1, a volume band at the slab top, is dropped: it needs the fault
line for placement, and the base mesh is not split, so it cannot be a face flux.)

## 4. Transport parameters

- w(T): upward percolation velocity, w_0 above T_w and zero below (a tanh switch, as the asthenosphere and healing
  switches are). Draft: constant w_0. The alternative, w proportional to H (wetter rock moves water faster), is closer
  to porous flow but nonlinear; that is Louis's question 4.
- kappa_H(T): kappa_hot above T_w, 0 below. The random walk adds spreading where hot; in the cold slab and lithosphere
  the water moves only with the rock.
- The surface: a water particle that reaches within one cell of the surface leaves (water out through the arc), and is
  counted (section 6).

## 5. Time step

The Stokes step is set by the mantle velocity. In the 17 km rung runs it is about 0.6 Myr (Q17yhMq: about 52 steps in
the first 30 Myr). The cells near the fault are 9-13 km, so h ~ 10 km below.

- Diffusion. kappa_hot = 100 kappa_thermal = 1e-4 m^2/s has a cell diffusion time h^2 / kappa ~ 1e12 s ~ 0.03 Myr,
  about 20 x shorter than the step; 10 kappa_thermal gives ~0.3 Myr, about half the step. For a mesh field with an
  explicit diffusion term that would limit the step. The random walk has no stability limit, but it is not free either
  (the hub, 17 Dec, correcting draft 3): over one 0.6 Myr Stokes step at 100 kappa_thermal, with a ~10 km switch width,
  the walk's step sqrt(2 kappa dt) is ~60 km and the drift's |grad kappa| dt ~190 km; at 10 kappa_thermal ~20 km and
  ~19 km. Both are several cells, so a single step jumps across the kappa structure, where neither the walk nor its
  drift is valid. The walk and the drift are therefore sub-stepped with the percolation: n_sub is the smallest integer
  with sqrt(2 kappa_hot dt / n_sub) and |grad kappa|_max dt / n_sub each below ~0.5 h (about 40 sub-steps at 100
  kappa_thermal, about 4 at 10). Each sub-step re-evaluates T, kappa and grad kappa at the particles; the cost is a few
  evaluations per sub-step, still small next to Stokes. The toy runs at the real Stokes step, so an error here shows.
- Percolation. w_0 = 5 cm/yr crosses a 10 km cell in 0.2 Myr, a third of the step; 1 m/yr in 0.01 Myr. For a mesh field
  this is a CFL limit. For the particles, the water swarm's advection is sub-stepped (n_sub = ceil(w_0 dt / (0.5 h))) at
  the cost of a velocity evaluation per sub-step, which is small next to Stokes. The Stokes step is not cut.

## 6. Budget

v + w r_hat is not divergence-free, so a mesh field would have to choose between the conservative form,
div(H (v + w)), and the advective one, (v + w) . grad H. They differ by H div(w r_hat) and would gain or lose water
where w switches on. The particle carrier is conservative by construction: a particle's mass changes only at release,
at the surface and in the sink. Each step logs:

    released (cumulative)  =  in the swarm  +  left at the surface (cumulative)  +  removed by the sink (cumulative)

summed over all ranks. The residual must be at round-off; it is the check that nothing is lost in migration or deletion.

## 7. Sink (optional) and rheology

- Sink: R = m_p / tau_m where T is above a melting temperature T_m (water leaving with melt). Without any sink, water
  that rises to the overriding lithosphere's base stops there (w = 0 and kappa = 0 below T_w) and builds up without
  limit, leaving a layer at f_min under the plate whose thickness grows with run time (the hub, 17 Dec). The toy
  measures whether and how fast this happens (section 10); it decides Louis's question 2. If it does, the sink (or water
  leaving through the plate at a slow rate) is needed from the start.
- Rheology: the viscosity, not the yield stress, times f(H) = max(exp(-beta H / H_ref), f_min), through
  set_viscoplastic's viscous_factor (added with the weak wedge, 323e95c). With beta = ln(1/f_min), H = H_ref gives
  f_min. The damage acts on the yield stress, so the two stay separate. Hirth & Kohlstedt (2003) give olivine creep
  falling with water content to about the first power; with Billen's figure, f_min of 0.01-0.1 is the plausible range.

## 8. The mesh-field alternative (for the toy only)

H on the base mesh with the library's advection-diffusion solver, with the source projected onto it. Kept only to show,
in the toy, why the particles are preferred: count nodes with H < 0 and look for streaks behind the percolation front.

## 9. Parameters (draft values; those marked * not yet checked against the literature)

| parameter | meaning | draft value / range | basis |
|---|---|---|---|
| h_0 | crust bound water at the ridge (normalised) | 1 | sets the scale of H |
| T_d, dT_d | dehydration temperature, interval | 600-700 C, 100 C | serpentine (antigorite) breakdown, Ulmer & Trommsdorff (1995) |
| T_w | percolation / random-walk switch | 1000-1175 C * | where water moves through hot mantle |
| w_0 | percolation velocity | a few cm/yr to m/yr * | free; water rising ~100 km in well under the slab's transit |
| kappa_hot | random-walk diffusivity when hot | 10-100 x thermal * | free; spreading of a cell or more per Myr |
| H_ref, f_min | weakening scale and floor | f_min 0.01-0.1 | Billen (2008) Fig. 7; Hirth & Kohlstedt (2003) |
| T_m, tau_m | sink | off at first | section 7 |

Slab-top depth beneath arcs is about 100 km (Syracuse & Abers 2006, roughly 70-170 km); with T_d in the serpentine range
the markers should release in that window without our setting a depth.

## 10. Plan

1. Toy problem, the hard case on purpose: a box with a cold dipping slab-like block moving down at a set velocity under
   a fixed corner flow (a sheared flow), crust particles on its top with h_0, a narrow release interval, upward
   percolation. Both carriers (particles and the mesh field of section 8). Checks:
   - H < 0 anywhere (expected 0 for the particles);
   - spurious bands or streaks behind the percolation front;
   - the budget residual;
   - uniform water across a jump in kappa stays uniform (the drift check), at the real Stokes step with the sub-steps,
     and without them (to see the failure the sub-steps prevent);
   - markers that cool after releasing keep b_p (no re-absorption);
   - water at the overriding lithosphere's base with no sink: its build-up rate and the thickness of the f_min layer
     over a few tens of Myr;
   - where the weak region settles, and how it moves with T_w, w_0 and kappa_hot.
   First without the Stokes coupling, then with the viscosity factor.
2. Driver option (-uw_hydration 1 and the parameters above), off by default.
3. One run from step 0 on the standard recipe (Q17yhMq) against Q17yhMq and the weak sub-arc runs (Q17yhMqW,
   Q17yhMjFw).

## 11. Questions for Louis

1. Source: released from the crust markers (recommended), as above?
2. Start without the melting sink?
3. f_min: 0.01 (Billen's figure) or 0.1 (as the running weak-wedge runs)?
4. Percolation: a constant w_0 above T_w, or a velocity that grows with H?
