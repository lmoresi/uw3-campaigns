# UWTN background notes: damage and plasticity in the slab workbench (state at 14 Dec 2026, v2)

Background for the technical note on the damage / micromorphic length scale. It records where the workbench
(zg95 `slab_workbench.py`, Underworld3) stands and how it got there. Louis, 14 Dec: "seems that we are converging on
a strategy". Companion to `SECTION_DRAFT.md`. Where the two differ, these notes are the newer: SECTION_DRAFT
sections 3-4 still say "mesh-limited damage" and are superseded by item 3 below.

## 1. Carrying damage (settled)

- In the minimal recipe M the only softening is damage, the accumulated plastic strain d:
  tau_y(d) = tau_y0 (1 - (1 - w_min) min(d / d_crit, 1)).
- Its sources are the plastic strain rate and a Gaussian source along the fault's slip (sigma 17 km). It heals only
  above 1750 C. Slab strength, and so rollback, follows the damage (Louis, 12 Dec).
- Carrier (driver mode `-uw_damage_swarm 2`):
  - sparse particles on each faulted (split) mesh, born at the cells' integration points and advected with the
    library's swarm advection;
  - the rheology reads them through the library's lumped projection onto P1 (`proxy_sampling="project"`;
    underworld3 #1397 plus follow-up 63401310 / 8a7fb200): bounded, partition-independent, each side of the split
    its own, and an empty node reads a default value (`proxy_empty`, here 0; Louis: "Empty should read as a default
    value which does not need to be zero").
- It replaced two transfers, each of which hid something:

| transfer | what went wrong |
|---|---|
| P2 mesh field, SUPG advection (mode 0) | undershoot at the band's trailing edge; a streaky damage fan in the mantle wedge (an artefact) that softened the wedge. Rollback: Q17yh -283 km against -145 with particles (Q17yhw), but that particle run used the mode-1 transfer below, which under-read the damage, so the halving has two causes, the fan's removal and the under-read |
| particles, Gaussian kernel (mode 1) | read only 0.45-0.9 of the particles' damage (the "full cloud" weight is never reached); the kernel was a hidden length of about 20 km FWHM |

## 2. The damage source (settled 14 Dec)

- The source is the plastic strain rate on the solver mesh, edot_II x max(0, 1 - eta_eff / eta_viscous). It is
  non-negative at every point.
- Its consistent L2 projection onto P1 rings: about 41 % of the yield zone's nodes at or below zero, down to -20 %
  of the peak (Q10yhMjE, 60 Myr). The clip to zero left holes one cell across: the hexagons in the renders. The
  renderer exaggerated them too: it took the log of the nodal values and then interpolated the log across each
  cell, so a zero node pulled a whole cell's neighbourhood down (wb_pv_field.py now interpolates linear values and
  logs only the colour scale).
- It is now the lumped projection, value_i = ∫N_i f / ∫N_i (`-uw_edot_source quad`, driver 01e7d2c). The two
  integrals come from two residual evaluations of the solved L2 projection (at u = 0 and u = 1), on its own
  quadrature with the exact element gradients. The result is non-negative and adds no length.
  - First step: peak 0.71-0.82 of the L2 peak (the L2 peak overshoots, as its negative lobes do), minimum 0
    against the L2 projection's -5e-3 / -8e-3.
  - Runs: Q17yhMq (17 km uniform) and Q10yhMq (10 km box), from step 0, job 5287.
- A trap for the note: underworld3's point evaluation (`global_evaluate`) of an expression with a velocity
  gradient goes through a Clement-recovered nodal gradient, a patch average, not the element value at the point.
  The first "integration-point" comparison (edot_compare, 13 Dec) was therefore a smoothed variant. A second issue,
  a lambdify failure evaluating the same expression on the faulted mesh, is open as a library repro
  (uw3-campaigns repro-lambdify/).

## 3. Resolution (diagnosed; the band question open)

- The 10 km box doubles rollback at 60 Myr. The clean pair (the same 17 km rung, the same 4 km particles, only the
  box differs) is Q10yhMj -167 km against Q17yhMjs -77 km.
- The cause is the hinge, not damage localising (box_diag.py, hinge_plastic.py):
  - thermal structure identical;
  - about 8 cells across the 73 km plate in the box against about 4.5 at 17 km;
  - the coarse hinge yields more and bends less: over-stiff bending of thin elements.
- A 6.5 km box (Q6yhMj, about 11 cells across, job 5279) tests whether the hinge has converged.
- The fault-zone cells follow the fault band's rung (`-uw_spacing`), not the box: within 30 km of the fault the
  cells are 9-13 km in every run.
- The damage band's half-width at half peak, per side, on solver cells (solver_band.py, cell-based since 13 Dec):
  - 4-22 km, i.e. 0.3-1.6 cells;
  - the same at the 17 and 10 km rungs and with smoothing.
  - So the band did not change between resolutions. Whether it is grid-limited is untested, because no run has
    yet refined the cells next to the fault far enough. The rung-10 runs (Q10yhMjr/MjrL) stopped at about 67 Myr.
- Not a micromorphic case: an earlier link between the hinge's stiffness and the micromorphic length was wrong and
  has been withdrawn. Don't cite it.

## 4. Regularisation

- Driver option `-uw_edot_smoothing_km L` smooths the source, chi - L^2 lap chi = edot_p. It is the micromorphic
  chi operator applied one way, as the damage source only.
- Test at L = 25 km (Q17yhMjL, Q10yhMjrL): rollback -6 % at 60 Myr and -12 % by 120 Myr at the 17 km rung;
  nothing inside the box.
- The principled form is the micromorphic yield law: chi solved with u and p, the yield stress shifted by
  H (e - chi), and one length serving the yield law and the damage source:
  d(d)/dt = chi - heal(T) d, with tau_y = tau_y(d) + H (e - chi).
  - It lives on underworld3 `feature/shear-band-length-scale` (114c472c, 25 commits from 14 Oct), far behind
    development (1721 commits on 13 Dec by my count against df079a50; C1 counts about 1857 against a later
    development); W1 is merging it.
  - A plumbing check (chi_damage_stub.py) shows a damage swarm can take chi as its source. That box does not
    localise, so it is no evidence of regularisation; the notch study is.

## 5. The strategy

1. Library machinery throughout: particles plus lumped projections, with no hand-made kernels or ad hoc floors.
   (Louis, 12 Dec: "a well-characterised base model with well behaved numerics. If the damage requires the finer
   mesh, so be it.")
2. Resolve the hinge where the plate bends. The resolution there is whatever Q6yhMj shows is converged.
3. Proposed reading, not yet confirmed by Louis in these words: add a length to the damage only once the band is
   shown to be grid-limited, and add it through the micromorphic form rather than ad hoc smoothing. His recorded
   words (12 Dec) are "Yes to a regularisation" and "Perhaps we also need to think about how to join that idea with
   the micromorphic plasticity implementation. That is, in effect a damage term".

Open:
- the base resolution (after Q6yhMj);
- a refinement test of the band (rung-10 continued, or finer);
- the micromorphic merge;
- for later: elasticity and unbending, and the yield-zone width.

## Where the numbers come from

- Band widths: `launch/prep/solver_band.py`.
- Source ringing: `edot_cmp.py` on Q10yhMjE.
- Hinge: `box_diag.py`, `hinge_plastic.py`.
- Rollback: `slab_dip_time.py`.
- Renders: `pages/resolution_1212`, `pages/hinge_1213` (pyvista on the checkpoints' own cells).
- Driver: kaiju/slab-workbench (fbc9150 = 01e7d2c locally).
- Library overlay: df079a50 + #1397 + 63401310 + 8a7fb200.
