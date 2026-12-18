# Thin-sheet continental deformation models: brief for H4

From the C2 science hub, 18 Dec 2026, at Louis's request. Assigned to H4 (Louis: "Give it to H4"), through C1.

## Goal

Louis, 18 Dec: "I want to make sure that the thin-skin models work, and check their documentation / examples. This
will then be handed to the coupling tools that work with surface processes." And: "the target is a Houseman /
McKenzie type of model such as that used by England and others to model the Himalayas."

So: the thin viscous sheet model of continental deformation (England & McKenzie 1982, 1983; Houseman & England
1986; England & Houseman 1986 for India-Asia), run with `uw.systems.ThinSheet`, shown to work against published
results, documented with a user-facing example, and specified for hand-over to the surface-process coupling tools.

## What exists (development 5e9a678c, 16 Dec)

- Solver: `uw.systems.ThinSheet` (`src/underworld3/systems/thin_sheet.py`), plane-stress, flat or spherical, any
  deviatoric constitutive model, split-node faults, basal drag and traction, `mesh.extrude` to the thick equivalent.
- Docs: `docs/developer/subsystems/thin-sheet.md`; design `docs/developer/design/THIN_SHEET_VISCOELASTIC_DESIGN.md`.
- Tests: `tests/test_1075`-`test_1084`, `tests/parallel/ptest_1094_thin_sheet_parallel.py`.
- Session drivers: `scripts/sessions/thin_sheet_*.py`.
- No user-facing example in `docs/examples/`.
- Issue #554 still live (H4's probe pass): the Barr & Houseman (1996) plane-stress benchmark, eqs (A10)-(A13), is
  not implemented (`analytic/barr_houseman_96.py` has plane strain only).

## What the England / Houseman model needs, to check against the solver

1. Power-law rheology (n = 1, 3, 10): a strain-rate-dependent `ViscousFlowModel` viscosity under the consistent
   Newton tangent; convergence at high n.
2. Buoyancy: the Argand number term, the gradient of the vertically integrated lithostatic stress difference from
   crustal thickness contrasts. ThinSheet takes a body force per volume and a thickness L; is that term expressible,
   correct in the plane-stress closure, and documented?
3. Crustal thickness evolution: dS/dt + u . grad S = -S div_s(u). It is not in the solver (L is a constant or an
   expression). It needs a transported field and a carrier chosen with care (the zg95 campaign found mesh-advected
   fields with sharp gradients undershoot and streak; see uw3-campaigns HUB.md, damage mode 0).
4. Boundary conditions: a rigid indenter (prescribed velocity on part of one edge), the other edges fixed or free,
   on a Cartesian box; the spherical case second.

## Work, in order

1. Inventory: run the thin-sheet tests on current development (serial and np 2-4); state what passes, what each
   test pins, and which of items 1-4 above are supported, partly supported, or missing.
2. Benchmarks: Barr & Houseman (1996) plane-stress analytic (closes #554); then the Houseman & England (1986)
   indenter, reproducing published crustal-thickness and strain-rate patterns for a few (n, Ar) pairs at two or
   more resolutions. Quote the published figures you compare against.
3. Example and docs: a user-facing Himalaya-type indenter example in `docs/examples/` (non-dimensional, with a
   dimensional version), with crustal-thickness evolution and a figure; update the subsystem page and any
   capability guide that names ThinSheet.
4. Hand-over note for surface-process coupling: which fields go out (crustal thickness, isostatic elevation, uplift
   rate, horizontal velocity) and in what units, on what mesh or sampling, at what time-step interface, and whether
   anything comes back (erosion changing thickness or load). Louis, 18 Dec: the surface-process tools are a separate
   project, mentioned for context at this stage; write the note so that project can pick it up, with no coupling work
   now.

## Rules

- Library changes go through C1, with a regression test written first and shown to fail, and an adversarial review
  before any PR (underworld3 AGENTS.md).
- Report the step-1 inventory to C1 and to the C2 science hub (uw3-campaigns HUB.md) before starting step 2.
  Science comparisons (steps 2-3) are reviewed by C2.
- Commit messages end with "Underworld development team with AI support from Claude Code"; no editable installs.

Underworld development team with AI support from Claude Code
