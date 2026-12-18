"""The slab workbench: one split-node fault fitted to the melange layer of a prescribed slab, in
the strain-weakening annulus.

Names (Louis, 2026-11-17: "The fault should be on top of the crust layer. We then introduced a weak upper layer or a
marker zone that we allowed to be the "melange" zone where material is weakened by sediment, hydrated minerals, damage
and so on."): the melange layer is the weak upper layer on the subducting plate and down the slab's top face, carried
by particles; its marker and options keep the parent's name "crust" (marker ``crust``, ``uw_crust_*``,
``uw_ridge_crust*``, ``uw_spline_end crust``). With ``-uw_spline_side base`` the fault is fitted to its base, on
top of the oceanic crust (the default fits the layer's centre line). The oceanic crust is the passive line under it
(marker ``ocrust``, ``uw_ocrust_depth_km``), never in the rheology.

The driver forked from ``annulus_faults.py`` at 8fff721 for Louis's Earth-scaled plate
model. What the plate model needs is kept and the rest of the parent is gone. The physical
inputs are in Earth units (degrees C, Myr, km, cm/yr, Pa s, MPa, kJ/mol); ``earth_units.py``
turns them into the model's numbers, used here as ``model.<name>``, and the log shows both. The
mesh and solver options stay in model lengths. Kept: the slab initial state
(plate ages, ridge positions, the overriding plate and the continent), the fixed ridge
patch, the melange particles advected with the split velocity and refilled, the fault fitted
to the melange layer by a smoothing spline and ended at the depth cap, the frictionless split with
its ladder, the transversely isotropic weak plane that carries the fault from the cut's top
to the surface, strain weakening and healing, the Arrhenius viscosity, the
asthenosphere and lower-mantle factors, the graded mesh, the solver with its retries,
records, checkpoints and restart (``uw_restart`` in ``uw_out``).

    mpirun -np 16 python slab_workbench.py -uw_out <dir> -uw_restart 60
"""
import gc
import json
import glob
import os
import sys
import time
import types
import warnings

import numpy as np
import sympy
import underworld3 as uw
from underworld3.meshing.fault_network import _nearest_segment_normals
from underworld3.utilities.custom_mg import set_custom_fmg
from underworld3.utilities.fault_contact import _fault_pair_nodes_on, fault_pair_jumps, fault_slip
from underworld3.utilities.place_surface import _footprints_by_user_polyline

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from annulus_model import (AnnulusDiagnostics, annulus_mesh, annulus_radii, banded_annulus_mesh, clamp_radii,
                           focused_annulus_mesh, free_slip_walls, set_viscoplastic)
import earth_units

params = uw.Params(
    uw_out="~/+Simulations/zg95/slab_workbench/runs/test",
    # Inputs in Earth units (earth_units.py turns them into the model's numbers, and the log shows both).
    # The unit is the option's last word: _c degrees C (the surface is 0 C), _myr, _km (depths, and
    # distances along the surface), _cm_yr, _pas, _mpa, _kj_mol, _kg_m3, _nw_m3. The defaults are the
    # young-slab control's values (runs/earth_young80_arr) in round numbers. Mesh and solver options stay
    # in model lengths (one is the mantle's depth, 2900 km).
    uw_T_base_c=2500.0,         # the temperature at the base of the mantle: the model's T = 1
    uw_T_potential_c=1875.0,    # the mantle's interior temperature, where uw_eta_ref_pas is given
    # the "slab" state (half-space cooling referenced to an age line): the plate age along
    # the surface ramps from zero at each plate's ridge to uw_age_sub_myr (subducting side) or
    # uw_age_over_myr (overriding side, the side the fault dips under) at the trench; the age
    # continues down the slab's upper surface, the fault plane, as the trench age plus the
    # distance down-dip over uw_slab_rate_cm_yr; T = T_i erf(d / 2 sqrt(kappa age)) with d the distance
    # to the age line (the depth below the surface, or the distance into the subducting side
    # of the slab plane), the colder of the two where both apply. Plate thickness 2 sqrt(kappa age):
    # 80 Myr is a 100 km plate.
    uw_age_sub_myr=80.0,
    uw_age_over_myr=933.0,
    uw_ridge_sub_km=3870.0,     # from the trench to the subducting plate's ridge, along the surface (the
                                #   circumference is 40,492 km)
    uw_ridge_over_km=0.0,       # from the trench to the overriding plate's ridge; 0: the rest of the circumference,
                                #   so the two plates share one ridge
    uw_age_thin_myr=5.3,        # the age of the surface where there is no plate (a 26 km boundary layer)
    uw_over_plate=1,            # 0: no overriding plate, the thin boundary layer instead
    uw_top_hot=0,               # 2: a fixed ridge (uw_ridge_patch_km); 0: none
    uw_ridge_patch_km=145.0,    # uw_top_hot 2 (a fixed ridge): only a patch of this half-width along the surface at the
                                #   subducting plate's ridge (uw_ridge_sub_km behind the trench) is held at the
                                #   interior temperature, tanh ramps of uw_over_ramp_km; T = 0 elsewhere
    uw_cont_extent_km=15670.0,  # > 0: the compositional overriding plate (the continent) ends this far along the
                                #   surface from the trench (uw_theta_trench) instead of at the overriding plate's
                                #   ridge. Measured from the trench, not from the continent's start: 1/3 of the
                                #   circumference from a start at uw_over_gap_km 2175 is 15,670
    uw_cont_age_myr=167.0,      # > 0: a uniform thermal age under the continent in the slab state, in place
                                #   of the ocean's ramp (167 Myr: a 145 km conductive lid)
    uw_lm_eta=1.0,              # a viscosity factor below uw_lm_depth_km (the 670 km step; 1 = none); the reference
                                #   viscosity and the yield stresses stay referenced to the upper mantle
    uw_lm_depth_km=670.0,
    uw_lm_ramp_km=58.0,
    uw_fault_precedence=0,      # 1: inside a fault's band the fault's own rheology alone: the melange and continent
                                #   factors are off there (Louis: "the fault rheology should always win")
    uw_marker_rheo_depth_km=348.0,  # > 0: below this depth the melange and continent factors fade out
                                #   (tanh, uw_marker_rheo_ramp_km); their markers are still advected, recorded and drawn,
                                #   so entrained material is tracked without acting (Louis: "change the material
                                #   index so we track it but it does not have a rheological influence")
    uw_marker_rheo_ramp_km=58.0,
    uw_over_gap_km=2175.0,      # the overriding plate starts this far along the surface from the trench
    uw_over_ramp_km=87.0,       # over which its age ramps up from the thin layer's
    # the melange layer (the weak upper layer; marker and options "crust", the parent's name), carried by
    # particles: a layer uw_crust_thick_km thick (< 0: one cell) on the subducting plate's surface and
    # down the slab's top face, its viscosity and yield stress times uw_crust_weak (1 = no melange
    # layer), the weakness fading below uw_crust_depth_km. The fault follows it; the oceanic crust is
    # the passive line under it (uw_ocrust_depth_km)
    uw_crust_weak=1.0,
    uw_crust_thick_km=11.3,
    uw_crust_depth_km=1450.0,
    uw_crust_fill=1,            # particles per cell parameter (1: about 3 per cell)
    uw_crust_ppc=0,             # > 0: the melange layer seeded denser than the swarm, about this many
                                #   particles per cell on a lattice in the layer's own frame (0: the swarm's)
    uw_crust_refill_every=0,    # > 0 (with uw_crust_ppc): every this many steps, the melange layer on the
                                #   subducting plate's surface topped up to the uw_crust_ppc spacing where it has thinned
    uw_ridge_crust=0,           # 1 (with uw_crust_ppc and uw_crust_refill_every): melange layer on plate made at
                                #   the ridge. At every refill the subducting plate's surface layer is brought to the
                                #   uw_crust_ppc spacing wherever it holds no melange particle, from the edge of its
                                #   ridge's hot patch (uw_top_hot 2, uw_ridge_patch_km; from the ridge itself without
                                #   one) to uw_ridge_crust_stop_km short of the trench, and the oceanic-crust line
                                #   (uw_ocrust_depth_km) is carried on the same way. 0: melange layer only where the
                                #   start put it and where the refill finds it, so plate made at the ridge carries none,
                                #   and the fault has nothing to follow once that plate nears the trench (earth_young80,
                                #   ridge 3,870 km behind the trench, 2026-11-12: every fit refused from step 225)
    uw_ridge_crust_stop_km=290.0,  # uw_ridge_crust: no melange layer is made within this distance of the trench,
                                #   where the layer bends under and the refill's own rule (melange only where its proxy
                                #   is) holds
    uw_ocrust_depth_km=17.4,    # > 0: a passive oceanic-crust line, marker "ocrust": particles every
                                #   line_spacing() this deep under the subducting plate's surface and into the slab's top
                                #   face (below the melange layer when deeper than uw_crust_thick_km), its gaps filled at
                                #   the refill (refill_line); carried and written, never in the rheology or the fault's placement
                                #   (Louis, 2026-11-12: "we treat a slightly deeper layer as the oceanic crust itself for the
                                #   purpose of tracking deep advection of the oceanic crust and locations for dehydration
                                #   reactions", "I'd trace the oceanic crust as a near-line. We don't need to know its
                                #   thickness, just its location"). 0: none
    uw_crust_line_spacing_km=0.0,  # the particle spacing along the oceanic-crust line; 0: a quarter of the rung spacing S
    uw_line_reseed=0,           # 1 (Louis, 2026-11-27: "you have 3 or four in an element, why not just add 25 or 50 ... You could
                                #   also re-populate along the fault. Add particles there, let them move, fit them when you
                                #   update the fault next time"): after each good fit, the oceanic-crust line is re-seeded along
                                #   the fault moved uw_fault_above_ocrust_km to the subducting side, every line spacing from
                                #   below the surface to the cap, where no line particle lies within 0.75 spacings (it replaces
                                #   the line's chain refill, which stopped at the trench's bunching and never reached a tear
                                #   down the slab). 0: the chain refill every uw_crust_refill_every steps (every run to 2026-11-27)
    uw_buoy_T=1.0,              # scales the thermal buoyancy
    # the compositional overriding plate (stage 3): a layer uw_over_comp_thick_km thick from
    # uw_over_gap_km behind the trench to its ridge, viscosity x uw_over_eta, density uw_over_drho_kg_m3 above the
    # mantle's (negative: buoyant; a 145 km continent over a uniform lid of age 167 Myr is neutral at about -97)
    uw_over_drho_kg_m3=-124.0,
    uw_over_eta=1.0,
    uw_over_comp_thick_km=145.0,
    uw_slab_length_km=580.0,
    uw_slab_rate_cm_yr=1.09,    # the convergence rate the slab went down at (its age continuation); at
                                #   0.11 a 1,000 km slab has warmed through
    uw_slab_contact_km=-1.0,    # the slab's top stays cold (against the overriding plate) to this depth and
                                #   is heated by the mantle below it; < 0: the overriding plate's thickness at
                                #   the trench, 2 sqrt(kappa uw_age_over_myr) (zero without an overriding plate)
    uw_slab_wedge_age_myr=167.0,  # the slab's top is cold (T = 0 on the plane): the wedge is cooled beside the slab over
                                #   2 sqrt(kappa this) (145 km), continuous across the plane, no mask. < 0 (Louis,
                                #   2026-11-25: "Not sure why the upper halo does not match the lower plate age"; "At the
                                #   moment it looks like an extra sinker / weight on the lithosphere"): the slab's own age
                                #   down-dip (the plate's age continued), so the slab starts as the plate bent down. The
                                #   167 Myr was a fixed 0.05-depth halo from 25 Oct (878b9c2), when the plates were ~900 Myr
    uw_restart=-1,
    uw_cell=0.5,
    uw_refinement=4,
    uw_cell_outer=0.0,          # > 0: a graded mesh, the coarse cell this size at the outer wall (Louis, 2026-11-13: refine
    uw_cell_inner=0.0,          #   near the surface to resolve a slab of half the age with fewer cells overall); > 0: the
                                #   coarse cell at the inner wall; 0 = uw_cell. Then the base cell H_B (the melange lattice,
                                #   the rung spacing by default, the rebuild threshold) is the outer wall's cell, where
                                #   the plates, the melange layer and the fault are
    uw_focus_cell_km=0.0,       # > 0: a focused mesh. The finest level's cells are this size in a box around the
                                #   subduction zone: within uw_focus_arc_km along the surface either side of a centre
                                #   uw_focus_centre_km from uw_theta_trench (positive: towards the overriding plate)
                                #   and above uw_focus_depth_km. Outside the box the cells grow by uw_focus_growth
                                #   per unit distance, up to the graded mesh's sizes (uw_cell_outer at the surface,
                                #   uw_cell_inner at the base, linear in depth between them). The mesh is fixed: the
                                #   box has to hold the fault for the whole run. The rung spacing's default and the
                                #   rebuild threshold's cell are then this cell; the melange lattice keeps the
                                #   surface's cell outside the box, so the melange layer's particles per area do not change
    uw_focus_arc_km=750.0,
    uw_focus_centre_km=-150.0,  # the control's fault lies from 734 km behind the first trench to 436 km ahead of it
    uw_focus_depth_km=700.0,    #   over 387 Myr, to 435 km depth (runs/wb_floor_late)
    uw_focus_growth=0.3,
    # the graded base (H2's trial, uw3-campaigns 5c9082e; science hub brief 2026-11-16, ORIGIN Louis: "We need to
    # resolve the TBL - mmpde can do that. Mmpde can also tighten around the slab and the fault cut-in can deal with
    # the fault resolution. The missing piece is coarse in the lower mantle and coarse around the annulus"). Sizes
    # of the finest level's cells; the mover gains only 1.3 to 2.3 on them, so the base has to be within about 2 of
    # the target, with the slab region's nodes already in it
    uw_grade_cell_km=0.0,       # > 0: cells this size from the surface down to uw_grade_band_km all round (a typical
                                #   boundary-layer thickness), growing below by uw_grade_growth km per km of depth up to
                                #   uw_grade_largest_km; uw_cell, uw_cell_outer and uw_cell_inner are then not read. The
                                #   rung spacing's default and the rebuild threshold's cell are this cell
    uw_grade_band_km=101.5,
    uw_grade_growth=0.5,
    uw_grade_largest_km=226.5625,
    uw_grade_slab_km=0.0,       # > 0: the slab region, cells at most this size within uw_grade_slab_arc_km along the
    uw_grade_slab_arc_km=2001.0,  #   surface either side of uw_theta_trench and above uw_grade_slab_depth_km, with
    uw_grade_slab_depth_km=696.0,  #  Gaussian tapers of half those lengths beyond. Fixed in the base: it has to hold the
                                #   slab for the whole run (H2: 1000 km either side was outrun at 3.7e-4, 2000 km held)
    # the moving mesh (MMPDE, H2's hook): the base's nodes follow |grad T| (metric_density_from_gradient,
    # "front-following", then smooth_mesh_interior with the walls' nodes sliding on their circles). The library remaps
    # every field on the base, the advection histories too; the melange particles are re-binned; the faulted mesh is
    # rebuilt on the moved base. The coarse multigrid levels keep their geometry (the FMG set-up is settled: Louis,
    # 2026-11-15). Every checkpoint then writes its own base mesh file (annulus.mesh.<step>.h5)
    uw_mmpde_every=0,           # move the base every this many steps (0: never)
    uw_mmpde_init=0,            # moves on the slab state before the first build, the state re-evaluated on the moved nodes
                                #   after each; a restart makes as many (at least one) on the checkpoint's fields
    uw_mmpde_ratio=8.0,         # the metric's finest/coarsest cell-size ratio
    uw_mmpde_start=0,           # the first loop step that may move the base
    uw_mmpde_spacing=0,         # 1 (Louis, 2026-11-12: "We need the ladder to see the refined mesh size"): after the initial
                                #   moves the rung spacing S shrinks by the base's node spacing along the slab state's fault
                                #   line, moved / unmoved. Set once at the start; a restart keeps the checkpoint's S
    # the viscosity's temperature law is Arrhenius (Louis, 2026-11-12: "an Arrhenius version of the young slab
    # run"): uw_eta_ref_pas at uw_T_potential_c, exp(E* / R T) about it with T the absolute temperature, capped at
    # uw_eta_max_pas (annulus_model.eta_of_T). Its floor is the model's viscosity unit (earth_units.py; the log
    # states it): 2.48e21 Pa s with these defaults
    uw_eta_ref_pas=1.97e22,
    uw_activation_kj_mol=127.0,
    uw_eta_max_pas=1.0e25,
    # the yield stress: uw_tau0_mpa at the surface, rising by uw_tau1_mpa_km with depth
    uw_tau0_mpa=528.0,
    uw_tau1_mpa_km=24.3,
    # yielding only in a damage zone along the fault (Louis, 2026-11-17, after run Y4, yield 50 MPa + 3 MPa/km everywhere:
    # "That's an extraordinary level of damage in the upper plate ... we don't really manage to decouple the two plates
    # by the fault itself. ... keep the yielding only in the fault's damage zone. Let that be a plastic damage evolution
    # too. Upper plate only v. Upper and lower")
    uw_yield_zone_side="none",  # "none": the yield law above everywhere (every run to 2026-11-17). "lower" (2026-12-06): as
                                #   "upper" on the subducting plate's side. "upper": yielding only
                                #   within uw_yield_zone_km of the fault on the overriding plate's side, "both": on both
                                #   sides; there the yield stress is uw_zone_tau0_mpa + uw_zone_tau1_mpa_km x depth, with
                                #   the same strain weakening and healing (the plastic strain is the damage); elsewhere
                                #   no yielding. The zone follows the fault: it is rebuilt with the faulted mesh from the
                                #   fault's line inside the mantle (to 6c2e7c6/1e30929 the whole stored line, which runs
                                #   on above the surface over the incoming plate, so the zone took in its top before the
                                #   trench)
    uw_yield_zone_km=40.0,      #   its width from the fault's line
    uw_yield_zone_to_surface=0,  # 1 (with uw_bridge_kind curve): the damage zone follows the fault's line from the surface,
                                #   not only from the leaving point down. M1 (2026-11-30): uw_crust_weak 0.999 is a factor
                                #   (x0.999, no weakening), so with the split from 22 km nothing near the trench could yield
                                #   and the top 22 km was welded; the stress renders (28 Nov) show that rock reaching the
                                #   yield law by itself
    uw_yield_zone_depth_km=0.0,  #  only shallower than this; 0: along the whole fault
    uw_yield_damage=0.0,        #   > 0: damaged rock yields too, wherever the flow takes it, by the zone's law: plastic
                                #   strain at least this, partly below it (the zone's weight is min(strain / this, 1)).
                                #   With uw_yield_zone_depth_km the zone near the surface is the source of the damage
                                #   and the damage carries the zone (Louis, 2026-11-17: "a fault-adjacent damage zone
                                #   that is fed by plastic failure near the surface is probably the closest we will get
                                #   to a self-consistent definition"). 0: no
    uw_slip_damage_km=0.0,      # > 0 (Louis, 2026-11-19: "the fault zone should be able to create damage - perhaps within
                                #   the ladder itself"; "Let's take a look at the accumulated slip model"): the fault's
                                #   own slip makes damage in its ladder. After each solve every base node within one rung
                                #   of the split gains plastic strain at the local slip rate x uw_strain_crit / this, so
                                #   this much accumulated slip brings the rock to full weakening (a critical slip, as a
                                #   slip-weakening distance); the deposit is not divided by the band's width. The damage
                                #   then moves, weakens and heals as the plastic strain does. With uw_yield_zone_km 0 and
                                #   uw_yield_damage > 0 the rock yields only where damaged: the zone grows from the slip.
                                #   Above the split (uw_split_inset) the fault's line to the surface takes the shallowest
                                #   pair's slip rate.
                                #   0: the slip makes no damage (every run to 2026-11-19)
    uw_damage_degree=2,         # the damage field's (plastic strain's) degree, continuous: 2 (to 2026-12-07) or 1 (Louis,
                                #   2026-12-07: "P1 feels better for damage"; the P2 field rang at the band's edges and the
                                #   clip to >= 0 kept the undershoots as cell-sized holes)
    uw_damage_swarm=0,          # 1 (Louis, 2026-12-08: "seed the particle swarm from integration points where damage is
                                #   generated, and remove them ... once they move outside the region where damage is active"):
                                #   the damage carried on a sparse swarm, not advected on the mesh (SUPG undershoots 5-7 % of
                                #   the band's peak at its trailing edge, 2026-12-07). Particles are born at the base's P2
                                #   nodes where the damage source exceeds uw_damage_birth of its maximum, at most one within
                                #   uw_damage_spacing_km of another; they move with the split mesh's velocity (each side its
                                #   own); each accumulates source x dt less healing on its path; one healed below
                                #   uw_damage_eps where no damage is made is removed. The base field the rheology reads is the
                                #   particles' Gaussian-weighted mean within uw_damage_kernel_km, divided by at least the
                                #   weight a full cloud would give (so it fades to 0 where particles thin out): non-negative,
                                #   bounded by the particles' values. 0: the mesh field advected by AdvDiffusion.
                                #   2 (Louis, 2026-12-11: "C is the way to go - no particles, use a default value"; "leverage
                                #   everything from the library but respect the mesh information we have"): the same sparse
                                #   swarm, living on the faulted mesh (a new swarm on each build, the particles carried over),
                                #   moved by the library's Swarm.advection, born at the cells' integration points, and read
                                #   by the rheology through the library's nodal proxy as the lumped projection (continuous
                                #   P1: each node the weighted mean of the particles in its cells; no particles, no damage),
                                #   on the solver's mesh, so nothing is interpolated twice; the base field is only the
                                #   picture (checkpoints, renders). Needs underworld3 with proxy_sampling="project"
    uw_damage_spacing_km=0.0,   #   the particles' spacing (0: 0.4 rung)
    uw_damage_birth=1.0e-3,     #   the birth threshold, as a fraction of the source's maximum
    uw_damage_eps=1.0e-3,       #   the damage below which a particle where no damage is made is removed
    uw_damage_kernel_km=0.0,    #   the transfer kernel's radius (0: one rung)
    uw_damage_min_weight=0.1,   #   mode 2: a node whose particles' summed P1 basis weight is at or below this has no
                                #   damage (a lone particle in the far part of a cell does not set a node by itself)
    uw_damage_fill=1.0,         #   the transfer's floor, as a fraction of a full cloud's weight sum: a node reads the
                                #   particles' own weighted mean wherever their weight sum reaches this, and fades below
                                #   it. 1 (the old transfer) under-reads: particles are born only at base nodes, so the
                                #   cloud reaches ~0.5-0.6 of "full" and the field read ~0.45-0.9 of the particles' damage
                                #   (11 Dec, damage_transfer_fill.py); 0.25 reads the particles' mean in the band
    uw_damage_kappa=1.0e-6,     # the damage field's diffusivity, as a factor of the thermal one (model units; to 2026-12-07
                                #   always 1e-6). Under SUPG with almost none, the transported damage band undershoots by
                                #   5-7 % of its peak once the plates speed up (steps 35-60 of Q17yhMd/Ms, diagnostic
                                #   d40c690): ~1e-2 diffuses it ~6 km in 100 Myr, ~1e-3 ~2 km
    uw_edot_compare=0,          # 1: a diagnostic. On the first faulted solve, besides the plastic strain rate's L2
                                #   projection (the damage source), write two alternatives to the solver mesh for
                                #   comparison: the projection smoothed over uw_edot_compare_cell_km, and the lumped
                                #   projection through a swarm at the cells' integration points (proxy_sampling
                                #   "project": non-negative, no length). Files annulus.solver_mesh.edot_{cons,smooth,
                                #   quad}.<step>.h5 (the hub, 13 Dec: the L2 projection rings, a third of the nodes zero
                                #   or negative in the yield zone)
    uw_edot_compare_cell_km=0.0,  #   the smoothing length for that comparison (0: one rung)
    uw_edot_source="l2",        # the damage source, the plastic strain rate on the solver mesh: "l2" (to 2026-12-14) its
                                #   consistent L2 projection onto P1, which rings: ~41 % of the nodes in the yield zone at
                                #   or below 0, down to -20 % of the peak (the hexagons in the renders; Q10yhMjE, 13 Dec);
                                #   "quad" (Louis, 14 Dec: "Yes the lumped quad source") the lumped projection, each node
                                #   int N_i f / int N_i over the projection's quadrature points: non-negative, no added
                                #   length, each side of the split its own
    uw_edot_smoothing_km=0.0,   # > 0: the plastic strain rate's projection (the damage source) smoothed over this length
                                #   (the library's screened-Poisson smoothing, alpha = L^2): the plain L2 projection of the
                                #   cell-by-cell yield switch onto P1 oscillates, and the clip to >= 0 left hexagonal holes
                                #   one cell across around single vertices (render of 2026-12-07). 0: no smoothing
    uw_fault_flux_kappa=0.0,    # > 0 (Louis, 2026-12-15: "Can the fault damage become a boundary condition on xi"; the toy
                                #   chi_fault_flux_toy.py): the slip's damage enters the smoothed damage source chi (the
                                #   plastic strain rate's projection with uw_edot_smoothing_km = l, which must be > 0) as a
                                #   flux on each side of every split fault, -l^2 dchi/dn = kappa x slip rate, in place of
                                #   the Gaussian along the split: chi decays as exp(-s / l) from the fault and its integral
                                #   across each side is kappa x slip rate, so the slip's damage shares the one length l.
                                #   0.5 per side matches the Gaussian's total (its unit integral across both sides);
                                #   0.25 is simple shear's edot_II (the plastic source's own measure). Above the split (the
                                #   weak plane's part) there is no face to carry it, and the Gaussian of
                                #   uw_slip_damage_sigma_km stays there
    uw_fault_flux_side="both",  # with uw_fault_flux_kappa > 0: the faces that carry the flux, "both" (to 2026-12-17),
                                #   "upper" (the overriding plate's side of each split only) or "lower" (the subducting
                                #   plate's side only). Each face is told apart after every solve: its copies sit at -n
                                #   (Plus) / +n (Minus) of the pair's normal, tested against the fault line's overriding side
                                #   (the hub, 17 Dec: does the slab-side slip damage stop the rollback in Q17yhMjF?)
    uw_fault_flux_above=1,      # with uw_fault_flux_kappa > 0: 1 keeps the Gaussian of uw_slip_damage_sigma_km above the
                                #   split (to 2026-12-16); 0 drops it, so the slip's damage is the flux alone and reaches
                                #   above the split only through chi's spread over l (Q17yhMjF step 1: chi carries about
                                #   l past the split's end, and with the Gaussian too the damage above the split top was
                                #   1.1-1.65 x the control's, about 0.5 x without it)
    uw_slip_damage_side="both",  # with uw_slip_damage_sigma_km > 0 (Louis, 2026-12-05: "Do we need to damage both the upper
                                #   and lower plates ?"): "both" (to 2026-12-05), "upper" (only the overriding plate's side of the
                                #   fault's line) or "lower" (only the subducting plate's side)
    uw_slip_damage_sigma_km=0.0,  # > 0 (Louis, 2026-11-20: "introduce something like a gaussian damage (source) away from
                                #   the fault as a way to connect a natural length-scale that is not just the ladder
                                #   width"): the slip's damage is spread across the fault as a Gaussian of this width in
                                #   the distance d from the fault's line (both sides, to the surface as above, cut off at
                                #   3 sigma), normalised to unit integral across the fault: plastic strain rate = slip
                                #   rate x exp(-d^2 / 2 sigma^2) / (sigma sqrt(2 pi)), the shear strain rate of the slip
                                #   spread over a zone about sigma wide. No critical slip: rock reaches uw_strain_crit
                                #   after about uw_strain_crit x sigma x sqrt(2 pi) of slip, and uw_slip_damage_km is
                                #   not used. Keep it above the base cells along the fault (17 km near the surface)
    uw_zone_tau0_mpa=50.0,      #   the yield law in the zone (run Y4's)
    uw_zone_tau1_mpa_km=3.0,
    uw_reset_strain=0,          # 1: a restart sets the plastic strain (the damage) to zero: a reset strength profile
    uw_reset_melange=0,         # 1: a restart clears the melange (marker "crust") the run has gathered (the wedge at
                                #   the trench, the sheet on the fault's hanging-wall side) and lays a fresh layer
                                #   uw_crust_thick_km thick on the hanging-wall side of the restored fault, the fault
                                #   its base, keeping the incoming plate's surface layer (reset_melange). Louis,
                                #   2026-11-17: "reset the green material when we restart so the pre-existing
                                #   accumulation is not present"
    uw_heating_nw_m3=1.32,      # internal heating
    uw_yield_softness=0.2,
    # an inherently weak mantle wedge (Louis, 2026-12-17: "Magali Billen made the point the the wedge might well be
    # inherently weak"; "Try it - say a 0.1 viscosity factor"): the viscosity (not the yield stress) times uw_wedge_eta
    # on the overriding plate's side of each fault, within uw_wedge_dist_km of its line and shallower than
    # uw_wedge_depth_km, in rock hotter than uw_wedge_T_c (so the overriding lithosphere keeps its viscosity). The
    # region follows the fault (rebuilt with each faulted mesh, as the yield zone is); it does not depend on damage
    uw_wedge_eta=1.0,           # 1: no weak wedge
    uw_wedge_T_c=1175.0,        #   hotter than this (C; the 1175 C lithosphere base), tapered over 0.02 of T (~50 C);
                                #   0: no temperature cut (a corner by distance alone: the cold, hydrated nose next to
                                #   the slab is below 1175 C, so the cut leaves it out; the hub, 17 Dec)
    uw_wedge_top_km=0.0,        #   deeper than this (with no temperature cut, keeps the overriding crust / forearc lid out)
    uw_wedge_depth_km=200.0,    #   shallower than this
    uw_wedge_dist_km=200.0,     #   within this distance of the fault's line
    # an asthenosphere: the viscosity times uw_asth in a channel between two depths
    uw_asth=1.0,                # 1: no channel; 0.01-0.1 for a weak channel under the lid
    uw_asth_top_km=348.0,
    uw_asth_bottom_km=670.0,
    uw_asth_ramp_km=58.0,
    uw_asth_T_c=0.0,            # > 0 (Louis, 2026-11-24: "I did not realise that the asthenosphere weakens the slab. That is
                                #   probably the biggest problem in the current setup"): the channel applies only above this
                                #   temperature (a tanh switch 50 C wide), so a slab passing through it keeps its viscosity;
                                #   the lithosphere-asthenosphere boundary is near 1175 +- 50 C (Richards et al. 2018).
                                #   0: by depth alone, cold rock included (every run to 2026-11-24); refused from 2026-11-25 when uw_asth < 1
    # the trench (its angle in the model's frame, radians) and the dip (degrees) of the slab state
    uw_theta_trench=0.0,
    uw_dip=45.0,
    # the fault band
    uw_spacing=0.0,             # the ladder's rung spacing S. 0 (the default): one base cell where the fault is (the
                                #   focused box's uw_focus_cell_km, else the surface's cell / 2**uw_refinement), so S
                                #   follows the refinement (0.0156 at refinement 5). Louis (2026-11-02): S matched to the base
                                #   mesh; 0.004 before (ratio 3.9). Kaiju arms (page 7cbuaxBnoZrfjdPioMHroT, chain 0, np 16):
                                #   the serial FAC patch 3.2x smaller and 2.3-4.5x cheaper, 14 % less per step on the
                                #   rollback state, vrms within 0.3 %; velocity iterations per increment unchanged (7.2-7.5),
                                #   the gain is fewer Newton increments (65 against 79 over 10 steps) and the patch. With
                                #   S = h_b the 1-rung inset is one base cell deep (the cut's top ~0.020 below the surface),
                                #   so the early-slab near-surface slip is 10-18 % lower than the old recipe's
    uw_eta_w=1.0e-3,            # the weak plane above the cut (Louis, 2026-11-14: "Use TI for the weak continuation
                                #   above the cut"): the shear viscosity along the plane, as a factor of the
                                #   viscoplastic viscosity there. It has no floor and no yield stress of its own;
                                #   the host's yield stress there bounds the stress the plane leaves (see `felt`)
    # the split only down the slab, a weak bridge to the surface (Louis, 2026-11-26: "the fault tends to flatten and become
    # the surface. Could we try fitting it to the surface but following it as a fault only to the enforced cutoff
    # (numerical) with a damage zone bridge to the surface but that it all"; his picks: the cut-off where the curve
    # flattens, the bridge straight to the trench, x0.1 over ~20 km)
    uw_split_min_dip_deg=0.0,   # > 0: the split stops where the fitted curve, followed up from its deep end, first dips
                                #   less than this; the flat part above (in S2f/Un it ran along the overriding plate's top
                                #   for 1000-2400 km) stays a tracked line only. 0: the split to uw_split_inset
    uw_bridge_kind="plane",     # what carries the fault from the split's top to the surface. "plane" (every run to
                                #   2026-11-26): the TI weak plane along the fitted curve (uw_eta_w). "zone": an isotropic
                                #   weak zone along the straight line from the split's top to the trench, the surface
                                #   point of strongest convergence (the surface velocity's steepest decrease toward
                                #   +theta within 0.25 rad of the split's top; the fitted curve's surface point before
                                #   there is a flow), viscosity and yield stress times uw_bridge_weak; no weak plane.
                                #   "curve" (Louis, 2026-11-28: "fit the fault as before and then the lower part becomes
                                #   a split and the near-surface becomes damage - the flat asymptote to the surface is
                                #   passive and not part of the mechanical response"): the same isotropic weak zone, but
                                #   along the fitted curve from the split's top up to where the curve leaves the incoming
                                #   plate (the fit's leaving point); the run from there to the surface is tracked only,
                                #   and the damage zone (uw_yield_zone_km) also stops at the leaving point
    uw_bridge_to_surface=0,     # 1 with uw_bridge_kind curve (Louis, 2026-11-28, picked "Bridge to surface"): the bridge
                                #   carries on from the leaving point along the fit's run to the surface, so the damage
                                #   reaches the surface; the split and the damage zone still stop at the leaving point
    uw_split_from_leaving=0,    # 1: the split starts no shallower than where the fitted curve leaves the incoming plate
                                #   whatever carries the fault above it (with uw_bridge_kind curve it always does). With
                                #   uw_bridge_kind plane (Louis, 2026-12-01: "add back the surface weakness and fault damage"):
                                #   the TI weak plane (uw_eta_w) along the passive part from the split's top to the surface,
                                #   and the damage zone along the whole line to the surface, as the runs to Q10c had them
    uw_bridge_weak=0.1,
    uw_bridge_km=20.0,          #   the bridge's width: cells whose centre lies within half of it (at least 0.75 of a
                                #   base cell, so the band has no gaps) of the line
    # checks that the fault in use sits where the physics puts the plate boundary (Louis, 2026-11-26: "we need to flag
    # situations where the fault fitting is driving the physics and penalise that - we dropped the very-flat fault for
    # forcing the physics, we should also look carefully at the fault in the wrong place models"). Every step records
    # them (record "fault_check"); a step is flagged when one passes its limit
    uw_check_fit_km=35.0,       # the fault in use against the fresh fit (paired by fraction of length below the surface)
    uw_check_slab_km=50.0,      # the fault in use against the slab's thermal top at 100, 200, 300 km: the signed distance
                                #   from the slab's top edge (where T is halfway from the coldest point on that depth, within
                                #   640 km of arc, back to the median; > 0 into the wedge, < 0 into the slab), either way
    uw_check_top_km=150.0,      # the fault's surface point against the trench (trench_point: the strongest convergence)
    uw_check_slip_ratio=1.5,    # the fault's largest slip rate over the plates' convergence across the trench (300-1000
                                #   km each side): slip well above convergence is the fault slipping out of place
    uw_fit_fail_stop=10,        # > 0: the run stops (exit 3) after this many failed fits in a row while it has a fault (the
                                #   fault "keeps its place"): R6c/R17c, 2026-11-27, ran 85-95 % of steps on a fault frozen at
                                #   an old fit while the slab moved away. 0: never
    uw_check_stop_steps=0,      # > 0: the run stops (exit 3, last step checkpointed) after this many flagged steps in a
                                #   row; 0: flags are recorded only
    uw_warm_shift=0,            # 1 (Louis, 2026-11-26: "we need to make the warm start work when we remesh the fault ...
                                #   it is worse if it receives the old jump but in the wrong place"): after a rebuild the
                                #   old solution is read at each new DOF moved by the fault's own displacement (old minus
                                #   new, paired by fraction of length below the surface), in full out to the largest
                                #   displacement plus a rung from the new fault and fading to none over three rungs more,
                                #   so the old jump arrives on the new fault, each side from its own side. 0 (every run to
                                #   2026-11-26): the old solution read in place
    uw_rebuild_cells=1.0,       # rebuild the faulted mesh when a fault moved more than this many BASE CELLS
                                #   (uw_cell / 2**uw_refinement, independent of the rung spacing): the fault polyline's
                                #   gap to the built one. Replaces uw_rebuild_rungs (retired 2026-11-04): counted in rungs
                                #   of S, the spacing default (S = h_b) made rungs 4 a tolerance of 0.0625 where the old
                                #   recipe's was 0.016, and the built cut lagged into hot mantle (Earth run 2: 69 % of it
                                #   at T > 0.7; TAf-v2: all of it)
    uw_placement_refused="stop",  # a fault the placement refuses after all its attempts. "stop" (Louis, 2026-11-13:
                                #   "Stop - and checkpoint the final step. Fine to restart"): the run ends there with
                                #   exit code 3, after writing the last finished step's checkpoint if the cadence had
                                #   not, so it can be restarted. "keep" (every run to 2026-11-13): the previous faults
                                #   stay and the run goes on with the fault where it was
    # the fault's locator (crust_spline_points): a smoothing spline in arc length through the melange layer's centre line,
    # from the incoming plate through the bend down the slab; no level of the layer chosen, no straight top, no dip
    # floor (Louis, 2026-11-12: "a smooth fit with finite curvature (a spline is a plate bending solution of
    # sorts)", "let the dynamics control the shape and not the other way around"). The fault ends at the depth cap,
    # uw_fault_depth_max_km: a curve ending within 0.03 of it is carried to it along its own direction, one ending
    # higher is refused
    uw_spline_side="centre",    # "centre" (the layer's median line) or "base" (Louis, 2026-11-12: "a thin, weak upper
                                #   layer that we follow the base": a second pass about the centre line takes the quantile
                                #   with 10 % of the layer beyond it toward the plate interior)
    uw_fault_follow="melange",  # what the fit follows. "melange" (every run to 2026-11-18): the melange layer, as above.
                                #   "ocrust": the oceanic-crust line (uw_ocrust_depth_km), which moves with the slab and
                                #   does not pile up as the melange does on the overriding side; the fault is the
                                #   fitted line moved uw_fault_above_ocrust_km toward the overriding plate, so the split
                                #   does not disturb the markers it follows (Louis, 2026-11-18: "the fault itself
                                #   disrupts its own markers if it fits to them exactly. Fitting to 7km above the base of
                                #   a 7km crust is more stable"). The march and both passes keep to +-1.5 melange
                                #   thicknesses of the line and take its lower edge (uw_spline_side base), so pieces of
                                #   the line left above the fault do not pull the fit
    uw_levelset=0,              # 1 (Louis, 2026-11-28: "a level-set strategy where the particles carry signed distance to
                                #   the fault and we can use a typical re-construction strategy to determine the
                                #   location"; "Shadow first"): the swarm carries phi, the signed distance to the fault
                                #   (+ on the overriding side), set from the first fault and then only advected; each
                                #   step the zero contour of phi (particles within the band gridded, smoothed, contoured)
                                #   is reconstructed from the surface to the depth cap and recorded against the fault in
                                #   use ("levelset" in the record); every uw_levelset_reinit_every steps each particle's
                                #   |phi| is reset to its distance from that contour, its sign kept. A shadow: the mesh
                                #   is still built from the fit
    uw_levelset_build=0,        # 1 (Louis, 2026-11-29, on D45L's level set surfacing at the overriding plate's edge while
                                #   the fit's top ran out along the incoming plate: "keep going with this path"): the
                                #   level set's zero contour, smoothed along its length (uw_levelset_build_smooth_km),
                                #   is the fault the next mesh is built from; the fit runs on for comparison only
                                #   ("to_fit_km" in the record) and its failures stop nothing
    uw_levelset_build_smooth_km=20.0,  # a running mean along the contour over this length (its ends kept)
    uw_levelset_init="fault",   # where phi = 0 starts. "fault": the fault in use when first formed (every run to
                                #   2026-11-29). "crust" (Louis, 2026-11-29: the boundary should "follow the surface of the
                                #   crust as it bends"; "This is much simpler than we are making it"): the top of the
                                #   subducting crust in the slab state (uw_fault_above_ocrust_km above the oceanic-crust
                                #   line, along the incoming plate and down the slab), set at seeding: no fit involved
    uw_levelset_fault_top_km=22.0,  # with "crust" and uw_levelset_build: the fault is the zero contour from the cap up to
                                #   where it first rises above this depth (twice the melange layer: under the overriding
                                #   plate, not the incoming plate's own crust); a passive radial link carries the spine to
                                #   the surface (it is the curve bridge's run: give uw_bridge_weak 1 for none); the split
                                #   and the damage zone start there
    uw_levelset_from_km="",     # "D1,D2,...": the boundary from the slab side (Louis, 2026-11-30: "the discontinuity chops up
                                #   the material around it. The idea of the level set is that it has information from
                                #   further away which still defines the fault"; "The neutral fibre of the slab is a good
                                #   plate to define a slab coordinate line ... Or multiple lines"): each contour
                                #   phi = -D (slab side, in material the split does not chop) moved D along the field's
                                #   gradient toward phi = 0; the boundary is their average (record "spread_km": their
                                #   largest distance apart). Empty: the zero contour itself
    uw_levelset_band_km=150.0,  #   |phi| is capped at this; the particles within it reconstruct the contour
    uw_levelset_reinit_every=5,
    uw_levelset_grid_km=5.0,    #   the grid phi is interpolated onto for contouring
    uw_levelset_smooth_km=0.0,  #   a Gaussian smoothing of that grid (sigma); 0: none (offline, 10 km moved the contour's
                                #   top 30-80 km along a 10-18 deg fault and every re-distancing moved it on: the
                                #   half-empty window at the surface; unsmoothed the contour lies on the fault within 0.1 km)
    uw_fit_line_only=0,         # 1 (Louis, 2026-11-28: "fitting the line and then deciding how to build the fault from
                                #   that afterwards"): the fit is the line's own curve (the plate's level and the point
                                #   where the line leaves it found on the line); the fault is built from it afterwards:
                                #   the curve below the leaving point offset uw_fault_above_ocrust_km toward the
                                #   overriding plate, extended to the cap when the line ends within 0.03 of it, and
                                #   linked to the surface by uw_fault_top. Each fit records, per 50 km of depth, the
                                #   largest share of nearby line particles on the overriding side of the fault
                                #   ("line_above_share": ~0 above the line, toward 1 where the fault crossed the crust).
                                #   0: the fault offset first and its top found on the offset curve (every run before)
    uw_fault_above_ocrust_km=7.0,  # uw_fault_follow ocrust: the fault this far above the line
    uw_fit_layer_km=0.0,        # > 0: the fault fit's length scale (its march window +-half, its band 3x, the leaving point's
                                #   tolerance), independent of the melange's thickness; 0: uw_crust_thick_km (to 2026-12-19)
    uw_fault_above_ocrust_deep_km=-1.0,  # >= 0 (Louis, 2026-12-18: "The melange should be part of the over-riding plate";
                                #   Q17yhMqB/Bw with the fault 6 km above the line everywhere: the top's join ran ~400 km
                                #   out along the incoming plate, the 28 Nov artefact, since the attach top is meant with
                                #   the fault on the plate's surface): the fault's offset above the line by the line's
                                #   depth, uw_fault_above_ocrust_km shallower than uw_fault_offset_switch_km, this value
                                #   deeper than the switch + uw_fault_offset_ramp_km, linear between. So the fault keeps
                                #   to the plate's surface on the plate and at the trench (17.4 = the line's depth) and
                                #   lies at the melange's base at depth (6). < 0: one offset everywhere (to 2026-12-18)
    uw_fault_offset_switch_km=30.0,  #   the line's depth where the offset starts to change
    uw_fault_offset_ramp_km=20.0,    #   over this depth range
    uw_fault_attach_km=20.0,    # uw_fault_top attach: the depth from which the fault leaves the fitted curve for the surface
    uw_fault_attach_radius_km=0.0,  # uw_fault_top attach: the join's least radius of curvature (0: two rungs, 2 x S);
                                #   < 0 (Louis, 2026-12-01: "I am keen to let the fault flatten if it wants"): no target, the
                                #   gentlest join each step: of the joins that stay below the surface and climb all the way
                                #   (no overshoot: "the flexural solution does overshoot to form the outer rise but we have
                                #   no free surface here"), the one whose sharpest bend is least; one exists unless the
                                #   curve dips steeper than ~70 deg there (no overshoot needs L <= 3 z0 / tan(dip))
    uw_fault_top="tangent",     # "attach" (Louis, 2026-11-30: "we really do need to attach it to the surface as soon as we
                                #   can"): the fitted curve from the cap up to uw_fault_attach_km, then a cubic (depth
                                #   against distance) that starts with the curve's depth and dip there and meets the
                                #   surface horizontal, as short as its curvature allows (radius >= uw_fault_attach_radius_km);
                                #   the sag of the plate above that depth is left to the free surface. Meant with
                                #   uw_fault_above_ocrust_km = uw_ocrust_depth_km and the split only below the leaving point.
                                #   "surface" (Louis, 2026-11-30: the fit should follow "the slab top and the free surface";
                                #   "fit this to the upper boundary of the domain ... The upper boundary part of the fault is
                                #   not modelled mechanically"): above the leaving point the fault is the fitted curve
                                #   itself, up to where it reaches the domain's upper boundary (depth 0: the circle in the
                                #   annulus), no straight run. Meant with uw_fault_above_ocrust_km = uw_ocrust_depth_km, so
                                #   the fault is the subducting plate's own upper surface and its flat part lies on the
                                #   boundary; with the curve split only below the leaving point (uw_bridge_kind curve).
                                #   Otherwise: how the fault reaches the surface from where the fitted curve leaves the incoming plate
                                #   (one melange thickness below the curve's level on the plate). "tangent" (every run to
                                #   2026-11-18): on along the curve's tangent there to the wall; on a gently bending plate
                                #   this run has no bound (Y6o, 2026-11-18: 355 km at 3.4 deg). Louis, 2026-11-18: "There
                                #   is a curve and there is the fault. The curve describes where the fault will follow,
                                #   but the curve can go off to infinity and that doesn't mean that the fault needs to do
                                #   the same": the fault is the curve below that point plus one straight link to the
                                #   surface, which meets the surface at "plate": where the plates part, the point within
                                #   0.1 of the leaving point where the last solve's tangential surface velocity changes
                                #   fastest (the link joins the curve at its first point landward of it), or "bounded":
                                #   along the tangent as "tangent", but at most uw_fault_link_km seaward of the leaving point
    uw_fault_link_km=150.0,     # uw_fault_top bounded: how far seaward of the leaving point the surface point may lie
    uw_fault_jump_rungs=0.0,    # > 0 (Louis, 2026-11-18: "the main objection would be that the fault jumps from step to
                                #   step ... but if it is correctly fitting points, it should be stable"): no point of the
                                #   fault moves more than this many rungs at one detection. The fault in use and the new
                                #   fit are paired by fraction of length from the surface down; where a pair lies further
                                #   apart, the fault is the one in use moved toward the fit by the same fraction everywhere,
                                #   so that the largest move is the limit. The search for the slab is centred on the fault
                                #   in use at depth (its median angle below half the cap), not on its surface point.
                                #   0 (every run to 2026-11-18): no limit, and the search centred on the surface point
    uw_fault_jump_after_myr=0.0,  # > 0 (Louis, 2026-11-25, on S2f: "The fault does not seem to fit the actual position very
                                #   well. I think this is all an adjustment phase from the start up"; "Yes, continue"):
                                #   uw_fault_jump_rungs applies only from this model time on; before it the fit moves
                                #   freely (and the search is centred on the surface point), so the fault can follow the
                                #   prescribed slab while it steepens. 0: the limit from the start
    uw_fit_gap_km=0.0,          # > 0 (Louis, 2026-11-27: "The fact that the particles are stretched apart means there are not
                                #   enough of them ... Either way, we should be able to find particles to link up"): where the
                                #   march along the line finds too few particles in its window, it looks ahead along its
                                #   direction up to this far, within the same band, and links to the nearest particle there
                                #   instead of counting a miss (Q10/Q17: the line torn round a kink at 200-300 km, 2-3
                                #   particles 11-25 km apart). 0: no look-ahead (every run to 2026-11-27)
    uw_spline_length_km=58.0,   # the smoothing length L: lam = L^4 / 0.005 in model lengths (offline on 12 stored
                                #   checkpoints, 2026-11-12: radius of curvature 0.04-0.13; 0.012 kinked at the wedge)
    uw_wall_normal="analytic",  # the free-slip walls' normal: "analytic" (radial unit_r, every run to 2026-11-01) or
                                #   "geometric" (the library default: facet normals summed across ranks)
    uw_wall_check=1,            # 1: every solve records the free-slip constraint as solved (max |v.n| per wall, nodes
                                #   above 1e-8 |v|max) in the step's solver record, and warns when it is broken
    uw_retry_keep="best",       # after a failed warm start and its cold retry, keep the attempt with the smaller final
                                #   residual ("best"; the warm iterate restored), or the cold one always ("last", before
                                #   2026-11-01: TAti_smooth step 61 kept a cold 0.12 over a warm 2.0e-2)
    uw_fault_normal="node",     # the contact's normal: "node" = per-node from the cut facets (the default);
                                #   "trace" = the library's smoothed normal of the fault's own polyline (normal="trace")
    uw_rebuild_newton_switch=1.0e-2,
    # strain weakening, regularisation, healing
    uw_strain_crit=0.5,
    uw_weak_min=0.5,
    uw_yield_boost=1.25,
    uw_eta_reg_pas=2.5e22,      # the plastic rate strengthening (the library's plastic_rate_strengthening); 0: none
    uw_heal_time_myr=533.0,     # plastic strain heals over this time (0: no healing)
    uw_heal_T_c=1750.0,         # above this temperature (0: everywhere)
    # fitting the fault
    uw_detect_every=5,
    uw_detect_start=0,          # steps before the first detection (a prescribed slab needs a few to
                                #   establish its shear band before the fit is allowed to move the fault)
    uw_fault_seams="gather",    # the placement's seam handling for a band that straddles a partition seam: "gather"
                                #   (the band's region moved onto one rank and carved there; every campaign run to
                                #   2026-11-01) or "conform" (#670, 2-D: meshed through the seam, each rank its own
                                #   side). The mesh record carries the mode and the band's cells per rank
    uw_resample_restored="auto",  # restart: re-sample restored fault polylines at this run's S when it differs from
                                #   the checkpoint's ("auto"); "force" or "never" for tests
    uw_split_inset=1.0,         # how many rungs inside the outer wall the split's cut stops. 1 (Louis, 2026-11-02: "logical
                                #   set back based on the purpose, appears to be safe"): the inset is one element because the
                                #   surface DOFs cannot be rotated, not a physical depth. 3 before (no recorded reason). Kaiju
                                #   test (page T37Y3MMpYyfgQZbCmuk5YQ): 1 rung placed all 80 stored faults on the finest level;
                                #   slip is ~10 % higher than at 3 (the cut reaches 0.005 instead of 0.013 below the surface)
    uw_split_inset_along=0,     # 1: uw_split_inset is measured along the fault from where its spine crosses the outer wall,
                                #   not as depth below the wall. Louis (2026-11-08): the split should run to one element
                                #   from the boundary, as the ladder does; by depth, a 27-degree fault's cut stopped ~2 cells
                                #   along the fault short of that (refinement 6: first split node 1.8 cells deep). 0 keeps
                                #   the depth rule (the recipe until ruled). Along the fault the first split node is also
                                #   at least half a rung deep (cut_of): what a fault shallower than 30 degrees needs
    uw_fault_depth_max_km=435.0,
    uw_fault_depth_min_km=174.0,  # uw_spline_end crust: a fault whose melange layer ends above this depth is refused
    uw_spline_end="cap",        # where the fault ends. "cap" (every workbench run to 2026-11-16): at the depth cap; a curve
                                #   ending within 0.03 of it is carried to it along its own direction, one ending higher
                                #   is refused and the fault keeps its place. "crust" (Louis, 2026-11-13: "end the fault
                                #   where we cannot constrain it and see if that results in a shutdown of the slab or
                                #   not"; annulus_faults.py 8fff721): where the melange layer ends down the slab, below
                                #   uw_spline_end_frac of its particles on the incoming plate, or at the cap if the layer
                                #   passes it; nothing is carried, and the fit is refused only above uw_fault_depth_min_km
    uw_spline_end_frac=0.5,     # uw_spline_end crust: the layer ends where its particles per 0.005 of arc first fall
                                #   below this fraction of their median on the incoming plate
    uw_advect_offset_km=290.0,  # a record's plate speeds are sampled this far along the surface on each side of the trench
    # solver and time stepping
    uw_tol=1.0e-3,
    uw_pres_rtol=1.0e-2,        # > 0: the Schur (pressure) KSP rtol, overriding the library's 0.1 x uw_tol (the
                                #   rotated free-slip solve's solver._rotated_pres_rtol, and the native path's option);
                                #   0 = the library's. 1e-2 (Louis, 2026-11-01): kaiju A/B 2026-10-28, -28 to -57 %
                                #   Stokes time, the answer to 7e-6; kaiju budget 2026-11-01 (TAf 40, np 16), 2.3x, vrms
                                #   to 6 figures, slip within 0.05 (12-22 pressure its per increment against 41-47).
                                #   A run's README records the value it used; pinned running drivers keep theirs.
                                #   Warm solves only from 2026-11-04: cold solves take uw_pres_rtol_cold
    uw_pres_rtol_cold=1.0e-4,   # the Schur (pressure) KSP rtol for every COLD solve: the run's first solve and any cold
                                #   retry (keep-best's cold attempt included); warm solves keep uw_pres_rtol. 1e-4 is the
                                #   library's 0.1 x uw_tol. Kaiju 2026-11-04: at refinement 6 the cold first solve at 1e-2
                                #   stalled in the line search (pressure 4 its per solve, alpha to 0, rel 0.77; job 3972)
                                #   and at 1e-4 converged in 6 (alpha 1.0, rel 2.8e-5; job 3977). 0 = uw_pres_rtol
    uw_picard=0,
    uw_newton_switch=1.0e-2,
    uw_warm_newton_switch=1.0e-1,  # Picard -> Newton on warm steps once |F| <= this x max(F0, F_rest) (rotated_bc).
                                #   1e-1 (Louis, 2026-11-05): one or two Picard steps bring a warm iterate into
                                #   Newton's basin; pure Newton (1.0, the old default) took 1.5-2x the iterations
                                #   with line-search cutbacks, 1e-2 (the launch lines from 2026-10-28) 2-6 Picard
                                #   steps; -13 % (TAf-v2) and -22 % (Earth) per step against 1e-2, answers to 4-5
                                #   figures (kaiju jobs 3973, 3983, 3985, 3987; DECISIONS.md, Newton switches)
    uw_verbose=0,
    uw_dt_mult=3.0,
    uw_courant=1.0,
    uw_dt_max_myr=1330.0,
    uw_steps=20,
    uw_ckpt_every=10,
)

out = os.path.expanduser(params.uw_out)
os.makedirs(out, exist_ok=True)
r_o, r_i = annulus_radii()
# the model's numbers of the Earth-unit options, as model.age_sub, model.ra, model.tau0, ... (earth_units.py)
_retired = [f"-{old} (now -{new})" for old, new in earth_units.RETIRED.items() if uw.options.hasName(old[3:])]
if _retired:
    raise ValueError("options in model units that this driver no longer reads: " + ", ".join(_retired))
EARTH = {option: getattr(params, option) for option in earth_units.OPTIONS}
MODEL, MODEL_UNIT = earth_units.to_model(EARTH, r_o)
model = types.SimpleNamespace(**MODEL)
# as written: the library's display cleaning would run the table's lines together
uw.pprint("\n".join(earth_units.table(EARTH, MODEL, MODEL_UNIT)), clean_display=False)


def effective_spacing(p):
    """The rung spacing a parameter set means: uw_spacing, or when that is 0 one base cell where the fault is: the
    focused box's (uw_focus_cell_km), the graded base's (uw_grade_cell_km), else the surface's ((uw_cell_outer or
    uw_cell) / 2**uw_refinement). Before uw_mmpde_spacing: a moving-mesh run's own S is in its checkpoints."""
    sp = float(p.get("uw_spacing", 0.0) or 0.0)
    focus = float(p.get("uw_focus_cell_km", 0.0) or 0.0) / earth_units.DEPTH_KM
    grade = float(p.get("uw_grade_cell_km", 0.0) or 0.0) / earth_units.DEPTH_KM
    top = float(p.get("uw_cell_outer", 0.0) or p.get("uw_cell", 0.5))
    return (sp if sp > 0 else focus if focus > 0 else grade if grade > 0
            else top / 2 ** int(p.get("uw_refinement", 4)))


SPACING_KEYS = ("uw_spacing", "uw_focus_cell_km", "uw_grade_cell_km", "uw_cell_outer", "uw_cell", "uw_refinement")
GRADE = float(params.uw_grade_cell_km) / MODEL_UNIT["km"]         # the graded base's cell at the surface; 0: none
if GRADE > 0 and (float(params.uw_focus_cell_km) > 0 or params.uw_cell_outer or params.uw_cell_inner):
    raise ValueError("-uw_grade_cell_km sets the base's sizes: it does not combine with -uw_focus_cell_km, "
                     "-uw_cell_outer or -uw_cell_inner")
MOVING = int(params.uw_mmpde_every) > 0 or int(params.uw_mmpde_init) > 0     # the base moves (uw_mmpde_*)
# the coarse cell at the surface (graded or not)
CELL_TOP = GRADE * 2 ** int(params.uw_refinement) if GRADE > 0 else float(params.uw_cell_outer or params.uw_cell)
S = effective_spacing({key: getattr(params, key) for key in SPACING_KEYS})
H_B = CELL_TOP / 2 ** int(params.uw_refinement)    # the base cell at the surface, outside any focused box
FOCUS = float(params.uw_focus_cell_km) / MODEL_UNIT["km"]         # the focused box's base cell; 0: no box
H_F = FOCUS if FOCUS > 0 else H_B                  # the base cell where the fault is
PRES_RTOL_WARM = float(params.uw_pres_rtol) if float(params.uw_pres_rtol) > 0 else 0.1 * float(params.uw_tol)
PRES_RTOL_COLD = float(params.uw_pres_rtol_cold) if float(params.uw_pres_rtol_cold) > 0 else PRES_RTOL_WARM
FIRST_SOLVE = True             # the run's first solve: an unconverged cold one stops a fresh run
REBUILD = float(params.uw_rebuild_cells) * H_F                  # the rebuild threshold, a distance (needs_rebuild)
if str(params.uw_fault_seams) not in ("gather", "conform"):
    raise ValueError(f"-uw_fault_seams must be gather or conform, not {params.uw_fault_seams!r}")
try:                                   # which mechanism puts a gathered fault on one rank (the record says)
    import underworld3.utilities.addon_partition  # noqa: F401  (development: the add-on is partitioned first)
    _addon_partition = True
except ImportError:
    _addon_partition = False
FAULT_PARTITION = ("serial" if uw.mpi.size == 1 else
                   "conform: meshed across the seams in place" if params.uw_fault_seams != "gather" else
                   "gather via addon_partition.partition_addon (the band's region on one rank first)"
                   if _addon_partition else "gather by the placement (the region moved onto one rank)")
W = 2.0 * S

if FOCUS > 0:
    # the box's centre: along the surface from the trench, positive towards the overriding plate (+theta for a
    # dip below 90). Sizes go in as coarse cells; the uniform refinement divides every one by 2**uw_refinement
    _towards_over = 1.0 if params.uw_dip < 90 else -1.0
    _theta = float(params.uw_theta_trench) + _towards_over * float(params.uw_focus_centre_km) / MODEL_UNIT["arc_km"]
    _cell_base = float(params.uw_cell_inner or params.uw_cell)
    base = focused_annulus_mesh(
        params.uw_refinement, FOCUS * 2 ** int(params.uw_refinement), _theta,
        float(params.uw_focus_arc_km) / MODEL_UNIT["km"], float(params.uw_focus_depth_km) / MODEL_UNIT["km"],
        float(params.uw_focus_growth), CELL_TOP, _cell_base, f"{out}/annulus_focused.msh")
    BASE_MESH = (f"focused: {float(params.uw_focus_cell_km):g} km cells within {float(params.uw_focus_arc_km):g} km "
                 f"along the surface of a centre {float(params.uw_focus_centre_km):g} km from the trench (theta "
                 f"{_theta:.6g}) and above {float(params.uw_focus_depth_km):g} km, growing by "
                 f"{float(params.uw_focus_growth):g} per unit distance to {H_B * MODEL_UNIT['km']:.4g} km at the "
                 f"surface and {_cell_base * MODEL_UNIT['km'] / 2 ** int(params.uw_refinement):.4g} km at the base")
elif GRADE > 0:
    # sizes go in as coarse cells (the finest level's x 2**uw_refinement); the region is centred on the trench
    _coarse = 2 ** int(params.uw_refinement) / MODEL_UNIT["km"]
    _slab = ((float(params.uw_theta_trench), float(params.uw_grade_slab_arc_km) / MODEL_UNIT["km"],
              float(params.uw_grade_slab_depth_km) / MODEL_UNIT["km"], float(params.uw_grade_slab_km) * _coarse)
             if float(params.uw_grade_slab_km) > 0 else None)
    base = banded_annulus_mesh(
        params.uw_refinement, CELL_TOP, float(params.uw_grade_band_km) / MODEL_UNIT["km"],
        float(params.uw_grade_growth) * 2 ** int(params.uw_refinement), float(params.uw_grade_largest_km) * _coarse,
        f"{out}/annulus_graded.msh", slab=_slab)
    BASE_MESH = (f"graded: {float(params.uw_grade_cell_km):.4g} km cells to {float(params.uw_grade_band_km):g} km "
                 f"depth, growing by {float(params.uw_grade_growth):g} km per km below to "
                 f"{float(params.uw_grade_largest_km):.4g} km"
                 + (f"; at most {float(params.uw_grade_slab_km):.4g} km within {float(params.uw_grade_slab_arc_km):g} "
                    f"km along the surface of the trench and above {float(params.uw_grade_slab_depth_km):g} km"
                    if _slab else ""))
else:
    base = annulus_mesh(params.uw_cell, params.uw_refinement, outer=params.uw_cell_outer,
                        inner=params.uw_cell_inner, filename=f"{out}/annulus_graded.msh")
    BASE_MESH = ("graded between the walls" if (params.uw_cell_outer or params.uw_cell_inner) else "uniform") + \
        f": {H_B * MODEL_UNIT['km']:.4g} km cells at the surface"
if MOVING:
    BASE_MESH += (f"; moved (MMPDE, ratio {float(params.uw_mmpde_ratio):g}) {int(params.uw_mmpde_init)} times "
                  f"before the first build and every {int(params.uw_mmpde_every)} steps")
_cells = base.dm.getHeightStratum(0)
BASE_CELLS = int(uw.utilities.gather_data(np.array([_cells[1] - _cells[0]]), bcast=True).sum())
uw.pprint(f"base mesh: {BASE_MESH}; {BASE_CELLS} cells; rung spacing {S * MODEL_UNIT['km']:.4g} km")
# what decides the base mesh, for a restart to compare with its checkpoint's
MESH_KEYS = ["uw_cell", "uw_cell_outer", "uw_cell_inner", "uw_refinement", "uw_focus_cell_km", "uw_grade_cell_km"] + (
    ["uw_focus_arc_km", "uw_focus_centre_km", "uw_focus_depth_km", "uw_focus_growth", "uw_theta_trench"]
    if FOCUS > 0 else []) + (
    ["uw_grade_band_km", "uw_grade_growth", "uw_grade_largest_km", "uw_grade_slab_km", "uw_grade_slab_arc_km",
     "uw_grade_slab_depth_km", "uw_theta_trench"] if GRADE > 0 else [])
levels = base._coarse_level_meshes()[:-1] + [base]
# a moving base's vertices as built (local, in the DM's order, which a move keeps): its checkpoints key the moved
# positions on these, so a restart puts every vertex back where the checkpoint had it (write_base_nodes)
BASE_XY0 = np.array(base.dm.getCoordinatesLocal().array).reshape(-1, 2) if MOVING else None
T_b = uw.discretisation.MeshVariable("T", base, 1, degree=2)
V_b = uw.discretisation.MeshVariable("V", base, base.dim, degree=2)
log_eta_b = uw.discretisation.MeshVariable("log10_eta", base, 1, degree=1)
yield_ratio_b = uw.discretisation.MeshVariable("yield_ratio", base, 1, degree=1)
gamma_b = uw.discretisation.MeshVariable("plastic_strain", base, 1, degree=int(params.uw_damage_degree))
edot_p_b = uw.discretisation.MeshVariable("edot_plastic", base, 1, degree=1)
slip_src_b = uw.discretisation.MeshVariable("slip_damage_rate", base, 1, degree=1)   # uw_slip_damage_km's source

# The melange layer: particles over the whole base mesh carrying a 0/1 marker "crust"; its proxy is
# the per-cell linear fit through the cell's particles (sharp at cell edges, no value in a
# cell the layer has left); crust_b (P1) is the checkpointed picture for the renders.
if params.uw_asth < 1 and float(params.uw_asth_T_c) <= 0:
    # Louis, 2026-11-25: "The asthenosphere should not be weakening the slab, so take care not to reintroduce that." A
    # channel by depth alone weakens the cold slab as much as the mantle around it (every run to 2026-11-24, e.g. the
    # -uw_asth 0.1 of ARGS_earth.txt); runs before 4a641a1's fix are reproduced on their own commits
    raise ValueError("-uw_asth < 1 needs -uw_asth_T_c > 0 (the channel only in hot rock): by depth alone it weakens "
                     "the slab")
crust_on = params.uw_crust_weak < 1
RIDGE_CRUST = bool(int(params.uw_ridge_crust))
if RIDGE_CRUST and (not crust_on or params.uw_crust_ppc <= 0 or params.uw_crust_refill_every <= 0):
    raise ValueError("-uw_ridge_crust 1 makes melange layer at the refill: it needs the melange layer (uw_crust_weak < 1) "
                     "with uw_crust_ppc > 0 and uw_crust_refill_every > 0")
if not crust_on:
    raise ValueError("the fault follows the melange layer (marker crust): it needs one (uw_crust_weak < 1)")
over_on = model.over_dT != 0 or params.uw_over_eta != 1   # a negative uw_over_drho_kg_m3 is a buoyant block
swarm_on = crust_on or over_on
crust_thick = (float(model.crust_thick) if model.crust_thick > 0
               else H_B)
ocrust_on = crust_on and model.ocrust_depth > 0
FOLLOW_OCRUST = str(params.uw_fault_follow) == "ocrust"
if str(params.uw_fault_follow) not in ("melange", "ocrust"):
    raise ValueError(f"-uw_fault_follow must be melange or ocrust, not {params.uw_fault_follow!r}")
if FOLLOW_OCRUST and not ocrust_on:
    raise ValueError("-uw_fault_follow ocrust needs the oceanic-crust line (uw_ocrust_depth_km > 0)")
BRIDGE = str(params.uw_bridge_kind)    # not "uw_bridge": with uw_bridge_km that reads as a retired model-unit name
if BRIDGE not in ("plane", "zone", "curve"):
    raise ValueError(f"-uw_bridge_kind must be plane, zone or curve, not {BRIDGE!r}")


def below_leaving(fault, spine):
    """The part of a fault's spine from where its fitted curve leaves the incoming plate (the fit's
    spline_trench_depth) down: without the run to the surface over the plate, the flat asymptote that with
    uw_bridge_kind curve is tracked only. The whole spine inside the wall for a fault without a leaving point."""
    z = fault.get("spline_trench_depth")
    if z is None:
        return line_inside(spine)[0]
    d = r_o - np.hypot(spine[:, 0], spine[:, 1])
    k = int(np.argmax(d >= float(z) - 1e-9))
    return spine[k:]
FAULT_TOP = str(params.uw_fault_top)
if FAULT_TOP not in ("tangent", "plate", "bounded", "surface", "attach"):
    raise ValueError(f"-uw_fault_top must be tangent, plate, bounded, surface or attach, not {FAULT_TOP!r}")
JUMP_RUNGS = float(params.uw_fault_jump_rungs)


def jump_rungs():
    """the jump limit (rungs) in force now: none before uw_fault_jump_after_myr of model time"""
    return JUMP_RUNGS if t >= float(model.fault_jump_after) else 0.0
FIT_NAME = "ocrust fault" if FOLLOW_OCRUST else "melange fault"     # the fit's log lines
# the markers: name -> (swarm variable, its P1 picture on the base mesh, the geometry
# of the slab state as a function of particle coordinates)
markers = {}
if swarm_on:
    crust_swarm = uw.swarm.Swarm(base)
    # populated by the initial state: fresh particles for the slab state, the saved ones on a restart
for name, on, geometry in (("crust", crust_on, lambda xy: layer_marker(xy, crust_thick)),
                           ("ocrust", ocrust_on, lambda xy: np.zeros(len(xy))),   # 1 on its line's particles only
                           # with uw_line_reseed: the original line, never re-seeded (hub, 2026-11-27: "Keep a passive copy
                           # of the original line ... so fit_km and the slab checks still have something the fit didn't make")
                           ("oref", ocrust_on and bool(int(params.uw_line_reseed)), lambda xy: np.zeros(len(xy))),
                           ("over", over_on, lambda xy: over_marker(xy, float(model.over_comp_thick)))):
    if on:
        markers[name] = (uw.swarm.SwarmVariable(name, crust_swarm, 1, proxy_location="cells", proxy_degree=1),
                         uw.discretisation.MeshVariable(name, base, 1, degree=1), geometry)
LEVELSET = bool(int(params.uw_levelset)) and swarm_on
if LEVELSET:        # phi: a signed distance (km in model units), not a 0/1 marker; refills give new particles their
                    # nearest neighbour's value
    def _phi_seed(xy):
        """phi at seeding: 0 everywhere (set from the first fault), or with uw_levelset_init crust the signed distance
        to the top of the subducting crust in the slab state, + above it"""
        if str(params.uw_levelset_init) != "crust":
            return np.zeros(len(xy))
        top = line_points(float(model.ocrust_depth) - float(model.fault_above_ocrust))
        n_surf = len(line_points(float(model.ocrust_depth) - float(model.fault_above_ocrust), surface_only=True))
        line = np.vstack([top[:n_surf][::-1], top[n_surf:]])  # from the ridge to the trench, then down the slab
        return _ls_signed(np.asarray(xy, dtype=float), line)
    markers["phi"] = (uw.swarm.SwarmVariable("phi", crust_swarm, 1, proxy_location="cells", proxy_degree=1),
                      uw.discretisation.MeshVariable("phi", base, 1, degree=1), lambda xy: _phi_seed(xy))
LS = {"curve": None}                    # the level set's last zero contour (map coordinates X = r_o theta, Y = -depth)
if crust_on:
    crust_var, crust_b = markers["crust"][:2]


def clamp01(sym):
    return sympy.Max(0, sympy.Min(1, sym))


def marker_rheo_window(mesh):
    """1 above uw_marker_rheo_depth_km, fading to 0 below it (tanh, uw_marker_rheo_ramp_km): where a
    marker's rheology acts; 1 everywhere when the gate is off."""
    if model.marker_rheo_depth <= 0:
        return 1
    depth = r_o - sympy.sqrt(mesh.X[0] ** 2 + mesh.X[1] ** 2)
    return (1 - sympy.tanh((depth - model.marker_rheo_depth) / model.marker_rheo_ramp)) / 2


def crust_factor_on(mesh, crust_sym, mask=0):
    """The viscosity (and yield stress) factor of the melange proxy ``crust_sym`` on ``mesh``:
    uw_crust_weak where the marker is 1, fading to 1 below uw_crust_depth_km (and below
    uw_marker_rheo_depth_km), and 1 where ``mask`` (the fault band, uw_fault_precedence) is 1."""
    depth = r_o - sympy.sqrt(mesh.X[0] ** 2 + mesh.X[1] ** 2)
    window = (1 - sympy.tanh((depth - model.crust_depth) / 0.05)) / 2 * marker_rheo_window(mesh)
    return 1 - (1 - params.uw_crust_weak) * clamp01(crust_sym) * window * (1 - mask)


def comp_factor_on(marker_sym, eta, mask=0, window=1):
    """The viscosity (and yield stress) factor of a compositional layer: ``eta`` where
    the marker is 1, times ``window`` (the depth gate), and 1 where ``mask`` is 1."""
    return 1 + (eta - 1) * clamp01(marker_sym) * window * (1 - mask)


Ra = uw.expression(r"\mathrm{Ra}", model.ra, "Rayleigh number on the basal viscosity")
deta = uw.expression(r"\Delta\eta", model.deta, "viscosity contrast across the layer")
tau0 = uw.expression(r"\tau_0", model.tau0, "yield stress at the surface")
tau1 = uw.expression(r"\tau_1", model.tau1, "yield stress gradient with depth")
YIELD_ZONE = str(params.uw_yield_zone_side) != "none"
if str(params.uw_yield_zone_side) not in ("none", "upper", "lower", "both"):
    raise ValueError(f"-uw_yield_zone_side must be none, upper, lower or both, not {params.uw_yield_zone_side!r}")
YIELD_DAMAGE = float(params.uw_yield_damage)
if YIELD_DAMAGE < 0 or (YIELD_DAMAGE > 0 and not YIELD_ZONE):
    raise ValueError("-uw_yield_damage is a plastic strain >= 0, and > 0 needs -uw_yield_zone_side upper, lower or both")
zone_tau0 = uw.expression(r"\tau_{0,z}", model.zone_tau0, "yield stress at the surface in the damage zone")
zone_tau1 = uw.expression(r"\tau_{1,z}", model.zone_tau1, "yield stress gradient in the damage zone")
H = uw.expression(r"H", model.heating, "internal heating rate")
heating = model.heating

# (E, T0, T_i, eta_max) of annulus_model.eta_of_T
ARRHENIUS = (model.arr_E, model.arr_T0, model.T_interior, model.arr_eta_max)

adv = uw.systems.AdvDiffusion(base, T_b, V_b.sym, order=1)
adv.constitutive_model = uw.constitutive_models.DiffusionModel
adv.constitutive_model.Parameters.diffusivity = 1
adv.f = H


def hot_top_window(rel_arc, lib=np):
    """1 where the surface is held hot (uw_top_hot 2, a fixed ridge): a patch of half-width
    uw_ridge_patch_km about the subducting plate's ridge, uw_ridge_sub_km behind the trench, with
    tanh ramps of uw_over_ramp_km; numpy or sympy."""
    ramp = max(float(model.over_ramp), 1e-6)
    # dist is the arc to the ridge, either way round
    a = rel_arc / r_o + abs(float(model.ridge_sub))
    dist = (lib.Abs(sympy.atan2(sympy.sin(a), sympy.cos(a))) if lib is sympy
            else np.abs(np.arctan2(np.sin(a), np.cos(a)))) * r_o
    return (1 - lib.tanh((dist - float(model.ridge_patch)) / ramp)) / 2


if int(params.uw_top_hot) not in (0, 2):
    raise ValueError(f"-uw_top_hot {params.uw_top_hot}: 0 (the surface cold everywhere) or 2 (a fixed ridge)")
if params.uw_top_hot:
    x_s, y_s = base.X
    th_t = float(params.uw_theta_trench)
    over_sign = 1.0 if params.uw_dip < 90 else -1.0
    rel_sym = over_sign * sympy.atan2(sympy.sin(sympy.atan2(y_s, x_s) - th_t),
                                      sympy.cos(sympy.atan2(y_s, x_s) - th_t)) * r_o
    adv.add_dirichlet_bc([float(model.T_interior) * hot_top_window(rel_sym, sympy)], "Upper")
else:
    adv.add_dirichlet_bc(0.0, "Upper")
adv.add_dirichlet_bc(1.0, "Lower")

# Accumulated plastic strain, carried by the flow, growing at the plastic strain rate
# and healing where the material has warmed into the mantle.
strain_adv = uw.systems.AdvDiffusion(base, gamma_b, V_b.sym, order=1)
strain_adv.constitutive_model = uw.constitutive_models.DiffusionModel
strain_adv.constitutive_model.Parameters.diffusivity = float(params.uw_damage_kappa)
heal_rate = 0
if model.heal_time > 0:
    heal_rate = 1 / model.heal_time
    if model.heal_T > 0:
        heal_rate = heal_rate * (1 + sympy.tanh((T_b.sym[0] - model.heal_T) / 0.02)) / 2
SLIP_SIGMA = float(model.slip_damage_sigma)
SLIP_DAMAGE = float(model.slip_damage) > 0 or SLIP_SIGMA > 0
FAULT_FLUX = float(params.uw_fault_flux_kappa)
if FAULT_FLUX > 0:
    if float(params.uw_edot_smoothing_km) <= 0:
        raise ValueError("-uw_fault_flux_kappa needs -uw_edot_smoothing_km > 0 (the flux spreads over that length)")
    if str(params.uw_edot_source) != "l2":
        raise ValueError("-uw_fault_flux_kappa needs -uw_edot_source l2 (the smoothed projection carries the flux)")
    if str(params.uw_slip_damage_side) != "both":
        raise ValueError("-uw_fault_flux_kappa: choose the side with -uw_fault_flux_side; -uw_slip_damage_side must be both")
    if str(params.uw_fault_flux_side) not in ("both", "upper", "lower"):
        raise ValueError(f"-uw_fault_flux_side must be both, upper or lower, not {params.uw_fault_flux_side!r}")
FLUX_SIDE_LOGGED = []
if float(params.uw_fault_above_ocrust_deep_km) >= 0 and int(params.uw_line_reseed):
    raise ValueError("-uw_fault_above_ocrust_deep_km with -uw_line_reseed: the reseed places the line by one offset")
if str(params.uw_slip_damage_side) not in ("both", "upper", "lower"):
    raise ValueError(f"-uw_slip_damage_side must be both, upper or lower, not {params.uw_slip_damage_side!r}")
if SLIP_DAMAGE:                              # and the fault's slip as a source of damage in its ladder
    strain_adv.f = edot_p_b.sym[0] + slip_src_b.sym[0] - gamma_b.sym[0] * heal_rate
else:
    strain_adv.f = edot_p_b.sym[0] - gamma_b.sym[0] * heal_rate


def onto(points):
    return clamp_radii(np.asarray(points, dtype=float), r_o, r_i, inset=1.0e-10)


DMG_MODE = int(params.uw_damage_swarm)
DMG_SWARM = DMG_MODE > 0
if DMG_MODE not in (0, 1, 2):
    raise ValueError(f"-uw_damage_swarm must be 0, 1 or 2, not {DMG_MODE}")


def dmg_swarm_on(mesh, tag):
    """the damage swarm and its variable on ``mesh``. Mode 2's proxy is the library's nodal reconstruction (continuous
    P1, Louis, 11 Dec: "P1 damage variable proxy ?"; continuous across the fault: "We don't have any really compelling
    reason for the two side to have different rules"), a node with no particle within one rung reading 0. (The cell
    fit, f3af3198, needs >= 5 particles in every cell: the 12-step test Q17yhMw2t left 26 % of the cells within 8 km of
    the fault empty and 60 % thin.)"""
    sw = uw.swarm.Swarm(mesh)
    if DMG_MODE == 2:
        try:
            # the lumped projection (Louis, 11 Dec: "I think I am just describing the proxy variable projection"):
            # each node the weighted mean of the particles in the cells around it, assembled through the mesh;
            # bounded, partition-independent, each side its own at the split. (The nodal reconstruction, linear
            # or bounded, needed a radius and shadow particles; at order 1 it overshot across the fault's step)
            var = uw.swarm.SwarmVariable(f"damage{tag}", sw, 1, proxy_location="nodes", proxy_degree=1,
                                         proxy_sampling="project", proxy_empty=0.0,
                                         proxy_min_weight=float(params.uw_damage_min_weight))
        except TypeError as err:
            raise RuntimeError("-uw_damage_swarm 2 needs underworld3 with SwarmVariable(proxy_sampling='project', "
                               f"proxy_min_weight=) (#1397 + library patch 63401310): {err}")
    else:
        var = uw.swarm.SwarmVariable(f"damage{tag}", sw, 1, proxy_location="cells", proxy_degree=1)
    return sw, var


if DMG_SWARM:
    # mode 1 lives here for good; mode 2 holds a restart's particles here until the first faulted mesh takes them
    dmg_swarm, dmg_var = dmg_swarm_on(base, "")
DMG_LOG = {}
_DMG_PAD = np.array([[0.5 * (r_o + r_i), 0.0]])       # one interior point every rank evaluates (no empty evaluations)


def _eval_at(expr, xy):
    """``expr`` at the points ``xy`` (global_evaluate, collective; a rank with none still takes part)"""
    pts = onto(np.vstack([np.asarray(xy, dtype=float).reshape(-1, 2), _DMG_PAD]))
    return np.asarray(uw.function.global_evaluate(expr, pts)).reshape(len(pts), -1)[:-1]


def dmg_xy():
    return np.asarray(dmg_swarm._particle_coordinates.data, dtype=float).reshape(-1, 2)


def dmg_migrate():
    """migrate the damage swarm, deleting lost points; skipped while it is empty everywhere (Swarm.migrate fails on an
    empty swarm: "negative dimensions are not allowed", job 5117). Collective."""
    if uw.mpi.comm.allreduce(len(dmg_xy())) > 0:
        dmg_swarm.migrate(delete_lost_points=True)


def dmg_carry(dst_swarm, dst_var):
    """mode 2: the damage particles carried onto a new swarm (on a new faulted mesh). Every rank gathers all of them
    (they are few), the library's add keeps each point on the one rank owning it there, and each kept particle takes
    its value by its coordinates. Collective."""
    from scipy.spatial import cKDTree
    parts = uw.mpi.comm.allgather(np.c_[dmg_xy(), np.asarray(dmg_var.array[:, 0, 0], dtype=float).reshape(-1)])
    allp = np.vstack([q for q in parts if len(q)]) if any(len(q) for q in parts) else np.zeros((0, 3))
    n = dst_swarm.add_particles_with_coordinates(np.ascontiguousarray(allp[:, :2]))   # every rank
    got = 0.0
    if n:
        new = np.asarray(dst_swarm._particle_coordinates.data, dtype=float).reshape(-1, 2)[-n:]
        dst_var.array[-n:, 0, 0] = allp[cKDTree(allp[:, :2]).query(new)[1], 2]
        got = float(np.sum(dst_var.array[-n:, 0, 0]))
    dst_var._update()
    # the particles' summed damage before and after (the hub, 11 Dec: show nothing is lost)
    return uw.mpi.comm.allreduce(n), len(allp), float(allp[:, 2].sum()), uw.mpi.comm.allreduce(got)


_BIRTH_BARY = np.array([[1 / 6, 1 / 6], [2 / 3, 1 / 6], [1 / 6, 2 / 3]])     # the degree-2 rule's points (barycentric)


def dmg_birth_points(mesh):
    """the integration points of every local cell of ``mesh``: x = v0 + J (xi + 1), xi + 1 = 2 x barycentric (the
    library's cell_affine_maps, as CellPolynomialProjector maps its centroids)"""
    from underworld3.cython.petsc_quadrature_fe import cell_affine_maps
    v0, invJ, _ = cell_affine_maps(mesh.dm)
    if not len(v0):
        return np.zeros((0, 2))
    J = np.linalg.inv(invJ)
    return (v0[:, None, :] + np.einsum("cij,pj->cpi", J, 2 * _BIRTH_BARY)).reshape(-1, 2)


def _dmg_scales():
    sp = (float(params.uw_damage_spacing_km) / MODEL_UNIT["km"] if float(params.uw_damage_spacing_km) > 0 else 0.4 * S)
    rk = (float(params.uw_damage_kernel_km) / MODEL_UNIT["km"] if float(params.uw_damage_kernel_km) > 0 else S)
    return sp, rk


def damage_to_base():
    """The base damage field from the particles: a Gaussian-weighted mean (sigma = kernel / 2, cut at the kernel)
    divided by max(sum of weights, uw_damage_fill x the sum a full cloud at the particles' spacing gives), so it fades where the
    particles thin out. The particles are few: every rank takes all of them (allgather). Collective."""
    from scipy.spatial import cKDTree
    sp, rk = _dmg_scales()
    sig = rk / 2.0
    w_full = 2.0 * np.pi * sig ** 2 / sp ** 2
    parts = uw.mpi.comm.allgather(np.c_[dmg_xy(), np.asarray(dmg_var.array[:, 0, 0], dtype=float)])
    allp = np.vstack([q for q in parts if len(q)]) if any(len(q) for q in parts) else np.zeros((0, 3))
    nodes = np.asarray(model_xy(gamma_b), dtype=float).reshape(-1, 2)
    out_v = np.zeros(len(nodes))
    if len(allp) and len(nodes):
        # every (node, particle) pair within the kernel at once (the ndarray form keeps zero distances: a particle
        # born on a node), then the weighted sums as two bincounts
        pairs = cKDTree(nodes).sparse_distance_matrix(cKDTree(allp[:, :2]), rk, output_type="ndarray")
        if len(pairs):
            w = np.exp(-0.5 * pairs["v"] ** 2 / sig ** 2)
            wsum = np.bincount(pairs["i"], weights=w, minlength=len(nodes))
            wd = np.bincount(pairs["i"], weights=w * allp[pairs["j"], 2], minlength=len(nodes))
            out_v = wd / np.maximum(wsum, float(params.uw_damage_fill) * w_full)
    gamma_b.array[:, 0, 0] = out_v


def damage_swarm_step(faulted_mesh, dt):
    """One step of the damage swarm: move (RK2, the split mesh's velocity, as advect_split), accumulate source x dt
    less healing at the new positions, give birth where damage is made and no particle is near, remove the healed
    particles where none is made, and set the base field (damage_to_base). Collective. Returns (particles, born,
    removed) over all ranks."""
    from scipy.spatial import cKDTree
    sp, _ = _dmg_scales()
    x0 = dmg_xy()
    if DMG_MODE == 2:                                  # the swarm is on the faulted mesh: the library's advection
        if uw.mpi.comm.allreduce(len(x0)) > 0:
            dmg_swarm.advection(faulted_mesh.v.sym, dt, order=2, restore_points_to_domain_func=onto)
    else:                                              # every rank evaluates, with or without particles
        v1 = _eval_at(faulted_mesh.v.sym, x0)
        v2 = _eval_at(faulted_mesh.v.sym, onto(x0 + 0.5 * dt * v1) if len(x0) else x0)
        if len(x0):
            dmg_swarm._particle_coordinates.data[...] = onto(x0 + dt * v2)
        dmg_migrate()
    # the source on the solver mesh (each side its own; the band's peak), slip's on the base
    src_expr = sympy.Max(faulted_mesh.edot_p.sym[0], 0)
    x = dmg_xy()
    src = _eval_at(src_expr, x).ravel()
    if SLIP_DAMAGE:
        src = src + np.maximum(_eval_at(slip_src_b.sym[0], x).ravel(), 0.0)
    if isinstance(heal_rate, sympy.Basic) and heal_rate.free_symbols:
        heal = _eval_at(heal_rate, x).ravel()
    else:
        heal = np.full(len(x), float(heal_rate))
    if len(x):
        d = np.asarray(dmg_var.array[:, 0, 0], dtype=float)
        dmg_var.array[:, 0, 0] = np.maximum(d + dt * (src - heal * d), 0.0)
    dmg_var._update()
    # birth: the base's P2 nodes (local) where the source exceeds the threshold, thinned to the spacing. Mode 2: the
    # faulted mesh's cells' integration points (a 3-point rule inside each local cell, by the library's affine cell
    # maps), on the partition the particles live on. Not its nodes: a node on the split is there once per side at the
    # same coordinates, and a particle born there lands in whichever side's cell the point location picks (the hub,
    # 11 Dec), while an integration point lies inside its own side's cell (Louis, 8 Dec: "seed the particle swarm from
    # integration points where damage is generated")
    if DMG_MODE == 2:
        cand = dmg_birth_points(faulted_mesh.mesh)
    else:
        cand = np.asarray(model_xy(gamma_b), dtype=float).reshape(-1, 2)
    csrc = _eval_at(src_expr, cand).ravel()
    if SLIP_DAMAGE:
        csrc = csrc + np.maximum(_eval_at(slip_src_b.sym[0], cand).ravel(), 0.0)
    smax = uw.mpi.comm.allreduce(float(csrc.max()) if len(csrc) else 0.0, op=__import__("mpi4py").MPI.MAX)
    thr = float(params.uw_damage_birth) * smax
    cand = cand[csrc > thr] if smax > 0 else cand[:0]
    x = dmg_xy()
    if len(cand) and len(x):
        cand = cand[cKDTree(x).query(cand)[0] > sp]
    if len(cand):                                      # thin the candidates among themselves (one per spacing cell)
        _, keep = np.unique(np.floor(cand / sp).astype(np.int64), axis=0, return_index=True)
        cand = cand[np.sort(keep)]
    # collective (it creates a communicator): every rank calls it, with or without candidates (job 5118 hung at step 0:
    # ranks with none went on into global_evaluate's barrier while the rest sat in ompi_comm_nextcid)
    born = dmg_swarm.add_particles_with_coordinates(np.ascontiguousarray(cand.reshape(-1, 2)))
    # a newborn continues the field so far (add keeps only the points this rank owns, so read it at the particles)
    d_new = _eval_at(dmg_var.sym[0] if DMG_MODE == 2 else gamma_b.sym[0],
                     dmg_xy()[-born:] if born else np.zeros((0, 2))).ravel()
    if born:
        dmg_var.array[-born:, 0, 0] = np.maximum(d_new, 0.0)
    # death: healed below eps where no damage is made
    x = dmg_xy()
    src_now = _eval_at(src_expr, x).ravel()
    gone = (np.asarray(dmg_var.array[:, 0, 0]) < float(params.uw_damage_eps)) & (src_now <= thr)
    if gone.any():
        xy = dmg_xy()
        xy[gone] = 0.0                                 # the annulus's centre: outside the mesh, dropped by migrate
        dmg_swarm._particle_coordinates.data[...] = xy
    dmg_migrate()
    dmg_var._update()
    t0 = time.perf_counter()
    if DMG_MODE == 2:          # the base field is the picture: the proxy read at the base's nodes
        gamma_b.array[:, 0, 0] = np.maximum(_eval_at(dmg_var.sym[0], model_xy(gamma_b)).ravel(), 0.0)
    else:
        damage_to_base()
    DMG_LOG["t_transfer"] = time.perf_counter() - t0
    DMG_LOG["heal_dt_max"] = uw.mpi.comm.allreduce(float(np.max(heal) * dt) if len(heal) else 0.0,
                                                   op=__import__("mpi4py").MPI.MAX)
    n = uw.mpi.comm.allreduce(len(dmg_xy()))
    return n, uw.mpi.comm.allreduce(int(born)), uw.mpi.comm.allreduce(int(gone.sum()))


def model_xy(var):
    """A mesh variable's DOF coordinates in model units (layer depths), the coordinates
    the DM, evaluate and this driver's geometry work in."""
    return var.coords


def swarm_xy():
    """The particles' coordinates in model units (layer depths)."""
    return crust_swarm.coords


def wrap(angle):
    return (angle + np.pi) % (2 * np.pi) - np.pi


def fault_trace(fault):
    """A fault's spine (from just above the outer wall to its tip) and the trace to cut
    (trace_inset() rungs inside the wall): the fault's ``points``, a polyline already at
    the rung spacing with its surface end above the wall."""
    spine = np.asarray(fault["points"], dtype=float)
    cut = cut_of(spine)
    if (BRIDGE == "curve" or int(params.uw_split_from_leaving)) and fault.get("spline_trench_depth") is not None:
        # the split never runs up into the flat run to the surface (tracked only): it starts at the leaving point at
        # the shallowest (at least four points kept, as steep_part)
        d = r_o - np.hypot(cut[:, 0], cut[:, 1])
        k = int(np.argmax(d >= float(fault["spline_trench_depth"]) - 1e-9)) if (d >= float(fault["spline_trench_depth"]) - 1e-9).any() else 0
        cut = cut[min(k, len(cut) - 4):]
    return spine, cut


def cut_of(spine):
    """The part of a spine to cut: the points trace_inset() rungs inside the wall, by depth, or with
    uw_split_inset_along by distance along the spine from its wall crossing, so the
    cut runs as close to the wall along the fault as the ladder does, and at least half a rung
    deep: a split node nearer the wall than a fraction of a cell shares a cell with a wall edge,
    which the split refuses ("the fault touches the domain boundary"). Along the fault alone, a
    fault dipping 10 degrees at the wall has its first node as little as 0.17 rungs deep; measured
    there, 0.20 rungs was refused at every band width, 0.24 placed on a wider band, 0.26 and
    deeper placed. Half a rung is what one rung along gives at 30 degrees, so steeper faults
    are cut as before."""
    r = np.hypot(spine[:, 0], spine[:, 1])
    if not params.uw_split_inset_along or r[0] <= r_o:
        return steep_part(spine[r <= r_o - trace_inset() * S])
    k = int(np.argmax(r < r_o))                     # the first point inside the wall (the spine starts above it)
    f = (r[k - 1] - r_o) / (r[k - 1] - r[k])        # the crossing on segment k-1 -> k
    cross = spine[k - 1] + f * (spine[k] - spine[k - 1])
    along = np.r_[np.zeros(k), np.linalg.norm(spine[k] - cross)
                  + np.r_[0.0, np.cumsum(np.linalg.norm(np.diff(spine[k:], axis=0), axis=1))]]
    return steep_part(spine[(np.arange(len(spine)) >= k) & (along >= trace_inset() * S - 1e-12) & (r <= r_o - 0.5 * S)])


def steep_part(cut):
    """With uw_split_min_dip_deg > 0, the part of a cut (ordered from the surface down) below the shallowest segment,
    counted up from the deep end, that dips less than that: the split stops where the fitted curve flattens (at least
    four points are kept)."""
    if float(params.uw_split_min_dip_deg) <= 0 or len(cut) < 5:
        return cut
    v = np.diff(cut, axis=0)
    mid = 0.5 * (cut[1:] + cut[:-1])
    er = mid / np.hypot(mid[:, 0], mid[:, 1])[:, None]
    down = -np.sum(v * er, axis=1)
    along = np.linalg.norm(v - (v * er).sum(axis=1)[:, None] * er, axis=1)
    flat = np.flatnonzero(np.degrees(np.arctan2(down, along)) < float(params.uw_split_min_dip_deg))
    k = int(flat[-1]) + 1 if len(flat) else 0
    return cut[min(k, len(cut) - 4):]


def trench_point(theta_hint, fallback):
    """The trench: the surface angle within 0.25 rad of ``theta_hint`` where the tangential surface velocity falls
    fastest toward +theta (the plates' strongest convergence), on 201 points just inside the wall, smoothed over 5;
    ``fallback`` when there is no flow yet. Collective."""
    th = theta_hint + np.linspace(-0.25, 0.25, 201)
    pts = np.c_[(r_o - 0.01) * np.cos(th), (r_o - 0.01) * np.sin(th)]
    v = np.asarray(uw.function.global_evaluate(V_b.sym, onto(pts))).reshape(-1, 2)
    v_t = -v[:, 0] * np.sin(th) + v[:, 1] * np.cos(th)
    if not np.all(np.isfinite(v_t)) or np.ptp(v_t) < 1.0e-6:
        return fallback
    g = np.gradient(np.convolve(v_t, np.ones(5) / 5, mode="same"), th)
    g[:3] = g[-3:] = np.inf
    return float(th[int(np.argmin(g))])


def nearest_on(points, poly):
    """For each point: the distance to the polyline and the fractional index of its nearest point on it."""
    dist, where = np.full(len(points), np.inf), np.zeros(len(points))
    for j, (p, q) in enumerate(zip(poly[:-1], poly[1:])):
        d = q - p
        s = np.clip(((points - p) @ d) / max(d @ d, 1e-30), 0.0, 1.0)
        r = np.linalg.norm(points - (p + s[:, None] * d), axis=1)
        m = r < dist
        dist[m], where[m] = r[m], j + s[m]
    return dist, where


def shift_by_fault(points, new_faults, old_faults, n=201):
    """Points moved by their fault's displacement (uw_warm_shift): for each fault in both sets, the old and new lines
    below the surface paired by fraction of length; a point takes the displacement (old minus new) at its nearest point
    on the new line, in full within the largest displacement plus a rung of it, fading to none three rungs further."""
    out = np.array(points, dtype=float)
    old = {f["name"]: f for f in old_faults}
    for f in new_faults:
        if f["name"] not in old:
            continue
        a = by_fraction(line_inside(np.asarray(f["points"], dtype=float))[0], n)
        b = by_fraction(line_inside(np.asarray(old[f["name"]]["points"], dtype=float))[0], n)
        disp = b - a
        d0 = float(np.linalg.norm(disp, axis=1).max()) + S
        dist, where = nearest_on(points, a)
        w = np.clip(1.0 - (dist - d0) / (3.0 * S), 0.0, 1.0)
        k = np.clip(where, 0, n - 1)
        lo = np.floor(k).astype(int)
        hi = np.minimum(lo + 1, n - 1)
        frac = (k - lo)[:, None]
        out += w[:, None] * ((1 - frac) * disp[lo] + frac * disp[hi])
    return out


def by_fraction(line, n=101):
    """A polyline resampled at n points evenly in fraction of its length."""
    seg = np.linalg.norm(np.diff(line, axis=0), axis=1)
    s = np.r_[0.0, np.cumsum(seg)]
    f = np.linspace(0.0, s[-1], n)
    return np.c_[np.interp(f, s, line[:, 0]), np.interp(f, s, line[:, 1])]


def depth_crossing(line, z):
    """The angle where a polyline (ordered from the surface down) first reaches depth z (model units); None if not."""
    d = r_o - np.hypot(line[:, 0], line[:, 1])
    th = np.unwrap(np.arctan2(line[:, 1], line[:, 0]))
    for i in range(len(line) - 1):
        if (d[i] - z) * (d[i + 1] - z) <= 0 and d[i] != d[i + 1]:
            return float(th[i] + (z - d[i]) / (d[i + 1] - d[i]) * (th[i + 1] - th[i]))
    return None


def fault_checks(used, fit, slip_max):
    """Where the fault in use (``used``, the faults the solve ran on) sits against the physics: the fresh fit, the
    slab's thermal top, the trench and the plates' convergence (uw_check_*). Returns (record, flags). Collective."""
    if not used:
        return {}, []
    km, cm = MODEL_UNIT["km"], MODEL_UNIT["cm_yr"]
    line, th_top = line_inside(np.asarray(used[0]["points"], dtype=float))
    rec, flags = {}, []
    if fit:
        new, _ = line_inside(np.asarray(fit[0]["points"], dtype=float))
        rec["fit_km"] = float(np.linalg.norm(by_fraction(line) - by_fraction(new), axis=1).max() * km)
        if rec["fit_km"] > float(params.uw_check_fit_km):
            flags.append("fit")
    slab = {}
    for z_km in (100.0, 200.0, 300.0):
        z = z_km / km
        th_f = depth_crossing(line, z)
        if th_f is None:
            continue
        th = th_f + np.linspace(-0.1, 0.1, 241)
        r = r_o - z
        T = np.asarray(uw.function.global_evaluate(T_b.sym, onto(np.c_[r * np.cos(th), r * np.sin(th)]))).ravel()
        i = int(np.argmin(T))
        half = 0.5 * (T[i] + float(np.median(T)))
        a, b = i, i
        while a > 0 and T[a - 1] < half:
            a -= 1
        while b < len(T) - 1 and T[b + 1] < half:
            b += 1
        # signed from the slab's top edge (its overriding side, +theta for a dip below 90 degrees): > 0 into the wedge
        # (a fault behind the hinge), < 0 into the slab (a fault cutting through it or lying under it)
        over = 1.0 if params.uw_dip < 90 else -1.0
        edge = th[b] if over > 0 else th[a]
        gap = over * (th_f - edge) * r * km
        slab[f"{z_km:.0f}"] = round(float(gap), 1)
    rec["slab_km"] = slab
    if slab and max(abs(g) for g in slab.values()) > float(params.uw_check_slab_km):
        flags.append("slab")
    if "oref" in markers:     # the fault against the passive (never re-seeded) line, less the fault's offset above it
        xy = np.asarray(swarm_xy(), dtype=float).reshape(-1, 2)
        mine = xy[np.asarray(markers["oref"][0].array[:, 0, 0]).ravel() > 0.5]
        Q = np.c_[uw.utilities.gather_data(mine[:, 0], bcast=True), uw.utilities.gather_data(mine[:, 1], bcast=True)]
        dq, tq = r_o - np.hypot(Q[:, 0], Q[:, 1]), np.arctan2(Q[:, 1], Q[:, 0])
        ref = {}
        for z_km in (100.0, 200.0, 300.0):
            z = z_km / km
            th_f = depth_crossing(line, z)
            m = (np.abs(dq - z) < 8.0 / km) if len(Q) else np.zeros(0, dtype=bool)
            if th_f is None or not m.any():
                continue
            m &= np.abs(wrap(tq - th_f)) < 0.1
            if m.any():
                d = abs(float(np.median(wrap(tq[m] - th_f)))) * (r_o - z) * km
                ref[f"{z_km:.0f}"] = round(d - float(model.fault_above_ocrust) * km, 1)
        rec["ref_km"] = ref
    th_100 = depth_crossing(line, 100.0 / km)
    th_tr = trench_point(th_100 if th_100 is not None else th_top, th_top)
    rec["top_km"] = float(abs(wrap(th_top - th_tr)) * r_o * km)
    if rec["top_km"] > float(params.uw_check_top_km):
        flags.append("top")
    off = np.r_[np.linspace(-1000.0, -300.0, 8), np.linspace(300.0, 1000.0, 8)] / (r_o * km)
    th = th_tr + off
    pts = np.c_[(r_o - 0.01) * np.cos(th), (r_o - 0.01) * np.sin(th)]
    v = np.asarray(uw.function.global_evaluate(V_b.sym, onto(pts))).reshape(-1, 2)
    v_t = -v[:, 0] * np.sin(th) + v[:, 1] * np.cos(th)
    conv = float(v_t[:8].mean() - v_t[8:].mean())
    rec["convergence_cm_yr"] = conv * cm
    rec["slip_cm_yr"] = float(slip_max) * cm if np.isfinite(slip_max) else float("nan")
    if conv * cm > 0.05 and np.isfinite(slip_max):
        rec["slip_ratio"] = float(slip_max / conv)
        if rec["slip_ratio"] > float(params.uw_check_slip_ratio):
            flags.append("slip")
    rec["flags"] = flags
    return rec, flags


def trace_inset():
    """How many rungs inside the wall a trace stops: uw_split_inset (the cut cannot
    reach the wall; the weak plane covers the rest)."""
    return float(params.uw_split_inset)


def fault_network(host, faults):
    """The fitted faults as one library fault network (uw.meshing.FaultNetwork: each fault
    given once, the part to cut as its trace), realised on ``host`` as ladder bands split
    along their rungs, with no refinement of the network's own (max_levels=0: the host is
    the base mesh, whose coarse levels the solver keeps). Returns the network (its mesh,
    its band and footprint masks in ``info``, a retained uw.meshing.Surface per fault)
    and each fault's spine and cut. The fill-ring self-crossing check gives a false
    positive when a ring runs along mesh nodes collinear to round-off (the annulus has a
    line of them at theta = 0); a wider band or margin moves the ring off it."""
    pieces = [(f["name"],) + fault_trace(f) for f in faults]
    # Every set places in serial; in parallel the "gather" seam handling can reach
    # the domain wall when several bands sit close together (measured: four bands
    # within 11 degrees on 7 ranks), so the ligament seams are the last resort.
    # The ligament seams need the network mesher (one CAD call for all the bands, spines
    # embedded), which also does without the gather. Its levels do not nest, so it is
    # the last resort.
    # (the network mesher with ligament seams DEADLOCKED in parallel on a four-band set,
    # 2026-10-18: one rank raised inside the CAD call, the others waited; not retried)
    seams = str(params.uw_fault_seams)      # "gather" (one rank carves a straddling band) or "conform" (2-D: the
                                             # band meshed through the partition seam, each rank its own side)
    # the ladder only takes "gather"; any other seam mode needs the network mesher
    mesher = "ladder" if seams == "gather" else "network"
    attempts = [(1, 0.7, 1.0, seams, mesher), (1, 0.7, 1.25, seams, mesher),
                (2, 0.7, 1.0, seams, mesher), (1, 0.7, 1.5, seams, mesher)]
    for n, (rings, clearance, widen, seams, mesher) in enumerate(attempts):
        try:
            net = uw.meshing.FaultNetwork([(name, trace) for name, _, trace in pieces])
            net.prepare(h=S, verbose=False)
            net.build(base=host, width=W * widen, realisation="split", mesher=mesher, max_levels=0,
                      margin_rings=rings, carve_clearance=clearance, seams=seams)
            if n:
                uw.pprint(f"  placed with margin_rings {rings}, clearance {clearance}, width x{widen}, "
                          f"seams {seams}, mesher {mesher}")
            cuts = dict(net.prepared)           # the traces as the network cut them
            return net, {name: (spine, np.asarray(cuts[name], dtype=float)) for name, spine, _ in pieces}
        except (RuntimeError, ValueError) as err:
            # "touches the domain boundary" (fault_split) and "meshed to area ... against CAD" (the ribbon assembly)
            # are job 4400's two refusals (earth_recipe_movie's first try, steps 107 and 81): a wider band places both.
            # "not rank-local" (addon_partition, 2026-11-14): on a 4 km focused mesh at 26 ranks the placed mesh held,
            # on the band's rank, two surface cells past the band's shallow end that the host had on the next rank;
            # each of the three later attempts placed the same fault
            retryable = any(s in str(err) for s in ("crosses itself", "domain wall", "ligament", "seam",
                                                    "touches the domain boundary", "meshed to area",
                                                    "not rank-local"))
            if not retryable or n == len(attempts) - 1:
                raise RuntimeError(str(err))


def fault_depth_cap():
    """The deepest a fault may reach: uw_fault_depth_max_km."""
    return float(model.fault_depth_max)


def segment_distance(points, a, b):
    ab = b - a
    s = np.clip(((points - a) @ ab) / max(ab @ ab, 1e-30), 0.0, 1.0)
    return np.linalg.norm(points - (a + s[:, None] * ab), axis=1)


def _num(x, kind=float):
    return None if x is None else kind(x)


def nonlinear_record(info):
    """One nonlinear solve's numbers from the rotated loop's info dict. fnorm_rest, ref,
    rnorm_history and line_search_alpha come with a library addition and are None before."""
    its = _num(info.get("nonlinear_iterations"), int)
    switch = _num(info.get("continuation_switch_iteration"), int)
    picard = switch if switch is not None else its
    F0, F_rest, F_final = _num(info.get("rnorm0")), _num(info.get("fnorm_rest")), _num(info.get("rnorm"))
    F_ref = _num(info.get("ref"))
    if F_ref is None and F_rest is not None and F0 is not None:
        F_ref = max(F0, F_rest)
    alpha = info.get("line_search_alpha")
    alpha = None if alpha is None else [float(a) for a in alpha]
    history = info.get("rnorm_history")
    return {"F0": F0, "F_rest": F_rest, "F_ref": F_ref, "F_final": F_final,
            "rel_final": F_final / F_ref if F_final is not None and F_ref else None,
            "converged": bool(info.get("converged")), "nonlinear_its": its, "picard_its": picard,
            "switch_iteration": switch,
            "newton_its": its - picard if its is not None and picard is not None else None,
            "F_history": None if history is None else [float(r) for r in history],
            "line_search_alpha": alpha,
            "line_search_cutbacks": None if alpha is None else sum(a < 1.0 for a in alpha)}


def solver_record(info, attempts, start, caught, wall):
    """The step's "solver" sub-record: the nonlinear numbers summed over the attempts (the
    first attempt's F0, the kept attempt's final state: the cold retry's unless the warm one ended
    closer, -uw_retry_keep), the kept attempt's linear solves, the preconditioner fallbacks among
    the warnings caught, and the solve's wall times."""
    kept = next((a for a in attempts if a.get("kept")), attempts[-1])
    rec = dict(kept)
    rec["kept"] = None if len(attempts) == 1 else ("warm" if kept is attempts[0] else "cold")
    rec["F0"] = attempts[0]["F0"]
    for key in ("nonlinear_its", "picard_its", "newton_its", "line_search_cutbacks"):
        values = [a[key] for a in attempts]
        rec[key] = None if any(v is None for v in values) else sum(values)
    if len(attempts) > 1:
        rec["switch_iteration"] = None if attempts[-1]["switch_iteration"] is None else \
            attempts[0]["nonlinear_its"] + attempts[-1]["switch_iteration"]

    def ints(x):
        if x is None:
            return None
        return [int(v) for v in x] if np.ndim(x) else int(x)

    def summary(x):
        x = [] if x is None else list(np.atleast_1d(x))
        return (float(np.mean(x)), int(np.max(x))) if x else (None, None)

    ksp, vel, pres = ints(info.get("ksp_its")), ints(info.get("vel_its_last")), ints(info.get("pres_its_last"))
    (om, ox), (vm, vx), (pm, px) = summary(ksp), summary(vel), summary(pres)
    keep = ("custom_mg", "fell back", "fallback", "default preconditioner")
    rec.update({
        "start": start, "cold_retry": len(attempts) > 1, "attempts": attempts,
        "ksp_its": ksp, "vel_its": vel, "pres_its": pres,
        "ksp_summary": {"outer_mean": om, "outer_max": ox, "vel_mean": vm, "vel_max": vx,
                        "pres_mean": pm, "pres_max": px},
        "velocity_pc": info.get("velocity_pc"), "velocity_pc_type": info.get("velocity_pc_type"),
        "schur_pre": info.get("schur_pre"),
        "operator_reused": bool(info.get("rotation_reused")) and bool(info.get("workspace_reused")),
        "pc_fallbacks": sorted({str(w.message)[:200] for w in caught
                                if any(k in str(w.message) for k in keep)}),
        "wall": {k: round(v, 3) for k, v in wall.items()}})
    return rec


def polyline_distance(points, poly):
    """The distance from each of ``points`` to the polyline ``poly``."""
    poly = np.asarray(poly, dtype=float)
    return np.min([segment_distance(points, poly[i], poly[i + 1]) for i in range(len(poly) - 1)], axis=0)


def segment_side(points, poly):
    """For each point: the distance to the polyline and the side of it (+1 / -1, the sign of the nearest segment's
    direction crossed with the offset)."""
    dist, side = np.full(len(points), np.inf), np.zeros(len(points))
    for p, q in zip(poly[:-1], poly[1:]):
        d = q - p
        s = np.clip(((points - p) @ d) / max(d @ d, 1e-30), 0.0, 1.0)
        off = points - (p + s[:, None] * d)
        r = np.linalg.norm(off, axis=1)
        m = r < dist
        dist[m], side[m] = r[m], np.sign(d[0] * off[m, 1] - d[1] * off[m, 0])
    return dist, side


def line_inside(spine):
    """The fault's line inside the mantle, from where it crosses the surface (the stored line runs on above the
    surface over the incoming plate), and the angle of its first point inside."""
    r = np.hypot(spine[:, 0], spine[:, 1])
    k = int(np.argmax(r < r_o))                     # the first point inside
    line = spine[k:]
    if k > 0:
        f = (r[k - 1] - r_o) / (r[k - 1] - r[k])
        line = np.vstack([spine[k - 1] + f * (spine[k] - spine[k - 1]), line])
    return line, np.arctan2(spine[k, 1], spine[k, 0])


def overriding_side(line, th):
    """segment_side's sign on the overriding plate's side of the fault ``line``: the side of a probe 0.02 rad
    toward the overriding plate (+theta for a dip below 90 degrees) just under the surface at the fault's top
    ``th``."""
    over = 1.0 if params.uw_dip < 90 else -1.0
    probe = (r_o - 0.002) * np.array([np.cos(th + over * 0.02), np.sin(th + over * 0.02)])
    return segment_side(probe[None, :], line)[1][0]


def polyline_gap(a, b):
    """The largest distance between two polylines, either way (Hausdorff)."""
    a, b = np.asarray(a, dtype=float), np.asarray(b, dtype=float)
    return float(max(polyline_distance(a, b).max(), polyline_distance(b, a).max()))


def resample_polyline(poly, spacing, block):
    """``poly`` resampled by arc length at about ``spacing``, with a multiple of ``block``
    segments (the chain levels subsample by 2^k)."""
    poly = np.asarray(poly, dtype=float)
    s = np.r_[0.0, np.cumsum(np.linalg.norm(np.diff(poly, axis=0), axis=1))]
    n = block * max(1, int(round(s[-1] / (block * spacing))))
    t = np.linspace(0.0, s[-1], n + 1)
    return np.c_[np.interp(t, s, poly[:, 0]), np.interp(t, s, poly[:, 1])]


def division_record(spine, width):
    """The division a ladder was built on: its rung count, the rung length (mean, min, max) and the band width."""
    seg = np.linalg.norm(np.diff(np.asarray(spine, dtype=float), axis=0), axis=1)
    return {"rungs": int(len(seg) + 1), "rung_mean": float(seg.mean()), "rung_min": float(seg.min()),
            "rung_max": float(seg.max()), "width": float(width)}


STUB_MAX = 0.1   # model units (290 km); see stub_length


def stub_length(d):
    """How far the fault's line runs on above the wall along its top direction ``d`` (map coordinates, unit, Y = -depth):
    to 0.02 above the wall, at most STUB_MAX. Uncapped (to 4ef92c0) a top that meets the surface flat made the stub
    0.02 / sin(dip) long: 6,800 km at Q17y's 0.4 deg, and with -uw_fault_attach_radius_km -1 (Q17g, 2026-12-01) up to
    ~250,000 km wrapped round the annulus many times, 15,000 rungs at step 10 and the step out of memory at 88G. The
    stub is outside the domain; capped it ends just above the wall on a flat top, as the first 290 km did before."""
    return min(0.02 / max(-d[1], 1e-6), STUB_MAX)


def crust_spline_points(faults):
    """The fault on a smoothing spline through the melange layer's centre line, in arc length.
    In map coordinates (X = r_o theta about the trench hint, Y = -depth):
    marching from the incoming plate 0.35 outboard of the hint toward the trench in steps of
    0.005, each point re-centred on the median normal offset of the melange within +-0.005 along and
    +-3 thicknesses across, the direction the chord over the last 4 steps, down to the cap + 0.06;
    then the melange within 3 thicknesses of that line binned by arc length (0.005), the bin medians
    fitted with a smoothing spline in X(s) and Y(s) (lam = uw_spline_length_km^4 / 0.005, weights
    sqrt(count)). The fault is the curve from where it lies one melange thickness deeper than its
    level on the incoming plate (the trench) to the depth cap; above that point it runs to the
    wall along the curve's own tangent there, with a stub to 0.02 above the wall; resampled at the
    rung spacing. The fit sets no dip at the top (Louis, 2026-11-14: "the fit, at least should not
    enforce a steep continuation of the fault"): the run was the curve's mean slope over the next
    0.015 of depth, 1.3 to 1.5 times steeper than the curve where it starts. How shallow a fault the
    mesh can carry is the placement's to refuse; info["spline_top_dip"] records the run's dip.
    With uw_fault_top plate or bounded the run is replaced by a link to the surface point where the
    plates part, or by the tangent run held within uw_fault_link_km of the leaving point; with
    uw_fault_jump_rungs > 0 the result moves at most that many rungs from the fault in use.
    The curve may turn past vertical. Collective. Returns (points, theta, dip, depth,
    info) or None; tested offline on 12 stored checkpoints (scratchpad arcfit_centre,
    2026-11-12)."""
    from scipy.interpolate import make_smoothing_spline
    from scipy.spatial import cKDTree
    # the fit's length scale: the march's window and band, the leaving point's tolerance. It was the melange's thickness;
    # a thin melange (1 km, Louis 19 Dec) shrank the window to +-0.5 km and the march stopped at the first bend (Q17yhMqM
    # step 0). -uw_fit_layer_km sets it apart from the melange (0: the melange's thickness, as before)
    fit_t = float(model.fit_layer) if float(params.uw_fit_layer_km) > 0 else crust_thick
    cap, ct, ds, band = fault_depth_cap(), fit_t, 0.005, 3.0 * fit_t
    L0 = 0.0                                         # the followed layer's depth on the incoming plate (its top)
    if FOLLOW_OCRUST:                                # the oceanic-crust line: a narrower band, from its own depth
        band, L0 = 1.5 * fit_t, float(model.ocrust_depth)
    xy = np.asarray(swarm_xy(), dtype=float)
    marker = np.asarray((markers["ocrust"][0] if FOLLOW_OCRUST else crust_var).array[:, 0, 0]).ravel()
    keep = marker > 0.5
    P = np.c_[uw.utilities.gather_data(xy[keep, 0], bcast=True), uw.utilities.gather_data(xy[keep, 1], bcast=True)]
    depth = r_o - np.hypot(P[:, 0], P[:, 1])
    theta = np.arctan2(P[:, 1], P[:, 0])
    if faults:
        hint = float(faults[0]["theta"])
    else:                                            # the subducted cluster that goes deepest
        sub = (depth > L0 + 1.25 * ct) & (depth <= cap + 2 * ct)
        if sub.sum() < 12:
            return None
        o = np.argsort(theta[sub])
        pieces = np.split(o, np.flatnonzero(np.diff(theta[sub][o]) > 0.03) + 1)
        piece = max(pieces, key=lambda p: depth[sub][p].max())
        hint = float(theta[sub][piece][np.argmin(depth[sub][piece])])
    X0 = r_o * hint
    Xd = X0                                          # where the slab is looked for at depth
    if faults:                                       # near the fault in use below half the cap (from 28 Nov always: a
                                                     # slab lying at ~25 deg took its deep part > 0.3 from the top, Q17c)
        old = np.asarray(faults[0]["points"], dtype=float)
        at = (r_o - np.hypot(old[:, 0], old[:, 1]) > 0.5 * cap)
        if at.any():
            Xd = r_o * (hint + float(np.median(wrap(np.arctan2(old[at, 1], old[at, 0]) - hint))))
    M = np.c_[r_o * (hint + wrap(theta - hint)), -depth]
    M = M[(np.abs(M[:, 0] - X0) < r_o * 0.8) & (depth < cap + 0.11)]   # 0.8 (was 0.4): room for a slab lying flat
    dep = -M[:, 1]
    sh = np.abs(dep - L0) < 0.5 * ct if FOLLOW_OCRUST else dep < 0.5 * ct
    deep = (dep > 0.5 * cap) & (dep < cap + 2 * ct) & (np.abs(M[:, 0] - Xd) < 0.3)
    if sh.sum() < 4 or deep.sum() < 12:
        where = "the fault in use at depth" if Xd != X0 else "the wall"
        uw.pprint(f"  {FIT_NAME} (spline): no subducted marker below cap/2 within 0.3 of {where}, or none on the plate")
        return None
    inc = 1.0 if np.median(M[sh, 0]) > np.median(M[deep, 0]) else -1.0
    left = lambda t: np.c_[-t[:, 1], t[:, 0]] if t.ndim == 2 else np.array([-t[1], t[0]])
    tree = cKDTree(M)
    x_start = X0 + inc * 0.35
    if faults and Xd != X0:
        # with a fault in use, from the slab at depth (Xd) out along the incoming plate: the first stretch of 0.1 where
        # the layer lies at its own depth in 8 of 10 bins of 0.01, and 0.35 beyond where it begins (as far out on the
        # flat plate as the start from the top always was), but no further than 0.05 short of where that run of
        # occupied stretches ends. From the fault's top (X0 + 0.35) the march began past the young plate's line once
        # that top had run 2,800 km out along the plate (Q10c/Q17c); from Xd + 0.35 it began on the plate's sag 20 km
        # below the layer's depth (Q17c step 140); 0.05 into the flat stretch (d087202) was too near the bend: the
        # fitted top came out at ~47 deg and the march lost the line at 55-130 km (B15-B45, 28 Nov)
        u = inc * (M[sh, 0] - Xd)                    # distance out from the slab along the plate
        occ = np.zeros(int(0.8 * r_o / 0.01) + 12, dtype=bool)
        occ[(u[(u > 0) & (u < 0.8 * r_o)] / 0.01).astype(int)] = True
        run = np.convolve(occ.astype(int), np.ones(10, dtype=int), "valid") >= 8
        if run.any():
            k0 = int(np.argmax(run))
            k1 = k0 + (int(np.argmin(run[k0:])) if not run[k0:].all() else len(run) - k0)
            x_start = Xd + inc * 0.01 * min(k0 + 35, max(k0 + 5, k1 + 5))
    pts, t, miss = [np.array([x_start, -(L0 if FOLLOW_OCRUST else 0.5 * ct)])], np.array([-inc, 0.0]), 0
    links, KM_PER = [], MODEL_UNIT["km"]               # uw_fit_gap_km's links: [length, lateral offset] in km
    for _ in range(600):                             # the march along the layer's centre
        q = pts[-1] + ds * t
        idx = tree.query_ball_point(q, 0.02)
        if idx:
            rel = M[idx] - q
            a, n = rel @ t, rel @ left(t)
            m = (np.abs(a) < ds) & (np.abs(n) < band)
            if m.sum() >= 3:
                q, miss = q + np.median(n[m]) * left(t), -1
        if miss >= 0 and float(model.fit_gap) > 0:     # too few here: link to the nearest particle ahead (uw_fit_gap_km)
            gap = float(model.fit_gap)
            base_pt = pts[-1]
            near = tree.query_ball_point(base_pt + 0.5 * gap * t, 0.5 * gap + band)
            if near:
                rel = M[near] - base_pt
                a, n = rel @ t, rel @ left(t)
                ahead = (a > 0.25 * ds) & (a <= gap) & (np.abs(n) < band)
                if ahead.any():
                    k = np.flatnonzero(ahead)[np.argmin(a[ahead])]
                    land = base_pt + a[k] * t + n[k] * left(t)
                    # at least two particles within a march step of the landing point (hub review: not one stray)
                    if len(tree.query_ball_point(land, ds)) >= 2:
                        links.append([round(float(a[k]) * KM_PER, 1), round(float(n[k]) * KM_PER, 1)])
                        q, miss = land, -1
        miss += 1
        if miss > 6:
            break
        pts.append(q)
        if len(pts) >= 5:
            d = pts[-1] - pts[-5]
            t = d / np.linalg.norm(d)
        if -q[1] > cap + 0.06:
            break
    C = np.array(pts)
    end_at = str(params.uw_spline_end)
    if end_at not in ("cap", "crust"):
        raise ValueError(f"-uw_spline_end must be cap or crust, not {end_at!r}")
    reach = cap - 0.03 if end_at == "cap" else float(model.fault_depth_min)
    if -C[-1, 1] < reach:                            # the slab's stretched melange layer thins out
        uw.pprint(f"  {FIT_NAME} (spline): the march along the melange layer stopped at depth {-C[-1, 1]:.3f}")
        return None
    lam = float(model.spline_length) ** 4 / ds
    side = str(params.uw_spline_side)
    if side not in ("centre", "base"):
        raise ValueError(f"-uw_spline_side must be centre or base, not {side!r}")
    # pass 1: bin medians about the marched line -> the centre line; with side "base", pass 2: about that centre
    # line, the quantile with 10 % of the band toward the plate interior beyond it (the layer's base)
    stats = ("median",) + (("base",) if side == "base" else ())
    for stat in stats:
        sc = np.r_[0, np.cumsum(np.linalg.norm(np.diff(C, axis=0), axis=1))]
        Cd = np.c_[np.interp(np.arange(0, sc[-1], 0.001), sc, C[:, 0]), np.interp(np.arange(0, sc[-1], 0.001), sc, C[:, 1])]
        s_d = np.r_[0, np.cumsum(np.linalg.norm(np.diff(Cd, axis=0), axis=1))]
        tg = np.gradient(Cd, axis=0)
        tg /= np.linalg.norm(tg, axis=1)[:, None]
        _, k = cKDTree(Cd).query(M)
        rel = M - Cd[k]
        s_p, n_p = s_d[k] + (rel * tg[k]).sum(1), (rel * left(tg[k])).sum(1)
        inb = (np.abs(n_p) < band) & (s_p > s_d[0]) & (s_p < s_d[-1])
        b = np.digitize(s_p[inb], np.arange(s_d[0], s_d[-1] + ds, ds))
        ss, off, cnt = [], [], []
        for j in np.unique(b):
            v = n_p[inb][b == j]
            if len(v) >= 1:                          # weighted by sqrt(count): the slab's stretched melange is sparse
                ss.append(s_p[inb][b == j].mean())
                # + inc * left points into the plate interior (the march runs from the incoming plate to the slab)
                off.append(np.median(v) if stat == "median" else inc * np.quantile(inc * v, 0.9))
                cnt.append(len(v))
        ss, off, w = np.array(ss), np.array(off), np.sqrt(np.array(cnt, float))
        if len(ss) < 12:
            uw.pprint(f"  {FIT_NAME} (spline): too few melange bins along the layer")
            return None
        Cs = np.c_[np.interp(ss, s_d, Cd[:, 0]), np.interp(ss, s_d, Cd[:, 1])]
        ts = np.c_[np.interp(ss, s_d, tg[:, 0]), np.interp(ss, s_d, tg[:, 1])]
        ts /= np.linalg.norm(ts, axis=1)[:, None]
        Z = Cs + off[:, None] * left(ts)
        s_end = None
        if end_at == "crust" and stat == stats[-1]:  # the layer's end down the slab, and the bins beyond it dropped
            n = np.array(cnt, float)
            on_plate = (ss > ss[0] + 0.02) & (ss < ss[0] + 0.15)
            thin = float(params.uw_spline_end_frac) * np.median(n[on_plate] if on_plate.any() else n)
            low = np.flatnonzero((ss >= ss[0] + 0.15) & ((n < thin) | (np.diff(ss, prepend=ss[0]) > 1.5 * ds)))
            if len(low):
                j = int(low[0])
                run, n_j = (ds, 0.0) if ss[j] - ss[j - 1] > 1.5 * ds else (ss[j] - ss[j - 1], n[j])
                s_end = ss[j - 1] + run * float(np.clip((n[j - 1] - thin) / max(n[j - 1] - n_j, 1e-12), 0.0, 1.0))
                ss, Z, w = ss[:j], Z[:j], w[:j]
                if len(ss) < 12:
                    uw.pprint(f"  {FIT_NAME} (spline): too few melange bins along the layer")
                    return None
        w = w / w.mean()
        sx = make_smoothing_spline(ss, Z[:, 0], w=w, lam=lam)
        sy = make_smoothing_spline(ss, Z[:, 1], w=w, lam=lam)
        sf = np.arange(ss[0], ss[-1], 0.0005)
        F = np.c_[sx(sf), sy(sf)]
        if s_end is not None and s_end > sf[-1] and len(F) > 10:
            e = F[-1] - F[-11]                       # straight over the part of a bin from the last one kept to the end
            F = np.vstack([F, F[-1] + np.outer(np.arange(0.0005, s_end - sf[-1] + 1e-9, 0.0005), e / np.linalg.norm(e))])
        C = F                                        # the next pass's reference
    line_only = bool(int(params.uw_fit_line_only)) and FOLLOW_OCRUST
    def fault_offset(line_xy):
        """the fault's offset above the oceanic-crust line at each line point (model units): one value, or with
        uw_fault_above_ocrust_deep_km >= 0 a ramp in the line's depth (-y in this frame)"""
        off = np.full(len(line_xy), float(model.fault_above_ocrust))
        if float(params.uw_fault_above_ocrust_deep_km) >= 0:
            d = -np.asarray(line_xy)[:, 1]
            f = np.clip((d - float(model.fault_offset_switch)) / max(float(model.fault_offset_ramp), 1e-9), 0.0, 1.0)
            off = off + (float(model.fault_above_ocrust_deep) - off) * f
        return off[:, None]
    if line_only:
        # the fit: the line's curve, and where it leaves the plate's level (found on the line)
        Lc = F
        lz = -Lc[:, 1]
        sL = np.r_[0, np.cumsum(np.linalg.norm(np.diff(Lc, axis=0), axis=1))]
        flatL = (sL > 0.02) & (sL < 0.15)
        zL = float(np.median(lz[flatL])) if flatL.any() else L0
        kdL = int(np.argmax(lz > 0.05))
        aboveL = np.flatnonzero(lz[:kdL] <= zL + ct)
        ktL = int(aboveL[-1]) + 1 if len(aboveL) else 0
        # the build: the curve below the leaving point, uw_fault_above_ocrust_km toward the overriding plate
        tf = np.gradient(Lc, axis=0)
        tf /= np.linalg.norm(tf, axis=1)[:, None]
        F = (Lc - inc * fault_offset(Lc) * left(tf))[ktL:]
    elif FOLLOW_OCRUST:
        # the fault uw_fault_above_ocrust_km above the line, toward the overriding plate (- inc * left)
        tf = np.gradient(F, axis=0)
        tf /= np.linalg.norm(tf, axis=1)[:, None]
        F = F - inc * fault_offset(F) * left(tf)
    fd = -F[:, 1]
    sF = np.r_[0, np.cumsum(np.linalg.norm(np.diff(F, axis=0), axis=1))]
    if line_only:                                    # the leaving point is the line's: the built fault starts there
        z_flat, kt = zL - float(model.fault_above_ocrust), 0
    else:
        flat = (sF > 0.02) & (sF < 0.15)
        z_flat = float(np.median(fd[flat])) if flat.any() else 0.5 * ct
        kd = int(np.argmax(fd > 0.05))
        above = np.flatnonzero(fd[:kd] <= z_flat + ct)
        kt = int(above[-1]) + 1 if len(above) else 0
    if end_at == "crust":
        if fd.max() < float(model.fault_depth_min):
            uw.pprint(f"  {FIT_NAME} (spline): the melange layer ends at depth {fd.max():.3f}, above uw_fault_depth_min_km")
            return None
        if not (fd[kt:] >= cap).any():
            uw.pprint(f"  {FIT_NAME} (spline): the fault ends with the melange layer, at depth {fd.max():.3f}")
    elif fd.max() < cap - 0.03:
        uw.pprint(f"  {FIT_NAME} (spline): the curve reaches only {fd.max():.3f}, short of the cap less 0.03")
        return None
    elif not (fd[kt:] >= cap).any():
        # within 0.03 of the cap (the starting slab's melange layer reaches ~0.142, and the subducted
        # layer's lattice stretches until a 0.01 of depth can hold no particle): the curve carried on to the cap
        # along its own direction over its last 0.01
        kd = int(np.argmax(fd))
        ke = int(np.argmax(sF >= sF[kd] - 0.01))
        e = F[kd] - F[ke]
        e = e / max(np.linalg.norm(e), 1e-12)
        if e[1] >= -1e-3:
            uw.pprint(f"  {FIT_NAME} (spline): the curve's deep end does not descend")
            return None
        F = np.vstack([F[:kd + 1], F[kd] + np.outer(np.arange(0.0005, (cap - fd[kd]) / -e[1] + 0.001, 0.0005), e)])
        fd = -F[:, 1]
        uw.pprint(f"  {FIT_NAME} (spline): the curve carried from {fd[kd]:.3f} to the cap along its own direction")
    kc = kt + int(np.argmax(fd[kt:] >= cap)) if (fd[kt:] >= cap).any() else len(F) - 1
    seg = F[kt:kc + 1]
    d = seg[1] - seg[0]                              # the run to the wall: the curve's own tangent at its top
    d = d / np.linalg.norm(d)
    if d[1] >= 0:
        uw.pprint(f"  {FIT_NAME} (spline): the curve does not descend where it leaves the incoming plate")
        return None
    top_dip = float(np.degrees(np.arctan2(-d[1], abs(d[0]))))
    to_wall = -seg[0, 1] / max(-d[1], 1e-6)
    wall = seg[0] - to_wall * d
    leave, extra = seg[0].copy(), {"spline_top": FAULT_TOP}
    if FAULT_TOP == "bounded":                       # the surface point at most uw_fault_link_km seaward of the leaving point
        if inc * (wall[0] - leave[0]) > float(model.fault_link):
            wall = np.array([leave[0] + inc * float(model.fault_link), 0.0])
    elif FAULT_TOP == "plate":                       # the surface point where the plates part in the last solve
        Xs = leave[0] + inc * np.arange(-0.1, 0.1 + 1e-9, 0.001)
        th = Xs / r_o
        v = np.asarray(uw.function.global_evaluate(
            V_b.sym, onto((r_o - 1.0e-4) * np.c_[np.cos(th), np.sin(th)]))).reshape(-1, 2)
        g = np.abs(np.gradient(-v[:, 0] * np.sin(th) + v[:, 1] * np.cos(th), Xs))
        Xp = float(Xs[int(np.argmax(g))])
        landward = np.flatnonzero(inc * (seg[:, 0] - Xp) <= 0)
        seg = seg[min(int(landward[0]) if len(landward) else 0, len(seg) - 2):]   # the link joins the curve below it
        wall = np.array([Xp, 0.0])
        extra.update({"spline_plate_theta": Xp / r_o, "spline_plate_dvdx": float(g.max()),
                      "spline_join_depth": float(-seg[0, 1])})
    elif FAULT_TOP == "surface":                     # the curve itself up to the upper boundary (depth 0), no straight run
        up = F[:kt + 1][::-1]                        # from the leaving point back toward the incoming plate
        dz = -up[:, 1]
        hit = np.flatnonzero(dz <= 0.0)
        if len(hit) and hit[0] > 0:
            j = int(hit[0])
            fr = dz[j - 1] / max(dz[j - 1] - dz[j], 1e-12)
            wall = up[j - 1] + fr * (up[j] - up[j - 1])
            wall[1] = 0.0
            top = up[1:j][::-1]
        else:                                        # the curve stays below the boundary: its shallowest point, raised
            j = int(np.argmin(dz))
            wall = np.array([up[j, 0], 0.0])
            top = up[1:j + 1][::-1]
        if len(top):
            seg = np.vstack([top, seg])
        extra["spline_surface_run"] = float(np.linalg.norm(np.diff(np.vstack([wall, seg[:len(top) + 1]]), axis=0),
                                                           axis=1).sum())
    elif FAULT_TOP == "attach":                      # the curve to uw_fault_attach_km, a cubic from there to the surface
        za = float(params.uw_fault_attach_km) / MODEL_UNIT["km"]
        Rm = (float(params.uw_fault_attach_radius_km) / MODEL_UNIT["km"]) if float(params.uw_fault_attach_radius_km) > 0 \
            else 2.0 * S
        full = np.vstack([F[:kt], seg])                # the whole curve, from the incoming plate down
        dz = -full[:, 1]
        kd = int(np.argmax(dz))
        above = np.flatnonzero(dz[:kd + 1] <= za)
        ka = int(above[-1]) if len(above) else 0       # the last point at or above the attach depth, going down
        pa = full[ka]
        tvec = full[max(ka - 2, 0)] - full[min(ka + 2, len(full) - 1)]   # up the curve, toward the plate
        tvec = tvec / max(np.linalg.norm(tvec), 1e-12)
        sx = 1.0 if tvec[0] >= 0 else -1.0             # the horizontal direction of travel toward the plate
        z0 = -pa[1]
        slope = -abs(tvec[1]) / max(abs(tvec[0]), 1e-6)   # dz/du (depth falls as u grows)
        join, gentlest = None, float(params.uw_fault_attach_radius_km) < 0
        best = np.inf                                # gentlest: the least largest curvature found so far
        for L in np.linspace(max(z0, 1e-4) * 1.05, 40.0 * max(z0, 1e-4) + 0.2, 400):
            A = np.array([[L ** 2, L ** 3], [2 * L, 3 * L ** 2]])
            c, d3 = np.linalg.solve(A, [-z0 - slope * L, -slope])
            u = np.linspace(0.0, L, 80)
            z = z0 + slope * u + c * u ** 2 + d3 * u ** 3
            zp = slope + 2 * c * u + 3 * d3 * u ** 2
            zpp = 2 * c + 6 * d3 * u
            kap = np.abs(zpp) / (1 + zp ** 2) ** 1.5
            ok = (z >= -1e-9).all() and (np.diff(z) <= 1e-12).all()
            if gentlest:
                if ok and kap.max() < best:
                    best, join = kap.max(), np.c_[pa[0] + sx * u, -np.maximum(z, 0.0)]
            elif ok and kap.max() <= 1.0 / Rm:
                join = np.c_[pa[0] + sx * u, -np.maximum(z, 0.0)]
                break
        if gentlest and join is not None:
            Rm = 1.0 / max(best, 1e-12)              # the radius the gentlest join reached
        if join is None:                             # as "surface": the curve itself up to the boundary
            uw.pprint(f"  {FIT_NAME} (spline): no cubic join within the radius; the curve itself to the surface")
            up = F[:kt + 1][::-1]
            dzu = -up[:, 1]
            hit = np.flatnonzero(dzu <= 0.0)
            if len(hit) and hit[0] > 0:
                j = int(hit[0])
                fr = dzu[j - 1] / max(dzu[j - 1] - dzu[j], 1e-12)
                wall = up[j - 1] + fr * (up[j] - up[j - 1])
                wall[1] = 0.0
                top = up[1:j][::-1]
            else:
                j = int(np.argmin(dzu))
                wall = np.array([up[j, 0], 0.0])
                top = up[1:j + 1][::-1]
            if len(top):
                seg = np.vstack([top, seg])
            extra["spline_attach_fallback"] = True
        else:
            seg = np.vstack([join[::-1][:-1], full[ka:kd + 1] if kd >= ka else full[ka:]])
            wall = join[-1].copy()
            wall[1] = 0.0
            extra.update({"spline_attach_depth": float(z0), "spline_attach_length": float(np.linalg.norm(
                np.diff(join, axis=0), axis=1).sum()), "spline_attach_radius": float(Rm)})
            seg = seg[1:] if np.linalg.norm(seg[0] - wall) < 1e-9 else seg
    if FAULT_TOP != "tangent":                       # the link from the surface point to the curve
        to_wall = float(np.linalg.norm(seg[0] - wall))
        d = (seg[0] - wall) / to_wall
        extra.update({"spline_tangent_dip": top_dip, "spline_reach": float(inc * (wall[0] - leave[0]))})
        top_dip = float(np.degrees(np.arctan2(-d[1], abs(d[0]))))
    if line_only:
        # the check: for each fault point, the line particles within 3 x uw_fault_above_ocrust_km of it, and the share of
        # them on the overriding side of the fault (the fault should lie above the line: ~0; a fault that crossed the
        # crust: most of them). A share, not the nearest particle: strands dragged off the line (the hook at the
        # trench, a second strand on the hanging wall) lie above the fault without the fault having crossed
        ts = np.gradient(seg, axis=0)
        ts /= np.linalg.norm(ts, axis=1)[:, None]
        nrm = -inc * left(ts)                          # toward the overriding plate
        share = np.full(len(seg), np.nan)
        for i, near in enumerate(tree.query_ball_point(seg, 3.0 * float(model.fault_above_ocrust))):
            if len(near) >= 3:
                share[i] = float(((M[near] - seg[i]) @ nrm[i] > 0).mean())
        dep = -seg[:, 1]
        bins = {}
        for z0 in range(0, 450, 50):
            m = (dep * KM_PER >= z0) & (dep * KM_PER < z0 + 50) & np.isfinite(share)
            if m.any():
                bins[str(z0)] = round(float(np.max(share[m])), 2)
        extra.update({"line_above_share": bins, "line_far_km": float(tree.query(seg)[0].max() * KM_PER),
                      "line_leave_depth": float(zL + ct)})
    pol = np.vstack([wall - stub_length(d) * d, wall, seg])   # (X, Y = -depth)
    if faults and jump_rungs() > 0:
        # the fault in use and this fit, each from where it crosses the surface down, paired by fraction of length;
        # moves measured and made in the plane
        def from_surface(m):
            k = int(np.argmax(m[:, 1] < 0))
            f = m[k - 1, 1] / (m[k - 1, 1] - m[k, 1]) if k > 0 else 0.0
            m = np.vstack([m[k - 1] + f * (m[k] - m[k - 1]), m[k:]]) if k > 0 else m
            s = np.r_[0.0, np.cumsum(np.linalg.norm(np.diff(m, axis=0), axis=1))]
            t = np.linspace(0.0, s[-1], 400)
            m = np.c_[np.interp(t, s, m[:, 0]), np.interp(t, s, m[:, 1])]
            return (r_o + m[:, 1:2]) * np.c_[np.cos(m[:, 0] / r_o), np.sin(m[:, 0] / r_o)]
        old = np.asarray(faults[0]["points"], dtype=float)
        A = from_surface(pol)
        B = from_surface(np.c_[r_o * (hint + wrap(np.arctan2(old[:, 1], old[:, 0]) - hint)),
                               np.hypot(old[:, 0], old[:, 1]) - r_o])
        gap = float(np.linalg.norm(A - B, axis=1).max())
        frac = min(1.0, jump_rungs() * S / gap) if gap > 0 else 1.0
        extra.update({"spline_jump": gap, "spline_jump_frac": frac})
        if frac < 1.0:
            L = B + frac * (A - B)
            line = np.c_[r_o * (hint + wrap(np.arctan2(L[:, 1], L[:, 0]) - hint)), np.hypot(L[:, 0], L[:, 1]) - r_o]
            line[0, 1] = 0.0
            e = (line[1] - line[0]) / np.linalg.norm(line[1] - line[0])
            pol = np.vstack([line[0] - stub_length(e) * e, line])
            uw.pprint(f"  {FIT_NAME} (spline): the fit lies up to {gap:.4f} from the fault in use; the fault moves "
                      f"{frac:.2f} of the way ({JUMP_RUNGS:g} rung limit)")
    # the stub above the wall (pol[0] -> pol[1]) in steps of a quarter rung in map coordinates, so that in the plane it
    # follows the curved wall: on a top flatter than about 3 degrees the stub is hundreds of km long, and as one
    # straight chord it dipped under the wall, which moved the fault's crossing (Y6o_jump, step 236: 500 km)
    n = int(np.ceil(np.linalg.norm(pol[1] - pol[0]) / (0.25 * S)))
    pol = np.vstack([pol[0] + np.outer(np.arange(n) / n, pol[1] - pol[0]), pol[1:]])
    radius = r_o + pol[:, 1]
    poly = resample_polyline(np.c_[radius * np.cos(pol[:, 0] / r_o), radius * np.sin(pol[:, 0] / r_o)],
                             S, 1)
    rp = np.hypot(poly[:, 0], poly[:, 1])
    k = int(np.argmax(rp <= r_o))
    wk = (rp[k - 1] - r_o) / max(rp[k - 1] - rp[k], 1e-12)
    at_wall = poly[k - 1] + wk * (poly[k] - poly[k - 1])
    theta_t = float(np.arctan2(at_wall[1], at_wall[0]))
    below = poly[np.argmin(np.abs(r_o - rp - 0.03))]
    r_hat = at_wall / np.linalg.norm(at_wall)
    t_hat = np.array([-r_hat[1], r_hat[0]])
    down = (below - at_wall) / max(np.linalg.norm(below - at_wall), 1e-12)
    dip = float(np.degrees(np.arctan2(-down @ r_hat, down @ t_hat)))
    info = {"locator": "spline", "spline_follow": str(params.uw_fault_follow), "gap_links": links,
            "spline_trench_depth": float(-leave[1]), "spline_flat_depth": z_flat,
            "spline_run_to_wall": float(to_wall), "spline_top_dip": top_dip, "spline_end": end_at, "spline_end_depth": float(-seg[-1, 1]), "raw": np.c_[pol[:, 0] / r_o, -pol[:, 1]][::4].round(6).tolist(),
            **extra}
    uw.pprint(f"  {FIT_NAME} (spline): trench {np.degrees(theta_t):.2f} deg, dip {dip:.1f}, "
              f"leaves the incoming plate at depth {-leave[1]:.4f}, "
              + (f"run to the wall {to_wall:.4f} dipping {top_dip:.1f}" if FAULT_TOP == "tangent" else
                 f"{FAULT_TOP} link {to_wall:.4f} dipping {top_dip:.1f}, reaching {extra['spline_reach']:.4f} seaward"))
    return poly, theta_t, dip, float((r_o - rp).max()), info


class FaultedMesh:
    """All the faults placed into a copy of the base's finest level, with the Stokes
    solver, each fault's weak plane above its cut and the P1 fields the renders read."""

    def __init__(self, faults, tag):
        wall = time.perf_counter()
        self.faults = [dict(f) for f in faults]
        self.names = [f["name"] for f in self.faults]
        if self.faults:
            self.levels = levels
            self.network, self.pieces = fault_network(base, self.faults)
            self.mesh, info = self.network.mesh, self.network.info
            band = np.asarray(info["band"], dtype=bool)
            self.width = float(info["width"])
        else:                  # no fault: the base mesh is the solver's mesh
            self.network, self.levels, self.mesh, self.pieces = None, levels[:-1], base, {}
            band = None
            self.width = W
        mesh = self.mesh
        self.T = uw.discretisation.MeshVariable(f"T_{tag}", mesh, 1, degree=2)
        self.v = uw.discretisation.MeshVariable(f"V_{tag}", mesh, mesh.dim, degree=2)
        self.p = uw.discretisation.MeshVariable(f"P_{tag}", mesh, 1, degree=1, continuous=True)
        self.log_eta = uw.discretisation.MeshVariable(f"log10_eta_{tag}", mesh, 1, degree=1)
        self.yield_ratio = uw.discretisation.MeshVariable(f"yield_ratio_{tag}", mesh, 1, degree=1)
        self.gamma = uw.discretisation.MeshVariable(f"plastic_strain_{tag}", mesh, 1, degree=2)
        # the damage the rheology reads: mode 2, the damage swarm's cell proxy on this mesh (the swarm itself, empty
        # here, is filled by dmg_carry once this mesh is in use); otherwise the base field brought onto this mesh
        if DMG_MODE == 2:
            self.dmg_swarm, self.dmg_var = dmg_swarm_on(mesh, f"_{tag}")
            self.G = sympy.Max(self.dmg_var.sym[0], 0)    # the linear-exact weights may undershoot at the band's edge
        else:
            self.dmg_swarm = self.dmg_var = None
            self.G = self.gamma.sym[0]
        self.edot_p = uw.discretisation.MeshVariable(f"edot_plastic_{tag}", mesh, 1, degree=1)
        # the melange marker (crust) on this mesh (DG1, filled from the particles' proxy at each solve)
        self.crust = (uw.discretisation.MeshVariable(f"crust_{tag}", mesh, 1, degree=1, continuous=False)
                      if crust_on else None)
        self.over = (uw.discretisation.MeshVariable(f"over_{tag}", mesh, 1, degree=1, continuous=False)
                     if over_on else None)
        # Each fault's weak plane from its cut's top to the wall: the fitted curve goes on where the cut
        # cannot (Louis, 2026-11-14: "The fit finds the ideal fault, the ladder should lie along the fault but
        # will not be able to follow it all the way to the surface ... TI or other weakness can continue").
        # Its cells and their directors are the library's weak-plane rules (FaultNetwork.ti_fields: the band
        # cells within 0.6 band widths of the fault and not past its ends by more than half a rung; the
        # normal of the fault's nearest segment), applied here to the uncut part of the fitted curve because
        # the network's own footprint is keyed to the cut.
        self.plane = self.director = None
        plane_cells = 0
        if self.faults and BRIDGE == "plane":
            self.plane = uw.discretisation.MeshVariable(f"plane_{tag}", mesh, 1, degree=0, continuous=False)
            self.director = uw.discretisation.MeshVariable(f"director_{tag}", mesh, mesh.dim, degree=0,
                                                           continuous=False)
            centroids = np.asarray(model_xy(self.plane))
            on = np.zeros(len(centroids), dtype=bool)
            normals = np.tile([0.0, 1.0], (len(centroids), 1))     # any unit vector off the plane
            for name, (spine, trace) in self.pieces.items():
                uncut = spine[:int(np.argmin(np.linalg.norm(spine - trace[0], axis=1))) + 1]
                cells = _footprints_by_user_polyline(mesh.dm, band, [(name, uncut)], half_reach=0.6 * self.width,
                                                     overhang=0.5 * S)[name]
                normals[cells] = _nearest_segment_normals(spine, centroids[cells])
                on |= cells
            self.plane.array[:, 0, 0] = on.astype(float)
            self.director.array[:, 0, :] = normals
            plane_cells = int(uw.utilities.gather_data(int(on.sum()), bcast=True).sum())
        # the bridge (uw_bridge_kind zone): from each split's top straight to the trench, an isotropic weak zone
        self.bridge = None
        bridge_cells, self.trench = 0, {}
        if self.faults and BRIDGE == "zone":
            self.bridge = uw.discretisation.MeshVariable(f"bridge_{tag}", mesh, 1, degree=0, continuous=False)
            centroids = np.asarray(model_xy(self.bridge))
            inb = np.zeros(len(centroids), dtype=bool)
            for name, (spine, trace) in self.pieces.items():
                top = trace[0]
                th_t = trench_point(float(np.arctan2(top[1], top[0])), float(line_inside(spine)[1]))
                self.trench[name] = th_t
                seg = np.array([[r_o * np.cos(th_t), r_o * np.sin(th_t)], top])
                dist, _ = segment_side(centroids, seg)
                inb |= dist < max(0.5 * float(model.bridge), 0.75 * H_B)
            self.bridge.array[:, 0, 0] = inb.astype(float)
            bridge_cells = int(uw.utilities.gather_data(int(inb.sum()), bcast=True).sum())
        # the bridge (uw_bridge_kind curve): along the fitted curve from where it leaves the incoming plate down to the
        # split's top, an isotropic weak zone; the run to the surface above the leaving point is tracked only
        self.leave, self.run_up = {}, {}
        if self.faults and BRIDGE == "curve":
            self.bridge = uw.discretisation.MeshVariable(f"bridge_{tag}", mesh, 1, degree=0, continuous=False)
            centroids = np.asarray(model_xy(self.bridge))
            inb = np.zeros(len(centroids), dtype=bool)
            by_name = {f["name"]: f for f in self.faults}
            for name, (spine, trace) in self.pieces.items():
                part = below_leaving(by_name[name], spine)
                self.leave[name] = float((r_o - np.hypot(*part[0])) * MODEL_UNIT["km"])
                if int(params.uw_bridge_to_surface):     # from the surface down: the run to the leaving point as well
                    up = line_inside(spine)[0]
                    n_up = int(np.argmin(np.linalg.norm(up - part[0], axis=1)))
                    self.run_up[name] = float(np.linalg.norm(np.diff(up[:n_up + 1], axis=0), axis=1).sum()
                                              * MODEL_UNIT["km"])
                    part = np.vstack([up[:n_up], part])
                k = int(np.argmin(np.linalg.norm(part - trace[0], axis=1)))
                part = part[:k + 1]
                if len(part) >= 2:
                    dist, _ = segment_side(centroids, part)
                    inb |= dist < max(0.5 * float(model.bridge), 0.75 * H_B)
            self.bridge.array[:, 0, 0] = inb.astype(float)
            bridge_cells = int(uw.utilities.gather_data(int(inb.sum()), bcast=True).sum())
        bridge_note = ""
        if self.bridge is not None and BRIDGE == "curve":
            km = MODEL_UNIT["km"]
            bridge_note = (", bridge %d cells along the curve from %s km%s, split from %s km" % (
                bridge_cells, ", ".join("%.0f" % v for v in self.leave.values()),
                (" and on to the surface over %s km" % ", ".join("%.0f" % v for v in self.run_up.values()))
                if self.run_up else "",
                ", ".join("%.0f" % ((r_o - np.hypot(*tr[0])) * km) for sp, tr in self.pieces.values())))
        elif self.bridge is not None:
            km = MODEL_UNIT["km"]
            bridge_note = (", bridge %d cells to the trench at %s deg, split from %s km" % (
                bridge_cells, ", ".join("%.2f" % np.degrees(a) for a in self.trench.values()),
                ", ".join("%.0f" % ((r_o - np.hypot(*tr[0])) * km) for sp, tr in self.pieces.values())))
        # the damage zone (uw_yield_zone_side): the cells within uw_yield_zone_km of the fault's line, on the overriding
        # side ("upper": the side of the trench's +theta for a dip below 90 degrees, as the slab state) or both
        self.yzone = None
        zone_cells = 0
        if YIELD_ZONE and self.faults:
            self.yzone = uw.discretisation.MeshVariable(f"yzone_{tag}", mesh, 1, degree=0, continuous=False)
            centroids = np.asarray(model_xy(self.yzone))
            inz = np.zeros(len(centroids), dtype=bool)
            by_name = {f["name"]: f for f in self.faults}
            for name, (spine, trace) in self.pieces.items():
                line, th = line_inside(spine)
                if BRIDGE == "curve" and not int(params.uw_yield_zone_to_surface):   # the flat run: no damage zone on it
                    line = below_leaving(by_name[name], spine)
                dist, side = segment_side(centroids, line)
                keep = dist < float(model.yield_zone)
                if float(model.yield_zone_depth) > 0:
                    keep &= (r_o - np.hypot(centroids[:, 0], centroids[:, 1])) < float(model.yield_zone_depth)
                if str(params.uw_yield_zone_side) == "upper":
                    keep &= side == overriding_side(line, th)
                elif str(params.uw_yield_zone_side) == "lower":     # the subducting plate's side only (2026-12-06)
                    keep &= side != overriding_side(line, th)
                inz |= keep
            self.yzone.array[:, 0, 0] = inz.astype(float)
            zone_cells = int(uw.utilities.gather_data(int(inz.sum()), bcast=True).sum())
        self.wedge = None                       # uw_wedge_eta < 1: the weak wedge's cells (its temperature taper below)
        if float(params.uw_wedge_eta) < 1 and self.faults:
            self.wedge = uw.discretisation.MeshVariable(f"wedge_{tag}", mesh, 1, degree=0, continuous=False)
            centroids = np.asarray(model_xy(self.wedge))
            inw = np.zeros(len(centroids), dtype=bool)
            for name, (spine, trace) in self.pieces.items():
                line, th = line_inside(spine)
                dist, side = segment_side(centroids, line)
                depth = r_o - np.hypot(centroids[:, 0], centroids[:, 1])
                inw |= ((side == overriding_side(line, th)) & (dist < float(model.wedge_dist))
                        & (depth < float(model.wedge_depth)) & (depth > float(model.wedge_top)))
            self.wedge.array[:, 0, 0] = inw.astype(float)
            wedge_cells = int(uw.utilities.gather_data(int(inw.sum()), bcast=True).sum())
            uw.pprint(f"WEAK WEDGE {tag}: {wedge_cells} cells (viscosity x {float(params.uw_wedge_eta):g}"
                      + (f" where hotter than {float(params.uw_wedge_T_c):g} C)" if float(params.uw_wedge_T_c) > 0
                         else ", no temperature cut)"))
        # the fault's band (uw_fault_precedence): every band cell, the weak plane's included, where the
        # fault's own rheology alone applies
        self.band_mask = None
        if params.uw_fault_precedence and band is not None:
            self.band_mask = uw.discretisation.MeshVariable(f"band_{tag}", mesh, 1, degree=0, continuous=False)
            self.band_mask.array[:, 0, 0] = band.astype(float)

        s = uw.systems.Stokes(mesh, velocityField=self.v, pressureField=self.p)
        weak = 1
        M = self.band_mask.sym[0] if self.band_mask is not None else 0
        if crust_on:
            weak = weak * crust_factor_on(mesh, self.crust.sym[0], mask=M)
        if self.bridge is not None:              # viscosity and yield stress alike (as the melange's factor)
            weak = weak * (1 - (1 - float(params.uw_bridge_weak)) * self.bridge.sym[0])
        yield_factor = params.uw_yield_boost * (1 - (1 - params.uw_weak_min) * sympy.Min(
            self.G / params.uw_strain_crit, 1))
        # A yield stress bounds the stress, and shear along the weak plane raises only uw_eta_w of the stress it
        # would in the host: the stress invariant there is 2 eta_0 sqrt(edot_II^2 - (1 - uw_eta_w^2) gdot^2), gdot
        # the shear rate along the plane. So on the plane's cells the host yields on that rate, edot_II / felt,
        # by a yield stress felt times larger. (Yielding on edot_II, the plane's own shear put the host at yield
        # and was recorded as plastic strain: 0.32 in the first faulted step, against 0.5 for full weakening.)
        felt = 1
        if self.plane is not None:
            n = sympy.Matrix([self.director.sym[0], self.director.sym[1]])
            E = mesh.vector.strain_tensor(self.v.sym)
            En = E * n
            gdot2 = sympy.Max((En.T * En)[0] - ((n.T * En)[0]) ** 2, 0)
            edot2 = (E ** 2).trace() / 2
            felt = sympy.sqrt((edot2 + 1.0e-12) / (
                edot2 - (1 - params.uw_eta_w ** 2) * self.plane.sym[0] * gdot2 + 1.0e-12))
            yield_factor = yield_factor * felt
        if over_on:
            weak = weak * comp_factor_on(self.over.sym[0], params.uw_over_eta, mask=M,
                                         window=marker_rheo_window(mesh))
        asth = ((params.uw_asth, model.asth_top, model.asth_bottom, model.asth_ramp)
                if params.uw_asth < 1 else None)
        if asth is not None and float(model.asth_T) > 0:   # only in hot rock (uw_asth_T_c): the slab keeps its viscosity
            asth = asth + ((1 + sympy.tanh((self.T.sym[0] - float(model.asth_T)) / 0.02)) / 2,)
        y0, y1 = tau0, tau1
        if YIELD_ZONE:
            # in the zone the zone's yield law; elsewhere a yield stress no stress here reaches (10^4 x the surface's
            # of the control's law): no yielding outside the zone
            Z = self.yzone.sym[0] if self.yzone is not None else 0
            if YIELD_DAMAGE > 0:                    # and damaged rock wherever it is (uw_yield_damage)
                Z = sympy.Max(Z, sympy.Min(self.G / YIELD_DAMAGE, 1))
            y0 = zone_tau0 + (1 - Z) * 1.0e4 * tau0
            y1 = zone_tau1
        wedge_factor = 1
        if self.wedge is not None:
            hot = ((1 + sympy.tanh((self.T.sym[0] - float(model.wedge_T)) / 0.02)) / 2
                   if float(params.uw_wedge_T_c) > 0 else 1)
            wedge_factor = 1 - (1 - float(params.uw_wedge_eta)) * self.wedge.sym[0] * hot
        self.eta_T = set_viscoplastic(s, self.T.sym[0], deta, y0, y1, params.uw_yield_softness,
                                      r_o, weak, yield_factor, asthenosphere=asth, viscous_factor=wedge_factor,
                                      lower_mantle=((params.uw_lm_eta, model.lm_depth, model.lm_ramp)
                                                    if params.uw_lm_eta != 1 else None),
                                      arrhenius=ARRHENIUS)
        if model.eta_reg > 0:
            s.constitutive_model.Parameters.plastic_rate_strengthening = model.eta_reg
        self.host_cm = s.constitutive_model
        if self.plane is not None:
            # the library's weak-plane model (what FaultNetwork.apply sets): eta_0 the viscoplastic viscosity
            # everywhere, eta_1 = uw_eta_w eta_0 for shear along the plane on the plane's cells
            eta_0 = self.host_cm.viscosity
            s.constitutive_model = uw.constitutive_models.TransverseIsotropicFlowModel
            s.constitutive_model.Parameters.shear_viscosity_0 = eta_0
            s.constitutive_model.Parameters.shear_viscosity_1 = eta_0 * (1 - (1 - params.uw_eta_w) * self.plane.sym[0])
            s.constitutive_model.Parameters.director = sympy.Matrix([self.director.sym[0], self.director.sym[1]])
        buoyancy = params.uw_buoy_T * self.T.sym[0]
        if over_on:
            buoyancy = buoyancy - model.over_dT * clamp01(self.over.sym[0])
        s.bodyforce = Ra * buoyancy * mesh.CoordinateSystem.unit_e_0
        free_slip_walls(s, params.uw_wall_normal)
        if self.network is not None:
            # on a curved or kinked trace the per-node normals partly lock a frictionless contact (box
            # probe: one face carries shear, the normal traction jumps); "trace" smooths them
            self.network.apply_contact(s, conds=0, normal="trace" if params.uw_fault_normal == "trace" else None)
        s.tolerance = params.uw_tol
        if params.uw_pres_rtol > 0:
            s._rotated_pres_rtol = float(params.uw_pres_rtol)
            s.petsc_options["fieldsplit_pressure_ksp_rtol"] = float(params.uw_pres_rtol)
        self.pres_rtol_now = None
        s.consistent_jacobian = "continuation"
        s.newton_switch_rtol = params.uw_newton_switch
        set_custom_fmg(s, self.levels, field_id=0, fac_zone=None)
        self.stokes = s
        self.has_guess = False
        self.slip_xy, self.slip_rate = np.zeros((0, 2)), np.zeros(0)   # uw_slip_damage_km: the last solve's slip
        self.split_r_top = np.inf              # uw_fault_flux_kappa: the radius of the shallowest split pair
        if FAULT_FLUX > 0:                     # the slip rate the flux carries, one field per face (Plus, Minus)
            self.slip_f = {side: uw.discretisation.MeshVariable(f"fault_slip_{side}_{tag}", mesh, 1, degree=1)
                           for side in ("Plus", "Minus")}

        eta_eff = self.host_cm.viscosity       # the viscoplastic viscosity (the weak plane's eta_0)
        self.eta_projection = uw.systems.Projection(mesh, self.log_eta)
        self.eta_projection.uw_function = sympy.log(eta_eff) / sympy.log(10)
        self.ratio_projection = uw.systems.Projection(mesh, self.yield_ratio)
        self.ratio_projection.uw_function = eta_eff / self.eta_T
        self.edot_projection = uw.systems.Projection(mesh, self.edot_p)
        if float(params.uw_edot_smoothing_km) > 0:
            self.edot_projection.smoothing = (float(params.uw_edot_smoothing_km) / MODEL_UNIT["km"]) ** 2
        self.edot_projection.uw_function = self.host_cm._strainrate_inv_II / felt * sympy.Max(
            0, 1 - eta_eff / (self.eta_T * weak))
        if FAULT_FLUX > 0:
            # the library's natural value is +l^2 dchi/dn along the side's outward normal: an injected flux q is -q
            # (chi_fault_flux_toy.py, 15 Dec)
            have = {bnd.name for bnd in mesh.boundaries}
            for name in self.names:
                for side in ("Plus", "Minus"):
                    if f"{name}{side}" not in have:
                        raise RuntimeError(f"-uw_fault_flux_kappa: the faulted mesh has no boundary {name}{side} "
                                           f"(has {sorted(have)})")
                    # a list: a bare expression is refused ("Unsupported BC conds", job 5297)
                    self.edot_projection.add_natural_bc([-FAULT_FLUX * self.slip_f[side].sym[0]], f"{name}{side}")
        self.diagnostics = AnnulusDiagnostics(T_b, self.v, eta_eff, self.eta_T, heating)
        self.t_build = time.perf_counter() - wall
        level_cells = [int(uw.utilities.gather_data(m.dm.getHeightStratum(0)[1], bcast=True).sum())
                       for m in self.levels + [mesh]]
        band_per_rank = [int(c) for c in uw.utilities.gather_data(
            int(band.sum()) if band is not None else 0, bcast=True)]
        band_cells = int(sum(band_per_rank))
        # for the solver record of the step that solves on this mesh
        self.mesh_record = {"levels_cells": level_cells,
                            "band_cells_fraction": band_cells / max(level_cells[-1], 1),
                            "split_pairs": None, "chain_welded": [],
                            "realisation": "split", "width": self.width,
                            # where the fault lives: with seams "gather" every band sits on one rank, so its FAC
                            # patch solve is serial there (kaiju, 2026-11-01)
                            "seams": str(params.uw_fault_seams), "partition": FAULT_PARTITION,
                            "band_cells_per_rank": band_per_rank,
                            "band_ranks": sum(1 for c in band_per_rank if c),
                            "weak_plane_cells": plane_cells, "yield_zone_cells": zone_cells,
                            "bridge_cells": bridge_cells, "bridge_trench": dict(self.trench),
                            "bridge_leave_km": dict(self.leave), "bridge_run_up_km": dict(self.run_up),
                            "split_top_depth": {n: float(r_o - np.hypot(*tr[0])) for n, (sp, tr) in self.pieces.items()},
                            # the division each ladder was built on (Louis, 2026-11-04: "the ladder is built from the
                            # fault points and we can see if that is sufficient"): rungs, rung length, band width
                            "division": {name: division_record(spine, self.width)
                                         for name, (spine, _) in self.pieces.items()}}
        described = ", ".join(f"{f['name']} {np.degrees(f['theta']):.2f} deg / dip {f['dip']:.1f} / "
                              f"depth {f['depth']:.3f}" for f in self.faults) or "no fault"
        uw.pprint(f"faulted mesh {tag}: {described}; levels (cells) {level_cells}, weak plane above the cut "
                  f"{plane_cells} cells" + bridge_note + (f", yield zone ({params.uw_yield_zone_side}) {zone_cells} cells" if YIELD_ZONE
                                            else "")
                  + (f" and rock with plastic strain >= {YIELD_DAMAGE:g}" if YIELD_DAMAGE > 0 else "")
                  + f", built in {self.t_build:.1f} s; band on "
                  f"{self.mesh_record['band_ranks']} rank(s), seams "
                  f"{params.uw_fault_seams} ({FAULT_PARTITION})")
        for name, d in self.mesh_record["division"].items():
            uw.pprint(f"  {name} division: {d['rungs']} rungs, {d['rung_min']:.4f}-{d['rung_max']:.4f} (mean "
                      f"{d['rung_mean']:.4f}); W {d['width']:.4f}")

    def split_nudges(self, var):
        """Offsets that put each split copy of ``var``'s DOFs on its own side of its
        fault (Plus at -n, Minus at +n, 0.1 rungs), so an evaluation on a faulted source
        takes each side's own slip."""
        nudge = np.zeros((var.array.shape[0], 2))
        _, sub = self.mesh.dm.createSubDM(var.field_id)
        sec = sub.getLocalSection()
        width = var.num_components
        for name in self.names:
            pairs = _fault_pair_nodes_on(self.mesh, self.mesh.dm, self.mesh.dm.getLocalSection(),
                                         name, field=self.v.field_id)
            for q_plus, q_minus, n_hat in pairs:
                for q, sign in ((q_plus, -1.0), (q_minus, 1.0)):
                    if sec.getDof(q) > 0:
                        nudge[sec.getOffset(q) // width] = sign * 0.1 * S * np.asarray(n_hat)
        return nudge

    def warm_start(self, V, P=None, old_faults=None):
        """Initial guess from velocity (and pressure) on another mesh, the split copies
        evaluated a hair inside their own side; with uw_warm_shift and the source mesh's faults
        (``old_faults``), read where the fault's own move puts each point (shift_by_fault)."""
        split_source = getattr(V.mesh, "_fault_point_pairs", None)
        shift = bool(int(params.uw_warm_shift)) and old_faults and self.faults

        def at(var, source, coords):
            points = np.asarray(coords, dtype=float)
            if split_source:
                points = points + self.split_nudges(var)
            if shift:
                points = shift_by_fault(points, self.faults, old_faults)
            return np.asarray(uw.function.global_evaluate(source.sym, onto(points)))

        self.v.array[:, 0, :] = at(self.v, V, model_xy(self.v)).reshape(-1, 2)
        if P is not None:
            self.p.array[:, 0, 0] = at(self.p, P, model_xy(self.p)).ravel()
        self.has_guess = True

    def _live_pres_ksp(self):
        """The live pressure sub-KSP of the rotated solve's cached KSP context, or None (no context yet, or not a
        fieldsplit context)."""
        cache = getattr(self.stokes, "_rotated_linear_cache", None) or {}
        ksp = (cache.get("ctx") or {}).get("ksp")
        if ksp is None:
            return None
        try:
            subs = ksp.getPC().getFieldSplitSubKSP()          # ("vel", "pres"): the pressure block is the second
            return subs[1] if len(subs) > 1 else None
        except Exception:
            return None

    def _set_pres_rtol(self, rtol):
        """The rotated solve's Schur (pressure) sub-KSP rtol for the next solve. The library reads
        solver._rotated_pres_rtol when it builds the KSP context and then reuses that context across solves
        (rotated_bc's cross-solve cache), so a change must also reach the live pressure sub-KSP."""
        if rtol is None or rtol <= 0 or rtol == self.pres_rtol_now:
            return
        self.stokes._rotated_pres_rtol = float(rtol)
        had_ctx = bool((getattr(self.stokes, "_rotated_linear_cache", None) or {}).get("ctx"))
        sub = self._live_pres_ksp()
        if sub is not None:
            sub.setTolerances(rtol=float(rtol))
        elif had_ctx and not getattr(self, "_pres_rtol_warned", False):
            uw.pprint(f"  warning: the live pressure sub-KSP was not reachable; the pressure rtol {rtol} applies "
                      f"only when the library rebuilds its KSP context (the solver record carries the rtol read back)")
            self._pres_rtol_warned = True
        self.pres_rtol_now = float(rtol)

    def _pres_rtol_applied(self):
        """The pressure rtol the last solve actually ran with, read back from the live sub-KSP; None if unreadable."""
        sub = self._live_pres_ksp()
        try:
            return float(sub.getTolerances()[0]) if sub is not None else None
        except Exception:
            return None

    def _stokes_solve(self, from_rest):
        # cold solves (from rest) take uw_pres_rtol_cold, warm ones uw_pres_rtol (2026-11-04)
        self._set_pres_rtol(PRES_RTOL_COLD if from_rest else PRES_RTOL_WARM)
        self.stokes.solve(zero_init_guess=from_rest, picard=params.uw_picard,
                          verbose=bool(params.uw_verbose))
        info = self.stokes._rotated_freeslip_info
        info["pres_rtol_used"] = self._pres_rtol_applied()      # read back, not the requested value (hub review)
        info["pres_rtol_requested"] = self.pres_rtol_now
        return info

    def solve(self):
        wall = time.perf_counter()
        self.T.array[:, 0, 0] = np.asarray(
            uw.function.global_evaluate(T_b.sym[0], onto(model_xy(self.T)))).ravel()
        self.gamma.array[:, 0, 0] = np.asarray(       # mode 2: a picture only (the rheology reads self.G)
            uw.function.global_evaluate(gamma_b.sym[0], onto(model_xy(self.gamma)))).ravel()
        for name, (var, _, _) in markers.items():
            mine = getattr(self, name, None)
            if mine is None:               # a passive marker (ocrust) has no picture on the faulted mesh
                continue
            mine.array[:, 0, 0] = np.asarray(
                uw.function.global_evaluate(var.sym[0], onto(model_xy(mine)))).ravel()
        t_transfer = time.perf_counter() - wall
        start = "cold" if not self.has_guess else "warm"
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            info = self._stokes_solve(from_rest=not self.has_guess)
            attempts = [dict(nonlinear_record(info), pres_rtol=info.get("pres_rtol_used"))]
            if not info.get("converged") and self.has_guess:
                uw.pprint("  the warm start did not converge: solving from rest")
                warm = (info, np.array(self.v.array), np.array(self.p.array))
                self.stokes.newton_switch_rtol = params.uw_newton_switch
                info = self._stokes_solve(from_rest=True)
                attempts.append(dict(nonlinear_record(info), pres_rtol=info.get("pres_rtol_used")))
                F_w, F_c = attempts[0]["F_final"], attempts[1]["F_final"]
                if (params.uw_retry_keep == "best" and not info.get("converged")
                        and F_w is not None and F_c is not None and F_w < F_c):
                    # the cold retry ended further from the answer: keep the warm iterate (TAti_smooth step
                    # 61, 2026-11-01: warm |F| 1.25e4 at rel 2.0e-2, cold 5.2e4 at rel 0.12, the cold kept)
                    info = warm[0]
                    self.v.array[...] = warm[1]
                    self.p.array[...] = warm[2]
                    self.stokes._rotated_freeslip_info = info
                    uw.pprint(f"  the cold retry ended worse (|F| {F_c:.3e} > {F_w:.3e}): the warm iterate kept")
                for a, kept in zip(attempts, (info is warm[0], info is not warm[0])):
                    a["kept"] = kept
        for w in caught:           # put the warnings back where they would have gone
            warnings.showwarning(w.message, w.category, w.filename, w.lineno)
        global FIRST_SOLVE
        if FIRST_SOLVE and start == "cold" and params.uw_restart < 0 and not info.get("converged"):
            # an unconverged cold first solve is not carried forward (2026-11-04: refinement 6's cold start stalled at
            # rel 0.77 and its vrms was 512.6 against the converged 430.9; the run went on from it silently)
            alpha = info.get("line_search_alpha") or []
            why = ("a linear-solve failure" if info.get("linear_failure") else
                   "the line-search stall (no step descended)" if alpha and alpha[-1] == 0.0 else
                   "the iteration cap or a step-norm stagnation")
            rel = (info.get("rnorm") or float("nan")) / (info.get("ref") or float("nan"))
            raise RuntimeError(
                f"the first solve of this fresh run did not converge: {why}, rel |F| {rel:.2e} after "
                f"{info.get('nonlinear_iterations')} iterations (line-search alpha {alpha}), pressure rtol "
                f"{info.get('pres_rtol_used')}. The run stops rather than step on from an unsolved initial flow; tighten "
                f"-uw_pres_rtol_cold, or see the solver record")
        FIRST_SOLVE = False
        self.stokes.newton_switch_rtol = params.uw_warm_newton_switch
        self.has_guess = True
        slips = {}
        for name in self.names:
            _, slip, _ = fault_slip(self.stokes, name, info)
            slips[name] = float(uw.utilities.gather_data(
                np.abs(slip).max() if len(slip) else 0.0, bcast=True).max())
        if SLIP_DAMAGE or FAULT_FLUX > 0:        # each split pair's place and slip rate, on every rank
            pts, rates = [np.zeros((0, 2))], [np.zeros(0)]
            pair_pts, pair_rates = [np.zeros((0, 2))], [np.zeros(0)]
            pair_plus_over = [np.zeros(0, dtype=bool)]
            for name in self.names:
                c, j, nrm = fault_pair_jumps(self.stokes, name, info)
                c = np.asarray(c)[:, :2] if len(c) else np.zeros((0, 2))
                v = np.abs(j[:, 0] * -nrm[:, 1] + j[:, 1] * nrm[:, 0]) if len(c) else np.zeros(0)
                c = np.asarray(uw.utilities.gather_data(c.ravel(), bcast=True)).reshape(-1, 2)
                v = np.asarray(uw.utilities.gather_data(v, bcast=True)).ravel()
                pair_pts.append(c)
                pair_rates.append(v)
                if FAULT_FLUX > 0:               # is each pair's Plus copy (at -n) on the overriding side?
                    nrm_g = np.asarray(uw.utilities.gather_data(
                        (np.asarray(nrm)[:, :2] if len(nrm) else np.zeros((0, 2))).ravel(), bcast=True)).reshape(-1, 2)
                    po = np.zeros(len(c), dtype=bool)
                    if len(c) and getattr(self, "pieces", None) and name in self.pieces:
                        line, th = line_inside(self.pieces[name][0])
                        _, sd = segment_side(c - 0.5 * S * nrm_g, line)
                        po = sd == overriding_side(line, th)
                    pair_plus_over.append(po)
                if len(v):
                    # above the split (the weak plane's part, uw_split_inset) the fault's line up to the surface takes
                    # the shallowest pair's slip rate (Louis, 2026-11-19: "extend damage to the surface")
                    line, _ = line_inside(self.pieces[name][0])
                    line = np.vstack([a + np.outer(np.arange(4) / 4, b - a) for a, b in zip(line[:-1], line[1:])]
                                     + [line[-1:]])
                    k = int(np.argmax(np.hypot(c[:, 0], c[:, 1])))
                    up = np.hypot(line[:, 0], line[:, 1]) > np.hypot(*c[k])
                    c, v = np.vstack([c, line[up]]), np.r_[v, np.full(int(up.sum()), v[k])]
                    if SLIP_SIGMA > 0 and len(v) > 1:   # a dense line (an eighth of a rung): d is the distance to the fault
                        o = np.argsort(-np.hypot(c[:, 0], c[:, 1]))
                        c, v = c[o], v[o]
                        f = np.arange(8) / 8
                        c = np.vstack([a + np.outer(f, b - a) for a, b in zip(c[:-1], c[1:])] + [c[-1:]])
                        v = np.r_[np.concatenate([a + f * (b - a) for a, b in zip(v[:-1], v[1:])]), v[-1:]]
                pts.append(c)
                rates.append(v)
            self.slip_xy, self.slip_rate = np.vstack(pts), np.concatenate(rates)
            if FAULT_FLUX > 0:                   # the flux's slip rate: every node the nearest split pair's. Only the
                # split faces' own nodes enter the boundary integral, so the value elsewhere is never used; the split's
                # end nodes are not pairs and take the last pair's slip, not 0 (the hub, 16 Dec). Per face: a face off
                # the chosen side (uw_fault_flux_side) carries none
                from scipy.spatial import cKDTree
                pxy, prate = np.vstack(pair_pts), np.concatenate(pair_rates)
                plus_over = np.concatenate(pair_plus_over)
                fside = str(params.uw_fault_flux_side)
                on = {"Plus": np.ones(len(prate), dtype=bool), "Minus": np.ones(len(prate), dtype=bool)}
                if fside != "both":
                    on["Plus"] = plus_over if fside == "upper" else ~plus_over
                    on["Minus"] = ~on["Plus"]
                if len(prate):
                    self.split_r_top = float(np.hypot(pxy[:, 0], pxy[:, 1]).max())
                for side, var in self.slip_f.items():
                    vals = np.zeros(var.array.shape[0])
                    if len(prate):
                        vals[:] = (prate * on[side])[cKDTree(pxy).query(np.asarray(var.coords))[1]]
                    var.array[:, 0, 0] = vals
                if fside != "both" and len(prate) and 0.02 < plus_over.mean() < 0.98:
                    # the Plus copies must all lie on one side; a mixed fraction means the gathered normals and pair places
                    # do not line up (or the side test fails), and the flux would go to the wrong faces (the hub, 17 Dec)
                    raise RuntimeError(f"-uw_fault_flux_side {fside}: the Plus copy is on the overriding side at "
                                       f"{plus_over.mean():.2f} of {len(prate)} pairs, not 0 or 1; stopping")
                if not FLUX_SIDE_LOGGED and len(prate):
                    uw.pprint(f"FAULT FLUX SIDE {fside}: {len(prate)} pairs, Plus copy on the overriding side at "
                              f"{plus_over.mean():.2f} of them; flux on Plus at {on['Plus'].mean():.2f}, on Minus at "
                              f"{on['Minus'].mean():.2f}")
                    FLUX_SIDE_LOGGED.append(True)
        rec = solver_record(info, attempts, start, caught,
                            {"transfer": t_transfer, "stokes": time.perf_counter() - wall - t_transfer})
        if params.uw_wall_check:
            rec["wall_vn"] = self.wall_constraint()
        return {
            "newton": info.get("nonlinear_iterations"),
            "vel_its": info.get("vel_its_last"),
            "pres_its": info.get("pres_its_last"),
            "converged": bool(info.get("converged")),
            "slip": slips,
            "slip_max": max(slips.values()) if slips else 0.0,
            "solver": rec,
        }

    def wall_constraint(self):
        """The free-slip constraint as solved: the largest |v.n| over the velocity nodes on each wall (n radial: exact
        at a vertex, whose nodal normal is the measure-weighted mean of its two facets', and at a chord's midpoint),
        and how many node entries exceed 1e-8 of the largest |v| (a node shared between ranks counts on each). Kaiju, 2026-11-01: at np 32 a few wall nodes shared between
        ranks came out with v.n ~ |v| (the constraint row missing) while every other node held 1e-13; it showed only
        as a smaller dt. Collective."""
        xy = np.asarray(self.v.coords, dtype=float)
        v = np.asarray(self.v.array, dtype=float).reshape(-1, 2)
        r = np.hypot(xy[:, 0], xy[:, 1])
        vn = np.abs((v * xy).sum(1) / np.maximum(r, 1e-30))
        vmax = float(uw.utilities.gather_data(np.hypot(v[:, 0], v[:, 1]).max() if len(v) else 0.0, bcast=True).max())
        out = {"v_max": vmax}
        tol = 1e-4 * (r_o - r_i)                          # the faceted walls' mid-side nodes sit ~2e-5 inside
        for name, rw in (("inner", r_i), ("outer", r_o)):
            on = np.abs(r - rw) < tol
            m = float(uw.utilities.gather_data(vn[on].max() if on.any() else 0.0, bcast=True).max())
            n = int(uw.utilities.gather_data(int((vn[on] > 1e-8 * vmax).sum()), bcast=True).sum())
            out[name] = {"vn_max": m, "n_above": n}
        if out["inner"]["n_above"] or out["outer"]["n_above"]:
            uw.pprint(f"  WALL CONSTRAINT VIOLATED: |v.n| max inner {out['inner']['vn_max']:.3e} "
                      f"({out['inner']['n_above']} nodes), outer {out['outer']['vn_max']:.3e} "
                      f"({out['outer']['n_above']} nodes), |v| max {vmax:.3e}")
        return out

    def to_base(self):
        V_b.array[:, 0, :] = np.asarray(
            uw.function.global_evaluate(self.v.sym, onto(model_xy(V_b)))).reshape(-1, 2)
        self.edot_projection.solve()           # the quad source reads the solved projection's residual
        if EDOT_QUAD:
            self.edot_quad_fill()
        if int(params.uw_edot_compare) and not EDOT_COMPARE["done"]:
            edot_compare(self)
        edot = np.asarray(uw.function.global_evaluate(
            self.edot_p.sym[0], onto(model_xy(edot_p_b)))).ravel()
        edot_p_b.array[:, 0, 0] = np.maximum(edot, 0.0)
        if SLIP_DAMAGE:                          # the slip's damage rate on the base nodes: in the ladder, or a Gaussian
            from scipy.spatial import cKDTree
            src = np.zeros(slip_src_b.array.shape[0])
            gxy, grate = self.slip_xy, self.slip_rate
            if FAULT_FLUX > 0:                   # the split's slip is the flux on chi; the Gaussian only above the split
                above = np.hypot(gxy[:, 0], gxy[:, 1]) > self.split_r_top + 1.0e-9
                if not int(params.uw_fault_flux_above):     # or nowhere: the flux alone
                    above[:] = False
                gxy, grate = gxy[above], grate[above]
            if len(grate):
                d, k = cKDTree(gxy).query(np.asarray(model_xy(slip_src_b)))
                if SLIP_SIGMA > 0:
                    near = d < 3 * SLIP_SIGMA
                    if str(params.uw_slip_damage_side) != "both" and getattr(self, "pieces", None):
                        xy = np.asarray(model_xy(slip_src_b))
                        keep = np.zeros(len(xy), dtype=bool)
                        for spine, _ in self.pieces.values():   # each node's side of the nearest fault's line
                            line, th = line_inside(spine)
                            dist, side = segment_side(xy[near], line)
                            over = side == overriding_side(line, th)
                            keep[np.flatnonzero(near)] |= over if params.uw_slip_damage_side == "upper" else ~over
                        near &= keep
                    src[near] = (grate[k[near]] * np.exp(-0.5 * (d[near] / SLIP_SIGMA) ** 2)
                                 / (SLIP_SIGMA * np.sqrt(2 * np.pi)))
                else:
                    near = d < S
                    src[near] = grate[k[near]] * params.uw_strain_crit / float(model.slip_damage)
            slip_src_b.array[:, 0, 0] = src

    def edot_quad_fill(self):
        """uw_edot_source quad: the lumped projection of the plastic strain rate in place of the consistent one,
        value_i = int N_i f / int N_i, from two residual evaluations of the solved L2 projection (its residual is
        int N_i (u - f): at u = 0 it is -int N_i f, at u = 1 less that the lumped mass int N_i). The integrals are the
        projection's own quadrature with the exact finite-element gradients; f is non-negative pointwise, so the
        result is too, bounded by the local extremes, with no added length, each side of the split its own. The value
        is written as the library's solve writes it. Collective."""
        proj = self.edot_projection
        dm, snes = proj.dm, proj.snes
        x = dm.getGlobalVec()
        f0, f1 = x.duplicate(), x.duplicate()
        x.set(0.0)
        snes.computeFunction(x, f0)
        x.set(1.0)
        snes.computeFunction(x, f1)
        mass = f1.array - f0.array
        x.array[:] = -f0.array / mass
        if not EDOT_QUAD_CHECKED:
            from mpi4py import MPI
            l2 = np.asarray(proj.u.array[:, 0, 0])
            uw.pprint(f"EDOT QUAD CHECK: lumped mass min {uw.mpi.comm.allreduce(float(mass.min()) if len(mass) else 1.0, op=MPI.MIN):.3e}; "
                      f"lumped source min {uw.mpi.comm.allreduce(float(x.array.min()) if len(mass) else 0.0, op=MPI.MIN):.3e} "
                      f"max {uw.mpi.comm.allreduce(float(x.array.max()) if len(mass) else 0.0, op=MPI.MAX):.3e}; the L2 "
                      f"projection min {uw.mpi.comm.allreduce(float(l2.min()) if len(l2) else 0.0, op=MPI.MIN):.3e} "
                      f"max {uw.mpi.comm.allreduce(float(l2.max()) if len(l2) else 0.0, op=MPI.MAX):.3e}")
            EDOT_QUAD_CHECKED.append(True)
        lvec = dm.getLocalVec()
        dm.globalToLocal(x, lvec)
        proj.u.vec.array[:] = lvec.array[:]
        proj.mesh._stale_lvec = True
        target = getattr(proj.u, "_base_var", proj.u)
        target._sync_lvec_to_gvec()
        if hasattr(target, "_canonical_data"):
            target._canonical_data = None
        dm.restoreLocalVec(lvec)
        dm.restoreGlobalVec(x)
        f0.destroy()
        f1.destroy()

    def render_fields_to_base(self):
        self.eta_projection.solve()
        self.ratio_projection.solve()
        log_eta_b.array[:, 0, 0] = np.asarray(
            uw.function.global_evaluate(self.log_eta.sym[0], onto(model_xy(log_eta_b)))).ravel()
        yield_ratio_b.array[:, 0, 0] = np.asarray(
            uw.function.global_evaluate(self.yield_ratio.sym[0], onto(model_xy(yield_ratio_b)))).ravel()


def _ls_signed(xy, line):
    """Signed distance of the points ``xy`` (Cartesian) to the polyline ``line`` (Cartesian, from above the surface
    down), the line extended above the wall along its first segment and below its end along its last by the band:
    + on the overriding plate's side."""
    band = float(params.uw_levelset_band_km) / MODEL_UNIT["km"]
    a, b = line[1] - line[0], line[-1] - line[-2]
    ext = np.vstack([line[0] - 0.1 * a / np.linalg.norm(a), line, line[-1] + (band + 0.1) * b / np.linalg.norm(b)])
    dist, side = segment_side(xy, ext)
    th = float(np.arctan2(line[0, 1], line[0, 0]))
    over = overriding_side(ext, th)
    return np.where(side == over, 1.0, -1.0) * np.minimum(dist, band)


def levelset_fault(best):
    """The fault from the level set's contour (map coordinates, from the surface down): smoothed along its length by a
    running mean over uw_levelset_build_smooth_km (its ends kept), with a stub above the wall along its first
    direction, resampled at the rung spacing in the plane; theta, dip and depth as the fit gives them."""
    km = MODEL_UNIT["km"]
    s = np.r_[0.0, np.cumsum(np.linalg.norm(np.diff(best, axis=0), axis=1))]
    h = 0.5 * float(params.uw_levelset_grid_km) / km
    t = np.arange(0.0, s[-1] + 1e-12, h)
    c = np.c_[np.interp(t, s, best[:, 0]), np.interp(t, s, best[:, 1])]
    n = max(1, int(round(float(params.uw_levelset_build_smooth_km) / km / h / 2)))
    if len(c) > 2 * n + 2:
        cs = c.copy()
        for i in range(n, len(c) - n):
            cs[i] = c[i - n:i + n + 1].mean(axis=0)
        c = cs
    cap = fault_depth_cap()
    deep = np.flatnonzero(-c[:, 1] >= cap)
    if len(deep) and deep[0] > 0:                            # ends at the cap exactly
        j = int(deep[0])
        f = (cap + c[j - 1, 1]) / (c[j - 1, 1] - c[j, 1])
        c = np.vstack([c[:j], c[j - 1] + f * (c[j] - c[j - 1])])
    d = c[min(4, len(c) - 1)] - c[0]
    d = d / np.linalg.norm(d)
    if d[1] >= 0:
        return None
    wall = c[0] - (-c[0, 1] / -d[1]) * d if c[0, 1] < 0 else c[0]
    pol = np.vstack([wall - stub_length(d) * d, wall, c[1:]])
    radius = r_o + pol[:, 1]
    poly = resample_polyline(np.c_[radius * np.cos(pol[:, 0] / r_o), radius * np.sin(pol[:, 0] / r_o)], S, 1)
    rp = np.hypot(poly[:, 0], poly[:, 1])
    k = int(np.argmax(rp <= r_o))
    wk = (rp[k - 1] - r_o) / max(rp[k - 1] - rp[k], 1e-12)
    at_wall = poly[k - 1] + wk * (poly[k] - poly[k - 1])
    theta_t = float(np.arctan2(at_wall[1], at_wall[0]))
    below = poly[np.argmin(np.abs(r_o - rp - 0.03))]
    r_hat = at_wall / np.linalg.norm(at_wall)
    down = (below - at_wall) / max(np.linalg.norm(below - at_wall), 1e-12)
    dip = float(np.degrees(np.arctan2(-down @ r_hat, down @ np.array([-r_hat[1], r_hat[0]]))))
    return {"points": poly.tolist(), "theta": theta_t, "dip": dip, "depth": float((r_o - rp).max()),
            "locator": "levelset", "spline_top_dip": float(np.degrees(np.arctan2(-d[1], abs(d[0]))))}


def levelset_step(faults_in_use, k, fit=None):
    """The level set's step (uw_levelset): initialise phi from the fault in use when it is still all zero; gather the
    particles within the band, grid phi (linear), smooth, contour phi = 0; keep the contour nearest the last one (or
    the fault in use), from the surface down to the cap; every uw_levelset_reinit_every steps reset |phi| to the
    distance from it (sign kept). Returns the record's entry. Collective."""
    from scipy.interpolate import griddata
    from scipy.ndimage import gaussian_filter
    import contourpy
    km = MODEL_UNIT["km"]
    var = markers["phi"][0]
    xy = np.asarray(swarm_xy(), dtype=float).reshape(-1, 2)
    if not faults_in_use:
        return None
    use = np.asarray(faults_in_use[0]["points"], dtype=float)
    use_in = line_inside(use)[0]
    phi = np.asarray(var.array[:, 0, 0]).ravel()
    if float(uw.utilities.gather_data(np.array([np.abs(phi).max() if phi.size else 0.0]), bcast=True).max()) == 0.0:
        var.array[:, 0, 0] = _ls_signed(xy, use_in)          # first: from the fault in use
        var._update()
        phi = np.asarray(var.array[:, 0, 0]).ravel()
        uw.pprint("  level set: phi initialised from the fault in use")
    band = float(params.uw_levelset_band_km) / km
    hint = float(faults_in_use[0]["theta"])
    th = np.arctan2(xy[:, 1], xy[:, 0])
    X, Y = r_o * (hint + wrap(th - hint)), -(r_o - np.hypot(xy[:, 0], xy[:, 1]))
    cap = fault_depth_cap()
    near = (np.abs(phi) < 0.999 * band) & (-Y < cap + band)
    gx = uw.utilities.gather_data(X[near], bcast=True)
    gy = uw.utilities.gather_data(Y[near], bcast=True)
    gp = uw.utilities.gather_data(phi[near], bcast=True)
    out = {"particles": int(len(gp))}
    if len(gp) < 50:
        out["note"] = "too few particles within the band"
        return out
    h = float(params.uw_levelset_grid_km) / km
    xs = np.arange(gx.min(), gx.max() + h, h)
    ys = np.arange(max(gy.min(), -(cap + band)), 0.0 + 1e-12, h)
    GX, GY = np.meshgrid(xs, ys)
    G = griddata(np.c_[gx, gy], gp, (GX, GY), method="linear")
    G = np.where(np.isfinite(G), G, np.nan)
    if float(params.uw_levelset_smooth_km) > 0:          # smoothing that leaves the gaps out (normalised convolution)
        sg = float(params.uw_levelset_smooth_km) / float(params.uw_levelset_grid_km)
        w = gaussian_filter(np.isfinite(G).astype(float), sg)
        G = np.where(np.isfinite(G), gaussian_filter(np.nan_to_num(G), sg) / np.maximum(w, 1e-9), np.nan)
    from scipy.spatial import cKDTree
    gen = contourpy.contour_generator(xs, ys, G)
    lines = gen.lines(0.0)
    if not lines:
        out["note"] = "no zero contour"
        return out
    ref = LS["curve"] if LS["curve"] is not None else np.c_[r_o * (hint + wrap(np.arctan2(use_in[:, 1], use_in[:, 0]) - hint)),
                                                            -(r_o - np.hypot(use_in[:, 0], use_in[:, 1]))]
    def score(l):                                            # the mean distance from the reference curve to this one
        return float(np.mean(cKDTree(l).query(ref)[0]))
    best = min(lines, key=score)
    out["paths"] = len(lines)
    froms = [float(v) for v in str(params.uw_levelset_from_km).replace(",", " ").split() if v.strip()]
    if froms:
        # the boundary from the slab side: each phi = -D contour moved D along the unit gradient toward phi = 0
        Gf = np.nan_to_num(G)
        gyy, gxx = np.gradient(Gf, h)
        ests = []
        for D in froms:
            Dm = D / km
            cand = gen.lines(-Dm)
            if not cand:
                continue
            c = min(cand, key=lambda l: float(np.mean(cKDTree(l).query(best)[0])))
            ix = np.clip(np.round((c[:, 0] - xs[0]) / h).astype(int), 0, len(xs) - 1)
            iy = np.clip(np.round((c[:, 1] - ys[0]) / h).astype(int), 0, len(ys) - 1)
            nrm = np.c_[gxx[iy, ix], gyy[iy, ix]]
            nrm /= np.maximum(np.linalg.norm(nrm, axis=1), 1e-12)[:, None]
            ests.append(c + Dm * nrm)
        if ests:
            base = ests[len(ests) // 2]
            stack, spread = [base], np.zeros(len(base))
            for e in ests:
                if e is base:
                    continue
                d, k = cKDTree(e).query(base)
                ok = d < 0.01                                # within 29 km: the same stretch of boundary
                q = np.where(ok[:, None], e[k], base)
                stack.append(q)
                spread = np.maximum(spread, np.where(ok, d, 0.0))
            best = np.mean(stack, axis=0)
            dep_b = -best[:, 1]
            mm = (dep_b > 0.01) & (dep_b < cap)
            out["spread_km"] = round(float(np.max(spread[mm]) * km) if mm.any() else float("nan"), 1)
            out["from_km"] = froms
    best = best[::-1] if best[0, 1] < best[-1, 1] else best      # from its shallow end down (its own order: it may fold)
    deep = np.flatnonzero(-best[:, 1] > cap)
    best = best[:deep[0] + 1] if len(deep) else best           # to the cap
    crust_mode = str(params.uw_levelset_init) == "crust"
    if crust_mode:
        # the crust's top runs on under the incoming plate's seafloor to the ridge: the fault is the part from the cap up
        # to where it first rises above uw_levelset_fault_top_km, a radial link above it to the surface (passive)
        ztop = float(params.uw_levelset_fault_top_km) / km
        shallow = np.flatnonzero(-best[:, 1] < ztop)
        if not len(shallow) or shallow[-1] >= len(best) - 3:
            out["note"] = "the crust's top does not descend below uw_levelset_fault_top_km"
            return out
        k0 = int(shallow[-1])
        f = (ztop + best[k0, 1]) / (best[k0, 1] - best[k0 + 1, 1])
        p0 = best[k0] + f * (best[k0 + 1] - best[k0])
        link = np.c_[np.full(8, p0[0]), np.linspace(0.0, p0[1], 8)]
        best = np.vstack([link[:-1], p0, best[k0 + 1:]])
        out["fault_top_depth"] = float(ztop)
    if len(best) < 5:
        out["note"] = "the zero contour does not reach below the surface"
        return out
    if not crust_mode and best[0, 1] < 0 and -best[0, 1] < 0.1 * cap:  # the grid's last row lies under the surface: carried
        e = best[0] - best[min(3, len(best) - 1)]     # on to it along the contour's own direction
        if e[1] > 0:
            best = np.vstack([best[0] + (-best[0, 1] / e[1]) * e, best])
    LS["curve"] = best
    Zc = (r_o + best[:, 1:2]) * np.c_[np.cos(best[:, 0] / r_o), np.sin(best[:, 0] / r_o)]     # Cartesian
    # against the fault in use: by depth, the distance from the contour's points to the fault's line
    d_use = segment_side(Zc, use_in)[0] * km
    dep = -best[:, 1] * km
    by = {}
    for z0 in range(0, 450, 50):
        m = (dep >= z0) & (dep < z0 + 50)
        if m.any():
            by[str(z0)] = [round(float(np.median(d_use[m])), 1), round(float(d_use[m].max()), 1)]
    top = float(best[0, 0] / r_o)
    if fit:                                                  # against the fit (with uw_levelset_build: for comparison)
        fl = line_inside(np.asarray(fit[0]["points"], dtype=float))[0]
        d_fit = segment_side(Zc, fl)[0] * km
        byf = {}
        for z0 in range(0, 450, 50):
            m = (dep >= z0) & (dep < z0 + 50)
            if m.any():
                byf[str(z0)] = [round(float(np.median(d_fit[m])), 1), round(float(d_fit[m].max()), 1)]
        out.update({"to_fit_km": byf, "fit_top_km": float(wrap(float(fit[0]["theta"]) - top) * r_o * km)})
    if int(params.uw_levelset_build):
        LS["built"] = levelset_fault(best)
        if LS["built"] and crust_mode:                 # where the curve bridge, the split and the damage zone start
            LS["built"]["spline_trench_depth"] = float(params.uw_levelset_fault_top_km) / km
    out.update({"top_theta": top, "top_km_from_fault": float(wrap(top - hint) * r_o * km),
                "reach_km": float(dep.max()), "to_fault_km": by,
                "points": np.c_[best[::2, 0] / r_o, -best[::2, 1]].round(6).tolist()})
    if ocrust_on:                                            # the line particles on the overriding side of the contour
        oc = np.asarray(markers["ocrust"][0].array[:, 0, 0]).ravel() > 0.5
        sx = uw.utilities.gather_data(xy[oc, 0], bcast=True)
        sy = uw.utilities.gather_data(xy[oc, 1], bcast=True)
        if len(sx):
            P = np.c_[sx, sy]
            d, side = segment_side(P, Zc)
            over = overriding_side(Zc, top)
            m = d < 3.0 * float(model.fault_above_ocrust)
            pdep = (r_o - np.hypot(P[:, 0], P[:, 1])) * km
            share = {}
            for z0 in range(0, 450, 50):
                mm = m & (pdep >= z0) & (pdep < z0 + 50)
                if mm.sum() >= 5:
                    share[str(z0)] = round(float((side[mm] == over).mean()), 2)
            out["line_above_share"] = share
            # the test (Louis, 2026-11-29): the crust's line against the boundary, by depth: its median signed distance
            # (km, + overriding side); the boundary is the crust's top, so ~ -uw_fault_above_ocrust_km everywhere
            sgn = np.where(side == over, 1.0, -1.0) * d * km
            offs = {}
            for z0 in range(0, 450, 50):
                mm = (d < 0.03) & (pdep >= z0) & (pdep < z0 + 50)
                if mm.sum() >= 5:
                    offs[str(z0)] = round(float(np.median(sgn[mm])), 1)
            out["line_offset_km"] = offs
    if int(params.uw_levelset_reinit_every) > 0 and (k + 1) % int(params.uw_levelset_reinit_every) == 0:
        mag = np.abs(_ls_signed(xy, Zc))
        var.array[:, 0, 0] = np.where(phi >= 0, 1.0, -1.0) * mag
        var._update()
        out["reinit"] = True
    return out


def plate_velocities(faults):
    """Tangential surface velocity (positive toward +theta) uw_advect_offset_km on each side
    of every trench, just inside the outer wall: {name: (v at -theta side, v at +theta
    side)}. Collective."""
    if not faults:
        return {}
    pts = []
    for f in faults:
        for sign in (-1.0, 1.0):
            th = f["theta"] + sign * model.advect_offset / r_o
            pts.append([(r_o - 0.01) * np.cos(th), (r_o - 0.01) * np.sin(th)])
    pts = np.array(pts)
    v = np.asarray(uw.function.global_evaluate(V_b.sym, onto(pts))).reshape(-1, 2)
    th = np.arctan2(pts[:, 1], pts[:, 0])
    v_t = -v[:, 0] * np.sin(th) + v[:, 1] * np.cos(th)
    return {f["name"]: (float(v_t[2 * n]), float(v_t[2 * n + 1])) for n, f in enumerate(faults)}


def write_records(records):
    with uw.selective_ranks(0) as selected:
        if selected:
            with open(os.path.join(out, "records.json"), "w") as f:
                json.dump(records, f, indent=1)


def write_solver_fields(faulted, step):
    """The solver's (faulted, split) mesh and its V, P at checkpoint ``step``: the mesh by
    Mesh.write (it reloads exactly, split copies included: 33650 cells and 17313 vertices
    at np 16 and np 1), V and P as their values at their DOF coordinates nudged onto their
    own side of each fault (split_nudges), gathered to rank 0. A restart matches them to
    the rebuilt mesh's DOFs by position, on any rank count. Returns the file names."""
    files = {"mesh": f"annulus.solver_mesh.{step:05d}.h5"}
    faulted.mesh.write(os.path.join(out, files["mesh"]))
    for name, var in (("V", faulted.v), ("P", faulted.p)):
        files[name] = write_solver_var(faulted, var, name, step)
    return files


def write_solver_var(faulted, var, name, step):
    """One faulted-mesh variable at checkpoint ``step``, as write_solver_fields stores V and P (values at the DOF
    coordinates nudged onto their own side of each fault, gathered to rank 0). Returns the file name."""
    import h5py
    values = var.array[:, 0, :]
    xy = uw.utilities.gather_data((np.asarray(model_xy(var)) + faulted.split_nudges(var)).ravel())
    vals = uw.utilities.gather_data(values.ravel())
    fname = f"annulus.solver_mesh.{name}.{step:05d}.h5"
    with uw.selective_ranks(0) as selected:
        if selected:
            with h5py.File(os.path.join(out, fname), "w") as h:
                h["coords"] = np.asarray(xy).reshape(-1, 2)
                h["values"] = np.asarray(vals).reshape(-1, values.shape[1])
    return fname


EDOT_COMPARE = {"done": False, "files": {}}
EDOT_QUAD = str(params.uw_edot_source) == "quad"
EDOT_QUAD_CHECKED = []                      # the first fill's check is logged once (the list is truthy after it)
if str(params.uw_edot_source) not in ("l2", "quad"):
    raise ValueError(f"-uw_edot_source must be l2 or quad, not {params.uw_edot_source}")
if EDOT_QUAD and float(params.uw_edot_smoothing_km) > 0:
    raise ValueError("-uw_edot_source quad has no smoothing: -uw_edot_smoothing_km must be 0 with it")


def edot_compare(faulted):
    """uw_edot_compare: the plastic strain rate's projection three ways on this faulted mesh, written to the solver
    mesh (step = the current step). Collective."""
    mesh = faulted.mesh
    f = faulted.edot_projection.uw_function
    cell = (float(params.uw_edot_compare_cell_km) / MODEL_UNIT["km"] if float(params.uw_edot_compare_cell_km) > 0
            else float(S))
    smooth = uw.discretisation.MeshVariable(f"edot_smooth_{id(faulted)}", mesh, 1, degree=1)
    proj = uw.systems.Projection(mesh, smooth)
    proj.smoothing = cell ** 2
    proj.uw_function = f
    proj.solve()
    sw = uw.swarm.Swarm(mesh)
    quad = uw.swarm.SwarmVariable(f"edot_quad_{id(faulted)}", sw, 1, proxy_location="nodes", proxy_degree=1,
                                  proxy_sampling="project", proxy_empty=0.0)
    sw.add_particles_with_coordinates(np.ascontiguousarray(dmg_birth_points(mesh)))    # every rank
    xy = np.asarray(sw._particle_coordinates.data, dtype=float).reshape(-1, 2)
    # uw.unwrap: global_evaluate of a bare UW expression fails on this build (underworld3 #1405, fixed in 88a4c4db)
    vals = _eval_at(uw.unwrap(f), xy).ravel()
    if len(xy):
        quad.array[:, 0, 0] = np.maximum(vals, 0.0)
    quad._update()
    quad._update_proxy_if_stale()
    step = EDOT_COMPARE.get("step", 0)
    for name, var in (("edot_cons", faulted.edot_p), ("edot_smooth", smooth), ("edot_quad", quad._meshVar)):
        EDOT_COMPARE["files"][name] = write_solver_var(faulted, var, name, step)
    uw.pprint(f"EDOT COMPARE step {step}: consistent, smoothed over {cell * MODEL_UNIT['km']:.1f} km, and the "
              f"integration-point swarm's lumped projection ({uw.mpi.comm.allreduce(len(xy))} points) written")
    EDOT_COMPARE["done"] = True


def write_solver_diagnostics(faulted, step):
    """The plastic strain rate and the yield ratio on the solver's own (faulted, split) mesh at checkpoint ``step``
    (Louis, 2026-11-18: "add plastic strain rate to the solver-mesh checkpoint"): the base mesh's copies are one
    17 km cell across near the surface, as wide as a 17 km yield zone. Read by the analysis scripts only; a restart
    does not need them. Returns the file names."""
    pairs = [("edot_plastic", faulted.edot_p), ("yield_ratio", faulted.yield_ratio)]
    if DMG_MODE == 2:      # the damage the rheology reads, each side its own (the hub, 11 Dec: measure it here)
        faulted.dmg_var._update_proxy_if_stale()
        pairs.append(("damage", faulted.dmg_var._meshVar))
    return {name: write_solver_var(faulted, var, name, step) for name, var in pairs}


def read_solver_fields(faulted, files):
    """Seed a faulted mesh from checkpointed V, P (write_solver_fields): each DOF takes the
    saved value at the nearest saved nudged coordinate. Returns the largest match distance
    over all ranks: zero when the rebuilt mesh is the checkpointed one."""
    import h5py
    from scipy.spatial import cKDTree
    worst = 0.0
    for name, var in (("V", faulted.v), ("P", faulted.p)):
        with h5py.File(os.path.join(out, files[name]), "r") as h:
            xy, values = h["coords"][...], h["values"][...]
        dist, idx = cKDTree(xy).query(np.asarray(model_xy(var)) + faulted.split_nudges(var))
        var.array[:, 0, :] = values[idx]
        worst = max(worst, float(dist.max()) if len(dist) else 0.0)
    faulted.has_guess = True
    return float(uw.utilities.gather_data(worst, bcast=True).max())


def write_base_nodes(step):
    """A moving base's vertex positions at checkpoint ``step``, keyed by their positions as built (BASE_XY0),
    gathered to rank 0 in annulus.base_nodes.<step>.h5. Returns the file name."""
    import h5py
    name = f"annulus.base_nodes.{step:05d}.h5"
    built = uw.utilities.gather_data(BASE_XY0.ravel())
    moved = uw.utilities.gather_data(np.asarray(base.dm.getCoordinatesLocal().array).ravel())
    with uw.selective_ranks(0) as selected:
        if selected:
            with h5py.File(os.path.join(out, name), "w") as h:
                h["built"] = np.asarray(built).reshape(-1, 2)
                h["moved"] = np.asarray(moved).reshape(-1, 2)
    return name


def restore_base_nodes(name):
    """Move the base, built unmoved, to the vertex positions of ``name`` (write_base_nodes), inside the library's
    field-transfer wrapper as its movers do. Returns the largest distance from a vertex as built to its key; the base
    is moved only when that is round-off, i.e. when it was built as the checkpoint's was."""
    import h5py
    from scipy.spatial import cKDTree
    from underworld3.discretisation.remesh import remesh_with_field_transfer
    with h5py.File(os.path.join(out, name), "r") as h:
        built, moved = h["built"][...], h["moved"][...]
    xy = np.asarray(base.dm.getCoordinatesLocal().array).reshape(-1, 2)
    dist, idx = cKDTree(built).query(xy)
    worst = float(uw.utilities.gather_data(dist.max() if dist.size else 0.0, bcast=True).max())
    if worst <= 1.0e-9:
        target = moved[idx]
        remesh_with_field_transfer(base, lambda: base._deform_mesh(target))
    return worst


def checkpoint(step, t, records, faulted, faults, next_id, decisions):
    faulted.render_fields_to_base()
    mesh_vars = [V_b, T_b, log_eta_b, yield_ratio_b, gamma_b, edot_p_b]
    for var, picture, _ in markers.values():
        picture.array[:, 0, 0] = np.asarray(
            uw.function.global_evaluate(var.sym[0], onto(model_xy(picture)))).ravel()
        mesh_vars.append(picture)
    if swarm_on:
        crust_swarm.write_timestep("annulus", "crust_swarm", index=step,
                                   swarmVars=[m[0] for m in markers.values()], outputPath=out)
    if DMG_SWARM:
        dmg_swarm.write_timestep("annulus", "damage_swarm", index=step, swarmVars=[dmg_var], outputPath=out)
    # a moving base writes its mesh at every checkpoint (annulus.mesh.<step>.h5); a fixed one once (00000)
    base.write_timestep("annulus", index=step, outputPath=out, meshVars=mesh_vars, meshUpdates=MOVING)
    solver_files = write_solver_fields(faulted, step)
    solver_diagnostics = write_solver_diagnostics(faulted, step)
    nodes = write_base_nodes(step) if MOVING else None
    # everything a restart from here reads: it refuses to start if any is missing
    needed = [f"annulus.mesh.{v.clean_name}.{step:05d}.h5" for v in (T_b, V_b, gamma_b)] + list(solver_files.values())
    if nodes:
        needed.append(nodes)
    if DMG_SWARM:
        needed += [f"annulus.damage_swarm.{step:05d}.h5", f"annulus.damage_swarm.{dmg_var.name}.{step:05d}.h5"]
    if swarm_on:
        needed += [f"annulus.crust_swarm.{step:05d}.h5"] + [f"annulus.crust_swarm.{name}.{step:05d}.h5"
                                                          for name in markers]
    with uw.selective_ranks(0) as selected:
        if selected:
            with open(os.path.join(out, f"state_{step:05d}.json"), "w") as f:
                json.dump({"step": step, "t": t, "params": params.to_dict(), "model": MODEL, "model_unit": MODEL_UNIT,
                           "faults": faults, "rung_spacing": S,
                           "next_id": next_id, "ridge_origin": theta_0, "ridges": ridges,
                           # the first fault, for the single-fault readers (renders)
                           "theta_trench": faults[0]["theta"] if faults else float(params.uw_theta_trench),
                           "dip": faults[0]["dip"] if faults else float(params.uw_dip),
                           "fault_depth": faults[0]["depth"] if faults else 0.0,
                           # the traces of the faults built into THIS checkpoint's mesh: a fault the
                           # step's detection just formed is not placed until the next step's rebuild
                           "traces": [faulted.pieces[f["name"]][1].tolist() for f in faulted.faults],
                           # what steers the next decisions (restored_decisions)
                           "decisions": dict(decisions, built=faulted.faults),
                           "solver_checkpoint": solver_files, "solver_diagnostics": solver_diagnostics,
                           "base_nodes": nodes, "checkpoint_files": needed},
                          f, indent=1, default=str)
    write_records(records)


# ----------------------------------------------------------------------------- initial state
records = []
def slab_temperature(xy):
    """The prescribed state from an age line (see the parameters): interior at T_i, the
    surface plates by half-space cooling of the surface age, and the slab by half-space
    cooling of the age continued down the fault plane, into the subducting side only.
    T is the colder of the plate and the slab values. Any numpy array of points."""
    from scipy.special import erf, erfc
    xy = np.asarray(xy, dtype=float)
    r = np.hypot(xy[:, 0], xy[:, 1])
    theta = np.arctan2(xy[:, 1], xy[:, 0])
    depth = np.maximum(r_o - r, 0.0)
    theta_t, phi = float(params.uw_theta_trench), np.deg2rad(float(params.uw_dip))
    over = 1.0 if params.uw_dip < 90 else -1.0            # the overriding plate's side (+theta for a dip below 90)
    T_i = float(model.T_interior)

    def half_space(dist, age):
        return T_i * erf(dist / (2.0 * np.sqrt(np.maximum(age, 1e-8))))

    # the surface age: a ramp from the ridge to the trench on each side, each plate measured from
    # the trench round to its own ridge (an overriding plate may reach past the antipode, to a
    # subducting plate's ridge near the trench: uw_ridge_over_km 0, the one ridge)
    rel = over * wrap(theta - theta_t)                    # positive on the overriding side
    rel_o = np.mod(over * (theta - theta_t), 2 * np.pi)   # the angle into the overriding side, 0 to 2 pi
    rel_s = 2 * np.pi - rel_o                             # the angle into the subducting side
    ridge_o, ridge_s = abs(float(model.ridge_over)), abs(float(model.ridge_sub))
    age_thin = float(model.age_thin)
    age_o = model.age_over * np.clip(1 - rel_o / max(ridge_o, 1e-6), 0, 1)
    age_s = model.age_sub * np.clip(1 - rel_s / max(ridge_s, 1e-6), 0, 1)
    if not params.uw_over_plate:                          # no overriding plate: the thin layer
        age_o = np.full_like(age_o, age_thin)
    elif model.over_gap > 0:                          # the plate set back from the trench
        w = np.clip((rel_o * r_o - model.over_gap) / max(model.over_ramp, 1e-6), 0, 1)
        age_o = age_thin + (age_o - age_thin) * w
    if model.cont_age > 0:                            # the continent: a uniform, old lid
        cont_end = float(model.cont_extent) or ridge_o
        in_cont = (rel_o * r_o >= float(model.over_gap)) & (rel_o < cont_end)
        age_o = np.where(in_cont, float(model.cont_age), age_o)
    age_surface = np.maximum(np.where(rel_s <= ridge_s, age_s, age_o), age_thin)
    T_plate = half_space(depth, age_surface)
    if params.uw_top_hot:                                 # no cooling at all where the surface is held hot
        T_plate = np.maximum(T_plate, T_i * hot_top_window(rel * r_o))
    # the slab: the age line is the fault plane from the trench, down-dip to uw_slab_length_km
    r_hat = np.array([np.cos(theta_t), np.sin(theta_t)])
    t_hat = np.array([-np.sin(theta_t), np.cos(theta_t)])
    down = np.cos(phi) * t_hat - np.sin(phi) * r_hat
    n_sub = -np.sign(np.cos(phi)) * (np.sin(phi) * t_hat + np.cos(phi) * r_hat)   # into the subducting side
    a = r_hat * r_o
    rel_xy = xy - a
    s_raw = rel_xy @ down
    s_along = np.clip(s_raw, 0.0, model.slab_length)
    n_into = rel_xy @ n_sub
    # one-sided along the plane: on the overriding side the slab does not cool the wedge;
    # beyond the tip the profile wraps round (a rounded end)
    # time since the slab's top left the overriding plate's base (cold against the plate above it)
    contact = float(model.slab_contact)
    if contact < 0:
        contact = 2.0 * np.sqrt(float(model.age_over)) if params.uw_over_plate else 0.0
    s_contact = contact / max(abs(np.sin(phi)), 0.1)
    tau = np.maximum(s_along - s_contact, 0.0) / max(float(model.slab_rate), 1e-6)
    # cold top: T = 0 on the plane, the plate's half-space profile into the subducting
    # side (its age continued down-dip) and a short cooled halo into the wedge, so the
    # field is continuous across the plane; the profile fades beyond either end of the
    # segment over its own diffusion length, so the tip is rounded on both sides
    age_end = float(model.age_sub) + tau
    overshoot = np.maximum(s_raw - model.slab_length, 0.0) + np.maximum(-s_raw, 0.0)
    end_factor = erfc(overshoot / (2.0 * np.sqrt(age_end)))
    wedge_age = age_end if float(model.slab_wedge_age) < 0 else float(model.slab_wedge_age)   # < 0: the slab's own age
    scale = np.where(n_into >= 0, 2.0 * np.sqrt(age_end), 2.0 * np.sqrt(wedge_age))
    T_slab = T_i - T_i * end_factor * erfc(np.abs(n_into) / scale)
    return np.minimum(T_plate, T_slab)


def layer_marker(xy, thick):
    """1 in a layer ``thick`` thick of the slab state: at the subducting plate's surface
    (from its ridge to the trench) and down the slab's top face (the plane, into the
    subducting side) to the slab's end; the geometry of slab_temperature."""
    crust_thick = thick
    xy = np.asarray(xy, dtype=float)
    r = np.hypot(xy[:, 0], xy[:, 1])
    theta = np.arctan2(xy[:, 1], xy[:, 0])
    depth = np.maximum(r_o - r, 0.0)
    theta_t, phi = float(params.uw_theta_trench), np.deg2rad(float(params.uw_dip))
    over = 1.0 if params.uw_dip < 90 else -1.0
    rel = over * wrap(theta - theta_t)
    ridge_s = abs(float(model.ridge_sub))
    plate = (rel < 0) & (np.abs(rel) < ridge_s) & (depth < crust_thick)
    r_hat = np.array([np.cos(theta_t), np.sin(theta_t)])
    t_hat = np.array([-np.sin(theta_t), np.cos(theta_t)])
    down = np.cos(phi) * t_hat - np.sin(phi) * r_hat
    n_sub = -np.sign(np.cos(phi)) * (np.sin(phi) * t_hat + np.cos(phi) * r_hat)
    rel_xy = xy - r_hat * r_o
    s_raw, n_into = rel_xy @ down, rel_xy @ n_sub
    slab = (s_raw >= 0) & (s_raw <= model.slab_length - crust_thick) & (n_into >= 0) & (n_into < crust_thick)
    return (plate | slab).astype(float)


def over_marker(xy, thick):
    """1 in the compositional overriding plate of the slab state: a layer ``thick`` thick
    at the surface on the overriding side, from uw_over_gap_km (arc length) behind the trench
    to the overriding plate's ridge."""
    xy = np.asarray(xy, dtype=float)
    r = np.hypot(xy[:, 0], xy[:, 1])
    theta = np.arctan2(xy[:, 1], xy[:, 0])
    depth = np.maximum(r_o - r, 0.0)
    over = 1.0 if params.uw_dip < 90 else -1.0
    rel = over * wrap(theta - float(params.uw_theta_trench))
    ridge_o = float(model.cont_extent) or abs(float(model.ridge_over))
    plate = (rel * r_o >= float(model.over_gap)) & (rel < ridge_o) & (depth < thick)
    return plate.astype(float)


def crust_spacing():
    """The lattice spacing of the dense melange layer: about uw_crust_ppc particles per (triangular) cell."""
    return H_B / np.sqrt(2.0 * float(params.uw_crust_ppc))


def crust_layer_points(spacing, surface_only=False):
    """A lattice at ``spacing`` through the slab state's melange layer: the subducting plate's
    surface layer (ridge to trench) and, unless ``surface_only``, the slab's top face, in the
    layer's own frame (along it and across it), kept where layer_marker says melange."""
    theta_t, phi = float(params.uw_theta_trench), np.deg2rad(float(params.uw_dip))
    over = 1.0 if params.uw_dip < 90 else -1.0
    ridge_s = abs(float(model.ridge_sub))
    across = np.arange(0.5 * spacing, crust_thick, spacing)
    rel = -np.arange(0.5 * spacing / r_o, ridge_s, spacing / r_o)
    R, D = np.meshgrid(rel, across, indexing="ij")
    th, rad = theta_t + over * R.ravel(), r_o - D.ravel()
    pts = [np.c_[rad * np.cos(th), rad * np.sin(th)]]
    if not surface_only:
        r_hat = np.array([np.cos(theta_t), np.sin(theta_t)])
        t_hat = np.array([-np.sin(theta_t), np.cos(theta_t)])
        down = np.cos(phi) * t_hat - np.sin(phi) * r_hat
        n_sub = -np.sign(np.cos(phi)) * (np.sin(phi) * t_hat + np.cos(phi) * r_hat)
        sa = np.arange(0.5 * spacing, float(model.slab_length) - crust_thick, spacing)
        Sg, Ng = np.meshgrid(sa, across, indexing="ij")
        pts.append(r_hat * r_o + Sg.ravel()[:, None] * down + Ng.ravel()[:, None] * n_sub)
    xy = onto(np.vstack(pts))
    return xy[layer_marker(xy, crust_thick) > 0.5]


# add_particles_with_coordinates ends in the swarm DM's migrate, which is collective: every rank must call it, with or
# without points. To 2026-12-09 the refills called it only where this rank had candidates (ranks drop the candidates
# near their own particles, so near a full layer one rank can have none), and that rank went on alone; the probable cause
# of the Q10c hangs (job 5118, the damage swarm, hung the same way at step 0: the rest in ompi_comm_nextcid / migrate)
def refill_crust():
    """Top up the melange layer on the subducting plate's surface: lattice points of the dense layer
    (uw_crust_ppc spacing) where the layer is (its proxy >= 0.5) and no melange particle on this
    rank lies within 0.75 spacing become melange particles; other markers from the nearest
    particle. Melange is never made where there was none, and the slab's (stretched) layer is
    left alone. Collective. Returns the particles added on this rank."""
    from scipy.spatial import cKDTree
    spacing = crust_spacing()
    cand = crust_layer_points(spacing, surface_only=True)
    is_crust = np.asarray(uw.function.global_evaluate(crust_var.sym[0], cand)).ravel() >= 0.5
    cand = cand[is_crust]
    xy = np.asarray(swarm_xy(), dtype=float).reshape(-1, 2)
    old = {name: np.array(var.array[:, 0, 0]) for name, (var, _, _) in markers.items()}
    mine = xy[old["crust"] > 0.5]
    if len(mine) and len(cand):
        cand = cand[cKDTree(mine).query(cand)[0] > 0.75 * spacing]
    added = crust_swarm.add_particles_with_coordinates(np.ascontiguousarray(np.asarray(cand).reshape(-1, 2)))
    if added:
        new_xy = np.asarray(swarm_xy(), dtype=float).reshape(-1, 2)[-added:]
        nearest = cKDTree(xy).query(new_xy)[1] if len(xy) else None
        for name, (var, _, _) in markers.items():
            if name == "crust":
                var.array[-added:, 0, 0] = 1.0
            elif name == "ocrust":
                var.array[-added:, 0, 0] = 0.0
            elif name == "oref":                   # the passive reference line only loses particles
                var.array[-added:, 0, 0] = 0.0
            elif nearest is not None:
                var.array[-added:, 0, 0] = old[name][nearest]
    for var, _, _ in markers.values():
        var._update()
    return int(added)


def ridge_crust_window(xy, faults):
    """True where uw_ridge_crust makes melange layer: on the subducting plate, past the edge of its
    ridge's hot patch (uw_top_hot 2: uw_ridge_patch_km from the ridge, which stays uw_ridge_sub_km
    behind uw_theta_trench; the ridge itself without a patch) and more than uw_ridge_crust_stop_km
    (arc) short of the trench as it is now."""
    theta = np.arctan2(xy[:, 1], xy[:, 0])
    over = 1.0 if params.uw_dip < 90 else -1.0
    from_ridge = r_o * (abs(float(model.ridge_sub)) + over * wrap(theta - float(params.uw_theta_trench)))
    theta_t = float(faults[0]["theta"]) if faults else float(params.uw_theta_trench)
    to_trench = -r_o * over * wrap(theta - theta_t)
    patch = float(model.ridge_patch) if int(params.uw_top_hot) == 2 else 0.0
    return (from_ridge > patch) & (to_trench > float(model.ridge_crust_stop))


def ridge_crust(faults):
    """Melange layer on plate made at the ridge (uw_ridge_crust). refill_crust never makes it where
    there was none, so plate that has left the ridge since the start carries none. Here lattice
    points of the dense melange layer (uw_crust_ppc spacing) in the subducting plate's surface layer,
    inside ridge_crust_window, with no melange particle on this rank within 0.75 spacing become
    melange particles, whatever the layer's proxy says there; the oceanic-crust line's surface
    points (uw_ocrust_depth_km, line_spacing()) the same way. Other markers from the nearest
    particle. Collective. Returns the particles added on this rank."""
    from scipy.spatial import cKDTree
    targets = [("crust", crust_layer_points(crust_spacing(), surface_only=True), crust_spacing())]
    if ocrust_on:
        targets.append(("ocrust", line_points(model.ocrust_depth, surface_only=True), line_spacing()))
    total = 0
    for target, cand, spacing in targets:
        cand = cand[ridge_crust_window(cand, faults)]
        xy = np.asarray(swarm_xy(), dtype=float).reshape(-1, 2)
        old = {name: np.array(var.array[:, 0, 0]) for name, (var, _, _) in markers.items()}
        mine = xy[old[target] > 0.5]
        if len(mine) and len(cand):
            cand = cand[cKDTree(mine).query(cand)[0] > 0.75 * spacing]
        added = crust_swarm.add_particles_with_coordinates(np.ascontiguousarray(np.asarray(cand).reshape(-1, 2)))
        if added:
            new_xy = np.asarray(swarm_xy(), dtype=float).reshape(-1, 2)[-added:]
            nearest = cKDTree(xy).query(new_xy)[1] if len(xy) else None
            for name, (var, _, _) in markers.items():
                if name == target:
                    var.array[-added:, 0, 0] = 1.0
                elif name in ("crust", "ocrust"):
                    var.array[-added:, 0, 0] = 0.0
                elif name == "oref":                   # the passive reference line only loses particles
                    var.array[-added:, 0, 0] = 0.0
                elif nearest is not None:
                    var.array[-added:, 0, 0] = old[name][nearest]
        for var, _, _ in markers.values():
            var._update()
        total += int(added)
    return total


def reseed_line_along_fault(fault):
    """uw_line_reseed: line particles where the oceanic-crust line should be by the fault just fitted (the fault moved
    uw_fault_above_ocrust_km to its subducting side), every line_spacing() from the surface's line depth to the cap, where
    no line particle lies within 0.75 spacings. Markers as refill_line. Collective. Returns the particles added on this rank."""
    from scipy.spatial import cKDTree
    sp = line_spacing()
    line, th = line_inside(np.asarray(fault["points"], dtype=float))
    seg = np.linalg.norm(np.diff(line, axis=0), axis=1)
    n_pts = max(int(seg.sum() / sp) + 1, 2)
    res = by_fraction(line, n_pts)
    tang = np.gradient(res, axis=0)
    tang /= np.maximum(np.linalg.norm(tang, axis=1), 1e-30)[:, None]
    nrm = np.c_[-tang[:, 1], tang[:, 0]]
    mid = len(res) // 2
    _, side = segment_side((res[mid] + 1.0e-3 * nrm[mid])[None, :], line)
    if side[0] == overriding_side(line, th):          # the normal must point into the subducting side
        nrm = -nrm
    pts = res + float(model.fault_above_ocrust) * nrm
    depth = r_o - np.hypot(pts[:, 0], pts[:, 1])
    pts = pts[(depth > 0.5 * float(model.ocrust_depth)) & (depth < fault_depth_cap())]
    xy = np.asarray(swarm_xy(), dtype=float).reshape(-1, 2)
    old = {name: np.array(var.array[:, 0, 0]) for name, (var, _, _) in markers.items()}
    mine = xy[old["ocrust"] > 0.5]
    P = np.c_[uw.utilities.gather_data(mine[:, 0], bcast=True), uw.utilities.gather_data(mine[:, 1], bcast=True)]
    cand = pts
    if len(P) and len(pts):
        cand = pts[cKDTree(P).query(pts)[0] > 0.75 * sp]
    cand = onto(cand) if len(cand) else np.zeros((0, 2))
    added = crust_swarm.add_particles_with_coordinates(np.ascontiguousarray(np.asarray(cand).reshape(-1, 2)))
    if added:
        new_xy = np.asarray(swarm_xy(), dtype=float).reshape(-1, 2)[-added:]
        nearest = cKDTree(xy).query(new_xy)[1] if len(xy) else None
        for name, (var, _, _) in markers.items():
            if name == "ocrust":
                var.array[-added:, 0, 0] = 1.0
            elif name == "crust":
                var.array[-added:, 0, 0] = 0.0
            elif name == "oref":                   # the passive reference line only loses particles
                var.array[-added:, 0, 0] = 0.0
            elif nearest is not None:
                var.array[-added:, 0, 0] = old[name][nearest]
    for var, _, _ in markers.values():
        var._update()
    return int(added)


def line_spacing():
    return float(model.crust_line_spacing) or 0.25 * S


def line_points(depth, surface_only=False):
    """The oceanic-crust line of the slab state: ``depth`` under the subducting plate's surface
    from the trench back to its ridge, and, unless ``surface_only``, ``depth`` into the
    subducting side of the slab's top face from the trench to the slab's end, every
    line_spacing()."""
    theta_t, phi = float(params.uw_theta_trench), np.deg2rad(float(params.uw_dip))
    over = 1.0 if params.uw_dip < 90 else -1.0
    d, sp = float(depth), line_spacing()
    rel = -np.arange(0.5 * sp / r_o, abs(float(model.ridge_sub)), sp / r_o)
    th = theta_t + over * rel
    surface = np.c_[(r_o - d) * np.cos(th), (r_o - d) * np.sin(th)]
    if surface_only:
        return onto(surface)
    r_hat = np.array([np.cos(theta_t), np.sin(theta_t)])
    t_hat = np.array([-np.sin(theta_t), np.cos(theta_t)])
    down = np.cos(phi) * t_hat - np.sin(phi) * r_hat
    n_sub = -np.sign(np.cos(phi)) * (np.sin(phi) * t_hat + np.cos(phi) * r_hat)
    sa = np.arange(0.5 * sp, float(model.slab_length), sp)
    face = r_hat * r_o + sa[:, None] * down + d * n_sub
    face = face[np.hypot(face[:, 0], face[:, 1]) < r_o - d]   # below the surface part, which already covers the trench
    return onto(np.vstack([surface, face]))


def refill_line(faults, target, line_d):
    """Fill the gaps of a particle line: the line of marker ``target`` (the oceanic-crust line,
    "ocrust"), ``line_d`` deep, which stretches over the ridge and down the slab, and bunches
    harmlessly at the trench: bunching along a line does not move it. The
    line's particles are gathered to every rank and chained from the incoming plate's ridge end
    (the surface particle farthest from the trench on the subducting side): each step goes to the
    nearest unvisited particle within 0.05, so the chain stops at a gap wider than that. Where
    two neighbours on the chain are more than 1.5 spacings apart, evenly spaced points are put
    between them, down to the depth cap plus 0.05; every rank passes the same points and keeps
    its own (add_particles_with_coordinates). Other markers from the nearest particle; a
    new particle is that line's, not the melange layer's. Collective. Returns the particles added on
    this rank."""
    from scipy.spatial import cKDTree
    sp = line_spacing()
    line_d = float(line_d)
    xy = np.asarray(swarm_xy(), dtype=float).reshape(-1, 2)
    old = {name: np.array(var.array[:, 0, 0]) for name, (var, _, _) in markers.items()}
    mine = xy[old[target] > 0.5]
    P = np.c_[uw.utilities.gather_data(mine[:, 0], bcast=True), uw.utilities.gather_data(mine[:, 1], bcast=True)]
    cand = np.zeros((0, 2))
    if len(P) > 2:
        depth = r_o - np.hypot(P[:, 0], P[:, 1])
        theta = np.arctan2(P[:, 1], P[:, 0])
        theta_t = float(faults[0]["theta"]) if faults else float(params.uw_theta_trench)
        over = 1.0 if params.uw_dip < 90 else -1.0
        rel = over * wrap(theta - theta_t)
        shallow = np.flatnonzero(depth < 2.0 * line_d)
        start = int(shallow[np.argmin(rel[shallow])]) if len(shallow) else int(np.argmin(rel))
        tree = cKDTree(P)
        seen = np.zeros(len(P), dtype=bool)
        chain, cur = [start], start
        seen[start] = True
        limit = fault_depth_cap() + 0.05
        while True:
            dist, idx = tree.query(P[cur], k=min(16, len(P)), distance_upper_bound=0.05)
            nxt = [int(j) for dd, j in zip(np.atleast_1d(dist), np.atleast_1d(idx))
                   if np.isfinite(dd) and j < len(P) and not seen[j]]
            if not nxt:
                break
            cur = nxt[0]
            seen[cur] = True
            chain.append(cur)
            if depth[cur] > limit:
                break
        C = P[chain]
        gaps = np.linalg.norm(np.diff(C, axis=0), axis=1)
        fill = []
        for a, b, g in zip(C[:-1], C[1:], gaps):
            if g > 1.5 * sp:
                n = int(np.floor(g / sp))
                fill.append(a + np.outer(np.arange(1, n) / n, b - a))
        if fill:
            cand = onto(np.vstack(fill))
    added = crust_swarm.add_particles_with_coordinates(np.ascontiguousarray(np.asarray(cand).reshape(-1, 2)))
    if added:
        new_xy = np.asarray(swarm_xy(), dtype=float).reshape(-1, 2)[-added:]
        nearest = cKDTree(xy).query(new_xy)[1] if len(xy) else None
        for name, (var, _, _) in markers.items():
            if name == target:
                var.array[-added:, 0, 0] = 1.0
            elif name in ("crust", "ocrust"):
                var.array[-added:, 0, 0] = 0.0
            elif name == "oref":                   # the passive reference line only loses particles
                var.array[-added:, 0, 0] = 0.0
            elif nearest is not None:
                var.array[-added:, 0, 0] = old[name][nearest]
    for var, _, _ in markers.values():
        var._update()
    return int(added)


# The particles are moved with the faulted mesh's own velocity (the solver's, with the jump across the split), not the
# base mesh's, which carries the slip as a band a cell wide, so particles at the fault drift across it into the
# hanging wall (Louis, 2026-11-10: "we advect with the proper (split) velocity")
def advect_split(faulted_mesh, dt):
    """Move the particles one step with the faulted mesh's velocity: the RK2 midpoint step of
    Swarm.advection (global evaluations, so a particle anywhere is sampled on the rank owning
    its point of the faulted mesh, which is partitioned unlike the base), with positions kept in
    the annulus. Swarm.advection itself cannot take the faulted mesh's velocity: its time-step
    estimate evaluates the velocity locally on the swarm's (base) partition. A point in a band
    cell takes the velocity of its own side of the split. Collective."""
    x0 = np.array(crust_swarm._particle_coordinates.data, dtype=float).reshape(-1, 2)
    v1 = np.asarray(uw.function.global_evaluate(faulted_mesh.v.sym, onto(x0))).reshape(-1, 2)
    xm = onto(x0 + 0.5 * dt * v1)
    v2 = np.asarray(uw.function.global_evaluate(faulted_mesh.v.sym, xm)).reshape(-1, 2)
    crust_swarm._particle_coordinates.data[...] = onto(x0 + dt * v2)
    crust_swarm.migrate(delete_lost_points=True)


def seed_swarm():
    """Fresh particles over the base mesh with the slab state's markers; with uw_crust_ppc the
    melange layer gets its own denser lattice on top of the swarm's fill."""
    crust_swarm.populate(fill_param=int(params.uw_crust_fill))
    if crust_on and params.uw_crust_ppc > 0:
        crust_swarm.add_particles_with_coordinates(np.ascontiguousarray(crust_layer_points(crust_spacing())))
    n_oc = (crust_swarm.add_particles_with_coordinates(np.ascontiguousarray(line_points(model.ocrust_depth)))
            if ocrust_on else 0)
    for name, (var, _, geometry) in markers.items():
        var.array[:, 0, 0] = geometry(swarm_xy())
        if name in ("ocrust", "oref") and n_oc:
            var.array[-n_oc:, 0, 0] = 1.0
        var._update()


def reset_melange(faults):
    """uw_reset_melange, on a restart: the melange the run has gathered is cleared and laid again as the run started
    it, against the restored fault. Kept: the melange particles on the incoming plate's surface (on the subducting
    side of the fault's top, shallower than 1.5 layer thicknesses). Cleared: all other melange (the wedge at the
    trench and the sheet left on the fault's hanging-wall side, which the split carries no further). Laid: a layer
    uw_crust_thick_km thick on the hanging-wall side of the fault's line inside the mantle, from the surface to the
    fault's end, the line its base, as the fit places it (the base of the layer, -uw_spline_side base): the particles
    there are marked melange, and lattice points at the uw_crust_ppc spacing are added where none lies within 0.75
    spacing. The first fit after the restart then follows a layer whose base is the restored fault, so the fault
    keeps its place rather than being refused. Collective. Returns this rank's (cleared, kept, laid, added)."""
    from scipy.spatial import cKDTree
    line, th = line_inside(np.asarray(faults[0]["points"], dtype=float))
    sgn = overriding_side(line, th)
    over = 1.0 if params.uw_dip < 90 else -1.0
    var = markers["crust"][0]
    xy = np.asarray(swarm_xy(), dtype=float).reshape(-1, 2)
    was = np.asarray(var.array[:, 0, 0]) > 0.5
    dist, side = segment_side(xy, line)
    depth = r_o - np.hypot(xy[:, 0], xy[:, 1])
    incoming = (over * wrap(np.arctan2(xy[:, 1], xy[:, 0]) - th) < 0) & (depth < 1.5 * crust_thick)
    layer = (dist < crust_thick) & (side == sgn)
    keep = was & incoming
    var.array[:, 0, 0] = (keep | layer).astype(float)
    # the dense lattice along the line: arc length s, offset n into the hanging wall
    spacing = crust_spacing()
    seg = np.diff(line, axis=0)
    s_cum = np.r_[0.0, np.cumsum(np.linalg.norm(seg, axis=1))]
    s = np.arange(0.5 * spacing, s_cum[-1], spacing)
    j = np.clip(np.searchsorted(s_cum, s) - 1, 0, len(seg) - 1)
    t = seg[j] / np.linalg.norm(seg[j], axis=1)[:, None]
    base = line[j] + (s - s_cum[j])[:, None] * t
    normal = sgn * np.c_[-t[:, 1], t[:, 0]]       # segment_side's +1 side is the left of the segment's direction
    n = np.arange(0.5 * spacing, crust_thick, spacing)
    cand = (base[:, None, :] + n[None, :, None] * normal[:, None, :]).reshape(-1, 2)
    cand = cand[np.hypot(cand[:, 0], cand[:, 1]) < r_o]
    old = {name: np.array(v.array[:, 0, 0]) for name, (v, _, _) in markers.items()}
    mine = xy[old["crust"] > 0.5]
    if len(mine) and len(cand):
        cand = cand[cKDTree(mine).query(cand)[0] > 0.75 * spacing]
    added = crust_swarm.add_particles_with_coordinates(np.ascontiguousarray(np.asarray(cand).reshape(-1, 2)))
    if added:
        new_xy = np.asarray(swarm_xy(), dtype=float).reshape(-1, 2)[-added:]
        nearest = cKDTree(xy).query(new_xy)[1] if len(xy) else None
        for name, (v, _, _) in markers.items():
            if name == "crust":
                v.array[-added:, 0, 0] = 1.0
            elif name == "ocrust":
                v.array[-added:, 0, 0] = 0.0
            elif name == "oref":                   # the passive reference line only loses particles
                v.array[-added:, 0, 0] = 0.0
            elif nearest is not None:
                v.array[-added:, 0, 0] = old[name][nearest]
    for v, _, _ in markers.values():
        v._update()
    return int((was & ~keep & ~layer).sum()), int(keep.sum()), int((layer & ~keep).sum()), int(added)


def restore_swarm(path, index):
    """The particles of checkpoint ``index`` in ``path``; a checkpoint without particles
    (an older run) gets fresh ones, and a marker the checkpoint lacks is seeded from the
    slab state's geometry on the saved particles."""
    if not os.path.exists(os.path.join(path, f"annulus.crust_swarm.{index:05d}.h5")):
        seed_swarm()
        return
    crust_swarm.read_timestep("annulus", "crust_swarm", index, outputPath=path)
    for name, (var, _, geometry) in markers.items():
        if os.path.exists(os.path.join(path, f"annulus.crust_swarm.{name}.{index:05d}.h5")):
            var.read_timestep("annulus", "crust_swarm", name, index, outputPath=path)
        else:
            var.array[:, 0, 0] = geometry(swarm_xy())
        var._update()


def mmpde_move(rebin=True):
    """One move of the base (uw_mmpde_*, H2's hook): its nodes follow |grad T|. The library remaps every field on
    the base and the advection histories; ``rebin`` re-bins the melange particles into the moved cells and refreshes
    their proxies (a particle keeps its place, its cell has moved). Returns the move's record."""
    wall_move = time.perf_counter()
    h_before = float(base.get_min_radius())
    density = uw.meshing.metric_density_from_gradient(
        base, T_b, refinement=float(params.uw_mmpde_ratio), coarsening="auto", metric_choice="front-following",
        name="mmpde")
    uw.meshing.smooth_mesh_interior(
        base, metric=density, method="mmpde", skip_threshold=None, boundary_slip="ring",
        method_kwargs=dict(step_frac=0.2, accel="cg", momentum=0.0), verbose=False)
    if rebin and swarm_on:
        crust_swarm.migrate()
        for var, _, _ in markers.values():
            var._update()
    local = np.asarray(T_b.array).ravel()
    move = {"wall": round(time.perf_counter() - wall_move, 2), "min_radius_before": h_before,
            "min_radius": float(base.get_min_radius()),
            # the remap's overshoot, if any: T outside [0, 1] after the move
            "T_range": [float(uw.utilities.gather_data(local.min() if local.size else np.inf, bcast=True).min()),
                        float(uw.utilities.gather_data(local.max() if local.size else -np.inf, bcast=True).max())]}
    uw.pprint(f"  mmpde: base moved in {move['wall']:.1f} s, min cell radius {h_before:.5f} -> "
              f"{move['min_radius']:.5f}, T [{move['T_range'][0]:.4f}, {move['T_range'][1]:.4f}]")
    return move


def base_spacing_on_fault_line():
    """The base's node spacing along the slab state's fault line (from the trench down-dip to the depth cap): the
    median, over the T nodes within a band width of the line, of the mean distance to a node's six nearest
    neighbours on its rank (H2's measure for uw_mmpde_spacing)."""
    from scipy.spatial import cKDTree
    theta_t, phi = float(params.uw_theta_trench), np.deg2rad(float(params.uw_dip))
    r_hat = np.array([np.cos(theta_t), np.sin(theta_t)])
    t_hat = np.array([-np.sin(theta_t), np.cos(theta_t)])
    down = np.cos(phi) * t_hat - np.sin(phi) * r_hat
    line = np.array([r_o * r_hat, r_o * r_hat + fault_depth_cap() / max(np.sin(phi), 0.1) * down])
    xy = np.asarray(model_xy(T_b), dtype=float)
    near = polyline_distance(xy, line) < W
    mean6 = cKDTree(xy).query(xy[near], k=7)[0][:, 1:].mean(axis=1) if near.any() else np.empty(0)
    return float(np.median(uw.utilities.gather_data(mean6, bcast=True)))


S_NOMINAL = None               # with uw_mmpde_spacing: the rung spacing before it was scaled to the moved base
if params.uw_restart < 0:      # the slab state; a restart reads its checkpoint
    T_b.array[:, 0, 0] = slab_temperature(model_xy(T_b))
    follow = int(params.uw_mmpde_spacing) > 0 and int(params.uw_mmpde_init) > 0
    h_unmoved = base_spacing_on_fault_line() if follow else None
    for _ in range(int(params.uw_mmpde_init)):
        mmpde_move(rebin=False)                     # the particles are seeded below, on the moved base
        T_b.array[:, 0, 0] = slab_temperature(model_xy(T_b))
    if follow:
        h_moved = base_spacing_on_fault_line()
        S_NOMINAL, S = S, S * min(1.0, h_moved / h_unmoved)
        W = 2.0 * S
        uw.pprint(f"  mmpde: the base's node spacing on the fault line {h_unmoved:.5f} -> {h_moved:.5f}; rung spacing "
                  f"{S_NOMINAL * MODEL_UNIT['km']:.4g} -> {S * MODEL_UNIT['km']:.4g} km")
    V_b.array[:, 0, :] = 0.0
    if swarm_on:
        seed_swarm()
    state = {"t": 0.0, "step": -1}
    faults = []
    next_id = 0
else:
    with open(os.path.join(out, f"state_{params.uw_restart:05d}.json")) as f:
        state = json.load(f)
    missing = [name for name in state.get("checkpoint_files", []) if not os.path.exists(os.path.join(out, name))]
    if missing:
        raise FileNotFoundError(f"checkpoint {params.uw_restart} in {out} lists files that are missing: {missing}")
    _saved = state.get("params") or {}
    _changed = [key for key in MESH_KEYS if float(_saved.get(key, 0.0) or 0.0) != float(getattr(params, key) or 0.0)]
    if _changed:
        # a different base mesh from the checkpoint's: the fields below are read by nearest position. The base
        # mesh's own file is written once per directory, so the checkpoint's would be paired with this run's fields
        if os.path.exists(os.path.join(out, "annulus.mesh.00000.h5")):
            raise ValueError(f"restart {params.uw_restart}: {', '.join(_changed)} differ from the checkpoint's, and "
                             f"{out} holds the checkpoint's base mesh file (annulus.mesh.00000.h5). Restart in a "
                             f"new directory holding copies of the checkpoint's files (state, records, step files)")
        uw.pprint(f"restart: the base mesh differs from the checkpoint's ({', '.join(_changed)}): T, V and plastic "
                  f"strain are read by nearest position")
    # the base is built unmoved: a moving base's checkpoint puts its vertices back where they were, so its fields
    # read back at their own positions
    restored = (MOVING and state.get("base_nodes") and os.path.exists(os.path.join(out, state["base_nodes"]))
                and restore_base_nodes(state["base_nodes"]) <= 1.0e-9)
    if restored:
        uw.pprint(f"restart: the base moved to the checkpoint's vertex positions ({state['base_nodes']})")
    for var in (T_b, V_b, gamma_b):
        var.read_timestep("annulus", var.name, params.uw_restart, outputPath=out)
    if int(params.uw_reset_strain):
        gamma_b.array[:, 0, 0] = 0.0                # a reset strength profile (uw_reset_strain)
        uw.pprint("restart: plastic strain set to zero (uw_reset_strain)")
    if DMG_SWARM:
        if os.path.exists(os.path.join(out, f"annulus.damage_swarm.{params.uw_restart:05d}.h5")):
            dmg_swarm.read_timestep("annulus", "damage_swarm", params.uw_restart, outputPath=out)
            # the variable's file: annulus.damage_swarm.<name>.<step>.h5, its name "damage" (mode 1) or "damage_f<n>"
            # (mode 2, the faulted mesh it was on)
            _dvf = sorted(glob.glob(os.path.join(out, f"annulus.damage_swarm.damage*.{params.uw_restart:05d}.h5")))
            dmg_var.read_timestep("annulus", "damage_swarm", os.path.basename(_dvf[0]).split(".")[2],
                                  params.uw_restart, outputPath=out)
            uw.pprint("restart: the damage swarm read back")
        else:                                       # a checkpoint of the mesh field: particles where it is damaged
            nodes = np.asarray(model_xy(gamma_b), dtype=float).reshape(-1, 2)
            dv = np.asarray(gamma_b.array[:, 0, 0], dtype=float)
            sel = dv > float(params.uw_damage_eps)
            n0 = dmg_swarm.add_particles_with_coordinates(np.ascontiguousarray(nodes[sel].reshape(-1, 2)))   # every rank
            v0 = _eval_at(gamma_b.sym[0], dmg_xy()[-n0:] if n0 else np.zeros((0, 2))).ravel()   # every rank
            if n0:
                dmg_var.array[-n0:, 0, 0] = v0
            uw.pprint("restart: the damage swarm seeded from the checkpoint's damage field")
    if MOVING and not restored:
        # a checkpoint without its vertex positions (H2's driver), or a base built differently from its: adapt the
        # base to the checkpoint's T as at the start (uw_mmpde_init moves, at least one), reading the fields again
        # after each move, so the last read lands on nodes close to the checkpoint's own (H2, 6657044: steps after a
        # restart within 0.5 % in slip of the first leg's at step 100; at step 5 of runs/wb_mmpde/grade, vrms 8 % off)
        n_moves = max(1, int(params.uw_mmpde_init))
        for _ in range(n_moves):
            mmpde_move(rebin=False)                 # the particles are restored below, on the moved base
            for var in (T_b, V_b, gamma_b):
                var.read_timestep("annulus", var.name, params.uw_restart, outputPath=out)
        uw.pprint(f"restart: the base adapted to the checkpoint's T in {n_moves} move(s)")
    if int(params.uw_mmpde_spacing) > 0 and state.get("rung_spacing"):
        # the rung spacing the run set at its start from its moved base (S follows no option a restart could repeat)
        S_NOMINAL, S = S, float(state["rung_spacing"])
        W = 2.0 * S
        uw.pprint(f"restart: rung spacing {S * MODEL_UNIT['km']:.4g} km, the checkpoint's (uw_mmpde_spacing)")
    elif int(params.uw_mmpde_spacing) > 0:
        raise ValueError(f"restart {params.uw_restart} with -uw_mmpde_spacing 1: the checkpoint does not record the "
                         f"rung spacing its run set (written from this driver on); restart with -uw_mmpde_spacing 0 -uw_spacing <S>")
    if swarm_on:
        restore_swarm(out, params.uw_restart)
    with open(os.path.join(out, "records.json")) as f:
        records = [r for r in json.load(f) if r["step"] <= params.uw_restart]
    faults, next_id = state["faults"], int(state["next_id"])
    if int(params.uw_reset_melange):
        if not (swarm_on and crust_on and faults):
            raise ValueError("-uw_reset_melange 1 needs the melange layer's particles and a fault in the checkpoint")
        counts = [int(uw.utilities.gather_data(c, bcast=True).sum()) for c in reset_melange(faults)]
        uw.pprint(f"restart: melange reset (uw_reset_melange): {counts[0]} particles cleared, {counts[1]} kept on the "
                  f"incoming plate, a fresh layer on the fault's hanging-wall side of {counts[2]} particles marked "
                  f"and {counts[3]} added")
t, step = float(state["t"]), int(state["step"]) + 1
# no ridge seam is imposed: the state keeps the two fields its readers know
theta_0, ridges = float(faults[0]["theta"] if faults else params.uw_theta_trench), []


def restored_decisions(state, records, faults):
    """What steers the fault decisions, as the checkpoint at ``state`` left it: the loop
    counter of the next step (the detection cadence, uw_detect_start and the clearing of
    the refused set run on it), the rebuild count, the refused formation trenches, each
    fault's damage at the last detection, and the faults the mesh was built with (not yet
    the current ones when a fault has moved less than a rebuild; needs_rebuild compares
    against them). A checkpoint from before these were saved: the cadence from the last
    detection in the records (a detection step records its damage), the rebuild count
    and the damage from the records, nothing refused, the mesh built at the faults."""
    saved = state.get("decisions")
    if saved is not None:
        return (int(saved["k"]), int(saved["n_built"]), {n: float(v) for n, v in saved["refused"].items()},
                dict(saved["last_damage"]), saved["built"])
    detections = [r for r in records if r.get("damage")]
    k0 = 0
    if detections:
        k0 = int(params.uw_detect_start) + (int(state["step"]) + 1 - int(detections[-1]["step"])) \
            % int(params.uw_detect_every)
    n_built = int(records[-1].get("n_built", 1)) if records else 1
    return k0, n_built, {}, dict(detections[-1]["damage"]) if detections else {}, faults


k0 = 0                         # the loop counter of the first step
n_built = 1
refused = {}                   # with uw_placement_refused keep: the trench of each fault the placement refused
last_damage = {}               # how far each fault's polyline moved at the last detection (the records' "damage")
built = faults
if params.uw_restart >= 0:
    k0, n_built, refused, last_damage, built = restored_decisions(state, records, faults)
    # the restart rule (2026-11-02): a fitted fault's stored polyline is at the rung spacing of the run that wrote
    # it, and every build places its ladder on those points, so a restart at a different -uw_spacing re-samples them
    # at this run's S before the first build (otherwise the old rungs last until the next re-fit). An unchanged S
    # leaves them alone, so restarts of existing runs stay bit-identical. -uw_resample_restored force|never: tests.
    S_saved = (float(state["rung_spacing"]) if state.get("rung_spacing")
               else effective_spacing(state.get("params") or {}) if (state.get("params") or {}) else S)
    mode = str(params.uw_resample_restored)
    if mode == "force" or (mode == "auto" and abs(S_saved - S) > 1e-9 * S):
        n_resampled = 0
        for f in [*faults, *(built if built is not faults else [])]:
            if "points" in f:
                f["points"] = resample_polyline(np.asarray(f["points"], dtype=float), S,
                                                1).tolist()
                n_resampled += 1
        uw.pprint(f"restart: {n_resampled} fitted fault polyline(s) re-sampled from the checkpoint's S {S_saved:g} "
                  f"to this run's S {S:g} ({mode})")
faulted = FaultedMesh(built, "f0")
if DMG_MODE == 2:              # the damage swarm goes onto the first faulted mesh (a restart's particles with it)
    _dc = dmg_carry(faulted.dmg_swarm, faulted.dmg_var)
    dmg_swarm, dmg_var = faulted.dmg_swarm, faulted.dmg_var
    uw.pprint(f"DAMAGE SWARM: {_dc[0]} of {_dc[1]} particles carried onto the first faulted mesh, summed damage "
              f"{_dc[2]:.6g} -> {_dc[3]:.6g}")
restart_transfer = "none"
if params.uw_restart >= 0 and "solver_checkpoint" in state:
    # the first solve starts from the checkpointed solution on the faulted mesh: on the
    # same mesh (the built set rebuilt) it is the solution an uninterrupted run would
    # start from, so the step is an ordinary warm step (Newton at once)
    worst = read_solver_fields(faulted, state["solver_checkpoint"])
    same = worst < 1.0e-3 * S
    restart_transfer = "checkpoint" if same else "checkpoint_nearest"
    faulted.stokes.newton_switch_rtol = params.uw_warm_newton_switch if same else params.uw_rebuild_newton_switch
    uw.pprint(f"restart: V, P from the faulted-mesh checkpoint ({'same mesh' if same else 'nearest DOF'}, "
              f"largest match distance {worst:.2e})")
elif params.uw_restart >= 0:
    # an older checkpoint: start from the base velocity (continuous across the faults, no
    # pressure), not from rest: measured from 3580 at np 16, 17 iterations against 33
    faulted.warm_start(V_b)
    restart_transfer = "base_V"
_ra, _tau0, _tau1, _H = model.ra, model.tau0, model.tau1, model.heating
uw.pprint(f"annulus r_o {r_o:.4f} r_i {r_i:.4f}, Ra {_ra:.4g}, tau1/Ra "
          f"{_tau1 / _ra:.3g}, tau0 {_tau0:.4g}, H {_H:.4g}, "
          f"asthenosphere {params.uw_asth:g} in {model.asth_top:g}-{model.asth_bottom:g}; "
          + (f"viscosity arrhenius, E {ARRHENIUS[0]:.4g}, T0 {ARRHENIUS[1]:g}, the fk viscosity "
             f"{float(model.deta) ** (1 - ARRHENIUS[2]):.4g} at T {ARRHENIUS[2]:g}, cap {ARRHENIUS[3]:g}; ")
          + f"{len(faults)} fault(s); "
          + (f"melange layer x{params.uw_crust_weak:g}, {crust_thick:.4f} thick, to depth {model.crust_depth:g}; "
             if crust_on else "")
          + (f"melange layer made on new plate to {model.ridge_crust_stop:g} short of the trench; " if RIDGE_CRUST else "")
          + (f"compositional overriding plate {model.over_comp_thick:g} thick from {model.over_gap:g} "
             f"behind the trench, dT {model.over_dT:g}, eta x{params.uw_over_eta:g}; " if over_on else "")
          + (f"{int(uw.utilities.gather_data(crust_swarm.local_size, bcast=True).sum())} particles; "
             if swarm_on else "")
          + f"from t {t:.4f}; output {out}")


def git_head(path):
    """The commit checked out at ``path`` (a clone or a worktree), read from the files: the
    image has no git. None if it cannot be read."""
    try:
        d = os.path.abspath(path)
        while not os.path.exists(os.path.join(d, ".git")):
            if os.path.dirname(d) == d:
                return None
            d = os.path.dirname(d)
        gitdir = os.path.join(d, ".git")
        if os.path.isfile(gitdir):                      # a worktree: "gitdir: <path>"
            gitdir = open(gitdir).read().split(":", 1)[1].strip()
        head = open(os.path.join(gitdir, "HEAD")).read().strip()
        if not head.startswith("ref:"):
            return head
        ref = head.split(None, 1)[1]
        common = gitdir
        if os.path.exists(os.path.join(gitdir, "commondir")):
            common = os.path.normpath(os.path.join(gitdir, open(os.path.join(gitdir, "commondir")).read().strip()))
        for g in (gitdir, common):
            if os.path.exists(os.path.join(g, ref)):
                return open(os.path.join(g, ref)).read().strip()
        for line in open(os.path.join(common, "packed-refs")):
            if line.strip().endswith(" " + ref):
                return line.split()[0]
    except (OSError, IndexError):
        pass
    return None


CHOICE_KNOBS = ["uw_tol", "uw_pres_rtol", "uw_pres_rtol_cold", "uw_newton_switch", "uw_warm_newton_switch",
                "uw_rebuild_newton_switch", "uw_picard", "uw_retry_keep", "uw_spline_side", "uw_fault_follow",
                "uw_fault_above_ocrust_km", "uw_fit_line_only", "uw_yield_zone_to_surface", "uw_levelset", "uw_levelset_init", "uw_levelset_fault_top_km", "uw_levelset_build", "uw_levelset_build_smooth_km", "uw_levelset_band_km", "uw_levelset_from_km", "uw_levelset_reinit_every", "uw_levelset_grid_km", "uw_levelset_smooth_km", "uw_fault_top", "uw_fault_link_km", "uw_fault_jump_rungs", "uw_fault_jump_after_myr", "uw_fit_gap_km", "uw_line_reseed", "uw_split_min_dip_deg", "uw_warm_shift", "uw_check_fit_km", "uw_check_slab_km", "uw_check_top_km", "uw_check_slip_ratio", "uw_check_stop_steps", "uw_fit_fail_stop", "uw_bridge_kind", "uw_split_from_leaving", "uw_bridge_to_surface", "uw_bridge_weak", "uw_bridge_km",
                "uw_spline_length_km",
                "uw_spline_end", "uw_spline_end_frac", "uw_fault_depth_min_km", "uw_yield_zone_side",
                "uw_yield_zone_km", "uw_yield_zone_depth_km", "uw_yield_damage", "uw_slip_damage_km",
                "uw_slip_damage_sigma_km", "uw_asth_T_c", "uw_zone_tau0_mpa",
                "uw_zone_tau1_mpa_km", "uw_reset_strain", "uw_reset_melange",
                "uw_fault_precedence", "uw_fault_seams", "uw_split_inset", "uw_split_inset_along", "uw_eta_w",
                "uw_resample_restored", "uw_wall_normal", "uw_wall_check", "uw_crust_ppc", "uw_ocrust_depth_km",
                "uw_crust_refill_every", "uw_ridge_crust", "uw_ridge_crust_stop_km", "uw_crust_line_spacing_km",
                "uw_rebuild_cells", "uw_spacing", "uw_dt_mult", "uw_courant", "uw_dt_max_myr", "uw_ckpt_every",
                "uw_placement_refused", "uw_yield_softness", "uw_T_base_c", "uw_T_potential_c", "uw_eta_ref_pas",
                "uw_activation_kj_mol", "uw_eta_max_pas", "uw_cell", "uw_cell_outer", "uw_cell_inner",
                "uw_refinement", "uw_focus_cell_km", "uw_focus_arc_km", "uw_focus_centre_km", "uw_focus_depth_km",
                "uw_focus_growth", "uw_grade_cell_km", "uw_grade_band_km", "uw_grade_growth", "uw_grade_largest_km",
                "uw_grade_slab_km", "uw_grade_slab_arc_km", "uw_grade_slab_depth_km", "uw_mmpde_every", "uw_mmpde_init",
                "uw_mmpde_ratio", "uw_mmpde_start", "uw_mmpde_spacing"]


def write_choices(explicit, effective, info):
    """Append this start's choices block to <out>/README.md: each knob the results depend on, its value, and
    whether the launch line set it or the default was taken (Louis's rule, 2026-11-01). Rank 0 only."""
    rows = [f"| {k} | {getattr(params, k)} | {'set' if k in explicit else 'default'} |"
            for k in CHOICE_KNOBS if hasattr(params, k)]
    eff = [f"| {k} | {v} | derived / hard-coded |" for k, v in effective.items()]
    block = "\n".join([
        "", f"## Choices ({info['started']}, driver {info['driver_commit']}, underworld3 {info['uw3_commit']}, "
            f"np {info['mpi_ranks']}, restart from {info['restart_from']})",
        "", "Each value's status and evidence: see zg95_lid_regimes/DECISIONS.md (the drivers are not part of "
            "underworld3, so their decisions are recorded there). A run that changes a decision says so here.",
        "", "| knob | value | set on the launch line or default |", "|---|---|---|", *rows, *eff, ""])
    with open(os.path.join(out, "README.md"), "a") as f:
        f.write(block + "\n")


def write_run_info():
    """Where and with what this run (or restart) ran, appended to <out>/run_info.json."""
    import datetime
    import socket
    from mpi4py import MPI
    from petsc4py import PETSc
    ranks_per_node = MPI.COMM_WORLD.Split_type(MPI.COMM_TYPE_SHARED).Get_size()
    if uw.mpi.rank != 0:
        return
    uw3_commit, uw3_branch = os.environ.get("UW3_COMMIT"), os.environ.get("UW3_BRANCH")
    stamp = os.path.join(os.path.dirname(uw.__file__), "_build_commit.txt")
    if uw3_commit is None and os.path.exists(stamp):
        words = open(stamp).read().split()
        uw3_commit = words[0] if words else None
        uw3_branch = uw3_branch or (words[1] if len(words) > 1 else None)
    info = {"started": datetime.datetime.now().astimezone().isoformat(timespec="seconds"),
            "host": socket.gethostname(), "nodes": os.environ.get("SLURM_JOB_NODELIST"),
            "mpi_ranks": uw.mpi.size, "ranks_per_node": ranks_per_node,
            "omp_threads": os.environ.get("OMP_NUM_THREADS"),
            "container": os.environ.get("APPTAINER_CONTAINER") or os.environ.get("SINGULARITY_CONTAINER"),
            "uw3_path": uw.__file__, "uw3_commit": uw3_commit, "uw3_branch": uw3_branch,
            "driver_commit": os.environ.get("DRIVER_COMMIT") or git_head(os.path.dirname(os.path.abspath(__file__))),
            "petsc": ".".join(str(v) for v in PETSc.Sys.getVersion()), "argv": sys.argv,
            "params": params.to_dict(), "model": MODEL, "model_unit": MODEL_UNIT,
            "restart_from": int(params.uw_restart) if params.uw_restart >= 0 else None,
            "slurm_job": os.environ.get("SLURM_JOB_ID")}
    # the choices this run depends on: which knobs the launch line set (the rest are defaults taken), and the
    # effective values the library derives or the driver hard-codes (Louis, 2026-11-01: every such choice is stated)
    explicit = sorted({a.lstrip("-") for a in sys.argv[1:] if a.startswith("-uw_")})
    pres = float(params.uw_pres_rtol) if float(params.uw_pres_rtol) > 0 else 0.1 * float(params.uw_tol)
    effective = {"pressure_rtol": pres, "pressure_rtol_source": "uw_pres_rtol" if float(params.uw_pres_rtol) > 0
                 else "library default 0.1 x uw_tol",
                 "pressure_rtol_warm": PRES_RTOL_WARM, "pressure_rtol_cold": PRES_RTOL_COLD,
                 "pressure_rtol_rule": "cold solves (the first solve and any cold retry) take the cold rtol, warm "
                                       "solves the warm; an unconverged cold first solve stops a fresh run",
                 "velocity_rtol_rotated": 0.033 * float(params.uw_tol), "consistent_jacobian": "continuation",
                 "rayleigh_number": model.ra, "viscosity_unit_and_floor_pas": MODEL_UNIT["pas"],
                 "base_mesh": BASE_MESH, "base_cells": BASE_CELLS,
                 "rung_spacing": S, "rung_spacing_source": ("uw_spacing" if float(params.uw_spacing) > 0
                 else "the focused box's cell (uw_focus_cell_km)" if FOCUS > 0
                 else "the graded base's cell (uw_grade_cell_km)" if GRADE > 0
                 else "one base cell at the surface (cell / 2**uw_refinement)")
                 + (f", x {S / S_NOMINAL:.4g} for the moved base (uw_mmpde_spacing)" if S_NOMINAL else ""),
                 "mmpde": ({"every": int(params.uw_mmpde_every), "init": int(params.uw_mmpde_init),
                            "start": int(params.uw_mmpde_start), "ratio": float(params.uw_mmpde_ratio),
                            "metric": "metric_density_from_gradient(T, front-following, coarsening auto)",
                            "mover": "smooth_mesh_interior(mmpde, boundary_slip ring, step_frac 0.2, accel cg, "
                                     "momentum 0, skip_threshold None)",
                            "restart": "the unmoved base adapted to the checkpoint's T, fields read after each move"}
                           if MOVING else None),
                 "rebuild_threshold": REBUILD,
                 "rebuild_threshold_source": f"uw_rebuild_cells {float(params.uw_rebuild_cells):g} x base cell {H_F:g} "
                                             "(a distance, independent of S)",
                 "fault_seams": str(params.uw_fault_seams),
                 "fault_mesher": "ladder" if params.uw_fault_seams == "gather" else "network",
                 "fault_partition": FAULT_PARTITION, "wall_normal": str(params.uw_wall_normal),
                 "placement_attempts": "margin_rings 1/1/2/1, clearance 0.7, width x1/x1.25/x1/x1.5"}
    info.update({"explicit": explicit, "effective": effective})
    write_choices(explicit, effective, info)
    path = os.path.join(out, "run_info.json")
    runs = []
    if os.path.exists(path):
        try:
            runs = json.load(open(path))
        except ValueError:
            pass
    with open(path, "w") as f:
        json.dump(runs + [info], f, indent=1, default=str)


write_run_info()


def needs_rebuild(faults, built):
    if [f["name"] for f in faults] != [f["name"] for f in built]:
        return True
    for f, g in zip(faults, built):
        if polyline_gap(f["points"], g["points"]) > REBUILD:     # its polyline moved by more than the threshold
            return True
    return False


# ----------------------------------------------------------------------------- time loop
if str(params.uw_placement_refused) not in ("stop", "keep"):
    raise ValueError(f"-uw_placement_refused {params.uw_placement_refused}: stop or keep")
stopped = None                              # why the run ended early (uw_placement_refused stop)
flagged_run = 0                             # fault-check flags in a row (uw_check_stop_steps)
fit_fails = 0                               # failed fits in a row (uw_fit_fail_stop)
last_ckpt = int(params.uw_restart)          # the last step with a checkpoint on disk (-1: none)
base_moved = False                          # the base has moved since the faulted mesh was built (uw_mmpde_every)
for k in range(k0, k0 + params.uw_steps):
    wall = time.perf_counter()
    events = []
    damage = last_damage
    # for the solver record: what kind of solve this step is, and the phases' wall times
    kind = ("restart_first" if params.uw_restart >= 0 else "init_first") if k == k0 else "ordinary"
    faults_before = list(faulted.names)
    mesh_rec = faulted.mesh_record if k == k0 else None
    t_build = t_warm = 0.0
    moved_only = base_moved and not needs_rebuild(faults, faulted.faults)
    if base_moved or needs_rebuild(faults, faulted.faults):
        asked = [dict(f) for f in faults]       # the set as the last step left it: what a stop's checkpoint holds
        previous = faulted
        try:
            faulted = FaultedMesh(faults, f"f{n_built}")
        except RuntimeError as err:
            uw.pprint(f"  placement of {[f['name'] for f in faults]} failed ({err})")
            if str(params.uw_placement_refused) == "stop":
                # the run ends here rather than going on with the fault where it was. The last finished step is
                # checkpointed if the cadence did not (on the mesh it was solved on, with the faults it asked for),
                # so a restart from it makes this build again
                stopped = f"the placement of {[f['name'] for f in faults]} was refused at step {step}"
                if step - 1 > last_ckpt:
                    checkpoint(step - 1, t, records, previous, asked, next_id,
                               {"k": k, "n_built": n_built, "refused": refused, "last_damage": last_damage})
                    last_ckpt = step - 1
                    stopped += f"; step {last_ckpt} checkpointed"
                elif last_ckpt >= 0:
                    stopped += f"; the last checkpoint is step {last_ckpt}"
                break
            else:
                uw.pprint("  keeping the previous faults")
                for f in faults:
                    if f["name"] not in previous.names:
                        refused[f["name"]] = f["theta"]
                faults = [dict(f) for f in previous.faults]
                faulted = previous
        n_built += 1
        if DMG_MODE == 2 and faulted is not previous:   # the damage swarm moves onto the new faulted mesh
            _dc = dmg_carry(faulted.dmg_swarm, faulted.dmg_var)
            uw.pprint(f"DAMAGE SWARM carry: {_dc[0]} of {_dc[1]} particles onto the rebuilt mesh, summed damage "
                      f"{_dc[2]:.6g} -> {_dc[3]:.6g}")
            dmg_swarm, dmg_var = faulted.dmg_swarm, faulted.dmg_var
        if faulted is not previous:
            # start from the old solution, also when the set has changed (a fault formed or
            # removed): measured on kaiju from 3580 (np 16), a spawn takes 11 iterations warm
            # against 34 cold and a retire 16 against 30, converging to the cold solution
            # within 1e-5. This needs the rotated loop's Picard->Newton switch keyed on the
            # rest-state residual (underworld3 371d3bd); without it a changed set's warm start
            # failed to converge (measured on forming a second fault). solve() retries cold
            # if the warm start does not converge.
            t_warm = time.perf_counter()
            faulted.warm_start(previous.v, previous.p, previous.faults)
            t_warm = time.perf_counter() - t_warm
            faulted.stokes.newton_switch_rtol = params.uw_rebuild_newton_switch
            mesh_rec = faulted.mesh_record
            if k != k0:
                kind = ("rebuild_moved_base" if moved_only else
                        "rebuild_same_set" if faulted.names == previous.names else "rebuild_changed_set")
            base_moved = False
        t_build = time.perf_counter() - wall - t_warm
        del previous
        gc.collect()
    rec = faulted.solve()
    t_stokes = time.perf_counter() - wall
    t_phase = time.perf_counter()
    EDOT_COMPARE["step"] = step
    faulted.to_base()
    t_to_base = time.perf_counter() - t_phase
    t_phase = time.perf_counter()
    dt_accuracy = params.uw_dt_mult * float(adv.estimate_dt())
    adv.estimate_dt(basis="resolution", direction_aware=True)
    dt_crossing = adv.dt_adv
    dt = min(dt_accuracy, params.uw_courant * dt_crossing, model.dt_max)
    adv.solve(timestep=dt)
    # the largest resident set over the ranks, MB, every step and mode (the hub, 11 Dec: it creeps ~5 MB a step in
    # damage modes 1 and 2 alike; does it without damage particles?)
    with open("/proc/self/statm") as _f:
        _rss = int(_f.read().split()[1]) * os.sysconf("SC_PAGE_SIZE") / 2 ** 20
    _rss = uw.mpi.comm.allreduce(_rss, op=__import__("mpi4py").MPI.MAX)
    uw.pprint(f"RSS step {step}: max over ranks {_rss:.0f} MB")
    if DMG_SWARM:
        _dn, _db, _dg = damage_swarm_step(faulted, dt)
        uw.pprint(f"DAMAGE SWARM step {step}: {_dn} particles, {_db} born, {_dg} removed; transfer "
                  f"{DMG_LOG.get('t_transfer', 0):.2f} s; max heal x dt {DMG_LOG.get('heal_dt_max', 0):.3g}; base damage "
                  f"{gamma_b.min():.4g}..{gamma_b.max():.4g}; particle damage max "
                  f"{uw.mpi.comm.allreduce(float(np.max(dmg_var.array[:, 0, 0])) if len(dmg_xy()) else 0.0, op=__import__('mpi4py').MPI.MAX):.4g}"
                  f"; rss max {_rss:.0f} MB")
    else:
        strain_adv.solve(timestep=dt)
        gamma_b.array[:, 0, 0] = np.maximum(gamma_b.array[:, 0, 0], 0.0)
    t_energy_strain = time.perf_counter() - t_phase
    t_phase = time.perf_counter()
    if swarm_on:
        advect_split(faulted, dt)
        for var, _, _ in markers.values():
            var._update()
        if (crust_on and params.uw_crust_ppc > 0 and params.uw_crust_refill_every > 0
                and (k + 1) % int(params.uw_crust_refill_every) == 0):
            n_refill = int(uw.utilities.gather_data(refill_crust(), bcast=True).sum())
            if ocrust_on and not int(params.uw_line_reseed):
                n_refill += int(uw.utilities.gather_data(refill_line(faults, "ocrust", model.ocrust_depth),
                                                         bcast=True).sum())
            if n_refill:
                events.append(f"melange refill: {n_refill} particles")
            if RIDGE_CRUST:
                n_ridge = int(uw.utilities.gather_data(ridge_crust(faults), bcast=True).sum())
                if n_ridge:
                    events.append(f"ridge melange: {n_ridge} particles")
    t_swarm = time.perf_counter() - t_phase
    move = None
    if (int(params.uw_mmpde_every) > 0 and k >= int(params.uw_mmpde_start)
            and (k + 1) % int(params.uw_mmpde_every) == 0):
        # after the step's advection, so the next step's faulted mesh is built on the moved base
        move = mmpde_move()
        base_moved = True
    t_phase = time.perf_counter()
    t += dt

    damage = {}
    detect_now = (k >= params.uw_detect_start
                  and (k - params.uw_detect_start) % params.uw_detect_every == 0)
    if detect_now:
        # one fault following the melange layer on the slab's top (the weak upper layer above the oceanic crust),
        # from the trench down to the depth cap; it forms at the first detection and never retires
        found = crust_spline_points(faults)
        if found is None:
            uw.pprint(f"  {FIT_NAME}: no slab top reaching the cap from the surface; the fault keeps its place")
            fit_fails += 1
            if (faults and int(params.uw_fit_fail_stop) > 0 and fit_fails >= int(params.uw_fit_fail_stop) and not stopped
                    and not (LEVELSET and int(params.uw_levelset_build))):
                stopped = (f"the fit failed {fit_fails} times in a row to step {step}: the fault was left where an old "
                           f"fit put it; see the fit's message above")
            if not faults and not stopped:
                # Louis, 2026-11-25: "I don't want any models that have no fault" (hub DECISIONS: every model has a
                # fault). A run whose first fit forms none stops (exit 3) rather than going on fault-free; the fit's
                # reason is the line above (R6/R17, 2026-11-26: the march stopped under a 7 km tracer layer)
                stopped = (f"no fault formed at the first fit (step {step}): {FIT_NAME} found no slab top reaching the "
                           f"cap; see the fit's message above")
        else:
            fit_fails = 0
            poly, theta_t, dip, depth, info = found
            if faults:
                f = faults[0]
                moved = polyline_gap(poly, f["points"])
                for key in ("raw", "trench_gap", "top_dip_data", "top_dip_floored", "particle_trench"):
                    f.pop(key, None)                 # the record's keys describe the locator named in it
                f.update({"points": poly.tolist(), "theta": theta_t, "dip": dip, "depth": depth, **info})
                damage[f["name"]] = float(moved)
            else:
                faults.append({"name": f"F{next_id}", "points": poly.tolist(), "theta": theta_t,
                               "dip": dip, "depth": depth, **info})
                next_id += 1
                layer = "oceanic-crust line" if FOLLOW_OCRUST else "melange layer"
                events.append(f"formed {faults[0]['name']} on the {layer} at {np.degrees(theta_t):.1f} deg, "
                              f"dip {dip:.1f}, depth {depth:.3f}, {len(poly)} points")
    if detect_now and found is not None and faults and ocrust_on and int(params.uw_line_reseed):
        n_seed = int(uw.utilities.gather_data(reseed_line_along_fault(faults[0]), bcast=True).sum())
        if n_seed:
            events.append(f"line re-seeded along the fault: {n_seed} particles")
    if damage:
        last_damage = dict(damage)
    for e in events:
        uw.pprint(f"  fault {e}")

    t_detection = time.perf_counter() - t_phase
    record, profile = faulted.diagnostics.record()
    record.update(rec)
    local = gamma_b.array[:, 0, 0]
    record["strain_max"] = float(uw.utilities.gather_data(local.max() if local.size else 0.0, bcast=True).max())
    # the plates beside each trench: tangential surface velocity on the -theta and +theta
    # sides (the overriding plate is the +theta side for a dip below 90 degrees), and the
    # trench's own rate from the fault's theta history
    record["plates"] = plate_velocities(faults)
    if records and "faults" in records[-1] and dt > 0:
        previous = {f["name"]: f["theta"] for f in records[-1]["faults"]}
        record["trench_rate"] = {f["name"]: float(wrap(f["theta"] - previous[f["name"]]) * r_o / dt)
                                 for f in faults if f["name"] in previous}
    record.update({"faults": [dict(f) for f in faults], "n_faults": len(faults), "damage": damage,
                   "events": events, "n_built": n_built, "t_build": round(faulted.t_build, 1),
                   "theta_trench": faults[0]["theta"] if faults else float(params.uw_theta_trench),
                   "dip": faults[0]["dip"] if faults else float(params.uw_dip),
                   "fault_depth": faults[0]["depth"] if faults else 0.0})
    record.update({"step": step, "t": t, "dt": dt, "courant": dt / dt_crossing,
                   "t_stokes": round(t_stokes, 2), "t_step": round(time.perf_counter() - wall, 2)})
    solver = record["solver"] = dict(rec["solver"])
    solver.update({
        "kind": kind, "faults_before": faults_before, "faults_after": list(faulted.names),
        "transfer": (restart_transfer if kind == "restart_first"
                     else "driver" if solver["start"] == "warm" and kind != "ordinary" else "none"),
        "mesh": mesh_rec,
        "wall": {"build": round(t_build, 3), "transfer": round(t_warm + solver["wall"]["transfer"], 3),
                 "stokes": solver["wall"]["stokes"], "to_base": round(t_to_base, 3),
                 "energy_strain": round(t_energy_strain, 3), "swarm": round(t_swarm, 3),
                 "detection": round(t_detection, 3), "mmpde": move["wall"] if move else 0.0, "checkpoint": 0.0,
                 "step": record["t_step"]}})
    if move:
        record["mmpde"] = move
    check, check_flags = fault_checks(faulted.faults, faults, float(rec.get("slip_max", float("nan"))))
    record["fault_check"] = check
    if LEVELSET:
        record["levelset"] = levelset_step(faulted.faults, k, fit=faults)
        if int(params.uw_levelset_build) and faults:
            if LS.get("built"):
                if "spline_trench_depth" not in LS["built"]:   # the fit's leaving point does not apply to it
                    faults[0].pop("spline_trench_depth", None)
                faults[0].update(LS["built"])                # the next mesh is built on the level set's contour
                LS["last"], LS["fails"] = dict(LS["built"]), 0
            else:
                # no contour this step: the last level-set fault keeps its place (never the fit's, which ran this
                # step too); uw_fit_fail_stop failures in a row end the run (hub, 2026-11-29)
                LS["fails"] = LS.get("fails", 0) + 1
                if LS.get("last"):
                    faults[0].update(LS["last"])
                    if "spline_trench_depth" not in LS["last"]:
                        faults[0].pop("spline_trench_depth", None)
                uw.pprint(f"  level set: no fault from the contour ({LS['fails']} in a row); the last one keeps its place")
                if int(params.uw_fit_fail_stop) > 0 and LS["fails"] >= int(params.uw_fit_fail_stop) and not stopped:
                    stopped = (f"the level set gave no fault {LS['fails']} times in a row to step {step}: the fault was "
                               f"left where the last contour put it")
            LS["built"] = None
        ls = record["levelset"] or {}
        if ls.get("to_fault_km"):
            uw.pprint(f"  level set: top {ls['top_km_from_fault']:+.0f} km from the fault's, reaches {ls['reach_km']:.0f} km; "
                      f"to the fault (median/max km by depth) " + " ".join(f"{z}:{v[0]:.0f}/{v[1]:.0f}" for z, v in ls["to_fault_km"].items()))
        elif ls.get("note"):
            uw.pprint(f"  level set: {ls['note']}")
    flagged_run = flagged_run + 1 if check_flags else 0
    if check_flags:
        uw.pprint(f"  FAULT CHECK flagged ({', '.join(check_flags)}; {flagged_run} in a row): fit "
                  f"{check.get('fit_km', float('nan')):.0f} km, slab {check.get('slab_km')}, top "
                  f"{check.get('top_km', float('nan')):.0f} km, slip/convergence {check.get('slip_ratio', float('nan')):.2f}")
    records.append(record)
    described = " ".join(f"{f['name']}@{np.degrees(f['theta']):.1f}/{f['dip']:.0f}/{f['depth']:.2f}"
                         f"(slip {rec['slip'].get(f['name'], float('nan')):.0f})" for f in faults) or "none"
    uw.pprint(f"step {step:5d} t {t:.5f} dt {dt:.2e} | vrms {record['vrms']:8.2f} "
              f"M {record['mobility']:.3f} lid {record['lid_depth']:.3f} T_mid {record['T_mid']:.3f} "
              f"slip {record['slip_max']:.2f} | faults {described} | "
              f"newton {record['newton']} conv {record['converged']} "
              f"{record['t_stokes']:.1f}/{record['t_step']:.1f} s", flush=True)
    if step % params.uw_ckpt_every == 0 or k == k0 + params.uw_steps - 1:
        t_phase = time.perf_counter()
        checkpoint(step, t, records, faulted, faults, next_id,
                   {"k": k + 1, "n_built": n_built, "refused": refused, "last_damage": last_damage})
        last_ckpt = step
        # the next checkpoint writes it; the last one is written here
        solver["wall"]["checkpoint"] = round(time.perf_counter() - t_phase, 3)
        if k == k0 + params.uw_steps - 1:
            write_records(records)
    if stopped and (not faults or fit_fails or LS.get("fails")):   # no fault formed, the fit or the level set failing
                                                                     # (above): end the run
        if faults and last_ckpt < step:
            checkpoint(step, t, records, faulted, faults, next_id,
                       {"k": k + 1, "n_built": n_built, "refused": refused, "last_damage": last_damage})
            last_ckpt = step
        write_records(records)
        break
    if int(params.uw_check_stop_steps) > 0 and flagged_run >= int(params.uw_check_stop_steps):
        stopped = f"the fault check flagged {flagged_run} steps in a row to step {step} ({', '.join(check_flags)})"
        if last_ckpt < step:
            checkpoint(step, t, records, faulted, faults, next_id,
                       {"k": k + 1, "n_built": n_built, "refused": refused, "last_damage": last_damage})
            last_ckpt = step
        write_records(records)
        stopped += f"; step {last_ckpt} checkpointed"
        break
    step += 1

if stopped:
    uw.pprint(f"STOPPED: {stopped}", flush=True)
    sys.exit(3)
uw.pprint("done")
