# Slit-aware semi-Lagrangian stress transport: scope (design note, no code)

H7, 2026-12-25, for C1 and Louis. Context: #871 (a trace next to the slit reads the other block),
#1314 / #1435 (the continuous store loses the inter-element part of the stress; faulted meshes now
default to the discontinuous store with no transport), the locator's "which containing cell" note
(#551).

## What is needed and when

On a mesh with a split-node fault, the stress history is now kept on discontinuous P1 and not
transported (`"none"`). That is exact, and right while the material moves much less than a cell per
step: the fault-cycle regime, and Salam's case. A transported history is needed only when the
stress has to move with the material over many cells near a fault. Today that means `"lagrangian"`
(swarm). The question is whether a semi-Lagrangian (SL) history can be made safe there, giving
grid-based transport without a swarm.

## Why SL fails next to the slit today

1. **The trace uses the wrong side's velocity.** The departure point is traced back with the
   velocity evaluated by the locator. Velocity is discontinuous across the slit (the tangential
   slip), and within about h/2 of the slit the locator can return a cell on the other side.
2. **The trace can end on the other side.** Even with the right velocity, the RK2 departure point
   of a node close to the slit can cross it numerically. The true trajectory never crosses: normal
   velocity is continuous and the slit is a material surface.
3. **The sample reads the other side.** The history is sampled at the departure point through the
   same locator. On the slit, or within its tie-break band, the containing cell is either side's.
   For a discontinuous field the cell *is* the answer (#551).
4. **The continuous store's projection loss (#1314).** SL today resamples into a continuous store,
   which loses 1-3% of the stress per save near the tips. A slit-aware SL must resample into the
   discontinuous store.

## Design

- **Side labels.** For each fault, label each cell within a band of about 3h of the slit by its
  side (+/−), from the split topology: the cells on each face of the slit and their neighbours,
  with a signed distance to the fault polyline for the band. Outside the band there is no
  constraint. The labels are local to the topology, partition-independent, and computed once per
  mesh, with every rebuild or remesh. A finite fault has no global "block": the band ends at the
  tips.
- **Side-constrained evaluation.** `global_evaluate` / the locator take an optional per-point side
  (or a cell whitelist) and return only containing cells on that side. Used for (1) the velocity in
  the trace and (3) the history sample. This is the one library interface change. It touches the
  function-evaluation path (`.pyx`), is collective, and needs Louis's approval.
- **Arrival side.** The history store is discontinuous P1, so each degree of freedom belongs to one
  cell, and that cell's side is the arrival side, with no ambiguity even on the slit.
- **Crossing guard.** If the departure point has the other sign of distance to the slit, move it
  back onto the slit face on the arrival side (closest point). This is consistent to O(dt²·κ),
  since the true trajectory does not cross.
- **Tips.** Within about one cell of a tip the side is not defined. There the evaluation is left
  unconstrained, and the error is bounded by the tip's own stress gradient (the same tip error as
  #1314's loss, at a much smaller amplitude than a wrong side). An option is to taper the band to
  zero over 2h ahead of the tip.
- **Store and transport together.** SL resampling into discontinuous P1 at every degree of freedom
  (each element's own vertices). With the split C + R (Louis's dual field) as the alternative
  store, R is not transported: see the dual-field check (probe-pass/H7.md, 2026-12-18) for why the
  split's transported part made Salam's slip depend on dt.

## What it would take

| piece | size | where |
|---|---|---|
| side labels per fault (band, tips, rebuild hooks) | small | mesh / fault utilities (Python) |
| side-constrained locate and evaluate, collective | moderate | locator + `global_evaluate` (`.pyx`) |
| side-aware trace (velocity) and crossing guard | small | `systems/ddt.py` characteristics |
| SL resampling into the discontinuous store | small-moderate | `SemiLagrangian` store path |
| lift the refusal for the slit-aware flavour only | small | `solvers.py::_resolve_stress_transport_for_faults` |

Estimate about 1-2 weeks of development plus review. The `.pyx` piece is the gate.

## Acceptance tests (proposed; each must fail first)

1. **Two blocks, no mixing:** a different uniform stress on each side, rigid slip along the fault
   for N steps. Each side must keep its own value to round-off at every node, including the
   slit-face nodes. On development's SL, which the refusal now prevents, this would mix.
2. **#871's case:** the Maxwell thin sheet with a fault. No period-2 slip-rate oscillation.
3. **#1314 acceptance:** Salam's case, slip dt-independent to 1e-4 (0.05 vs 0.025), equal to
   `"none"` within that at small deformation.
4. **Transport accuracy:** a resolved equilibrated stress field (Airy function, width ≥ 4h, unlike
   my under-resolved dual-field case 2) carried across a fault-free region and across the fault's
   neighbourhood, against the exact translated answer at Courant 0.1/0.3/1. Off the fault it must
   match today's SL.
5. **Parallel:** np 1/2/4 equal within run tolerance, partition boundaries crossing the slit
   (H1).
6. **Tip:** a stress concentration at a tip under slip; the error stays bounded over many steps.

## Open questions for Louis

- Is grid-based transport near faults wanted at all, or is `"lagrangian"` enough for
  large-deformation fault runs? This decides whether the `.pyx` change is worth making.
- Tip treatment: unconstrained within one cell, or a tapered band?
- Store: plain discontinuous P1, or the C + R split once its dt-dependence is understood?
