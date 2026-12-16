# uwtn-micromorphic: the Cosserat set and the matched pair for the micromorphic length-scale note

H4, 2026-12-14, for K2 to run on kaiju (Louis-approved reruns), at the pinned side-branch commit. These scripts move into underworld3 `scripts/sessions/<area>/uwtn_<id>/` with the note's PR.

## What this folder holds
- `drivers/`: copies of uw3-campaigns `notch_length_scale/drivers` at e958bec, unchanged:
  - `cosserat_notch.py`, the Cosserat notch;
  - `micromorphic_notch.py`, the micromorphic notch, built by hand with `add_coupled_field` and constant H = beta x eta_bg;
  - `coupled_notch.py` and `notch_model.py`, the shared model and solver;
  - `band_width_vs_h.py`, imported by `coupled_notch.py`;
  - `measure_current.py`, which gives the widths: the integral-width estimator, median of 8 cuts, background outside ±9 km;
  - `profile_pairs.py`, the matched-pair profiles.
- `meshes/`: `notch_mesh1.msh` (the 2-D notch) and its coarse tails `notch_mesh1c2.msh` and `notch_mesh1c4.msh`.
- Output goes to `results/<model>/` beside `drivers/` (ignored by git): run records `*.json` and checkpoints in `results/<model>/checkpoints/`.

## Before running
1. **underworld3:** commit a54157c0, the run commit for every number in the note. It is on `development` through the shear-band merge 4c0ca634, so it stays reachable without the old side branch. **Record the exact SHA** with the results, in a `RUNS.md` here or the run JSONs: it is the note's `software_version`.
2. **The yield-stress floor must be stated the same way as in your micromorphic refs 3-5 rerun.** These copies state the parameter floor as `yield_stress_min = 0.02 C` (coupled_notch.py line 55, notch_model.py line 519, kaiju's 2026-11-08 fix). W1 reports your patch states `-oo`. Both pass the library's floor rule, and the floor never engages on the notch (its bound is ≥ 24x the minimum). But the note compares micromorphic with Cosserat like for like, so **use the same `coupled_notch.py` and `notch_model.py` for these runs as for the micromorphic ones**, and say which.
3. **Run from this folder** (`cd uwtn-micromorphic`), so `-uw_init results/...` resolves. Each run grid-sequences from the one before it (`-uw_init` is the ref - 1 checkpoint), so run each series in order.
4. **Width measurement afterwards:** `python drivers/measure_current.py` on the finished runs (serial, a few minutes).

## Runs, in order
All runs are 2-D, xi = 0, Cosserat c = 1 (eta_c = visc_lin), omega in P1 (the default). Wall times are the campaign's on 1, 8 or 16 ranks of the same machine class.

### Cosserat refinement set (l = 1 and 0.5 km), refs 1-5
| # | run name written | ranks | arguments | campaign wall |
|---|---|---|---|---|
| C1 | `cosserat_ref1_xi0_c1_l1_P1` | 1 | `-uw_ref 1 -uw_xi 0 -uw_c 1 -uw_l_km 1` | 231 s |
| C2 | `cosserat_ref2_xi0_c1_l1_P1` | 1 | `-uw_ref 2 -uw_xi 0 -uw_c 1 -uw_l_km 1` | 99 s |
| C3 | `cosserat_ref3_xi0_c1_l1_P1` | 1 | `-uw_ref 3 -uw_xi 0 -uw_c 1 -uw_l_km 1` | 277 s |
| C4 | `cosserat_ref4_xi0_c1_l1_P1_production_tight_np8` | 8 | `-uw_ref 4 -uw_xi 0 -uw_c 1 -uw_l_km 1 -uw_linear production_tight -uw_budget 30 -uw_init results/cosserat/checkpoints/cosserat_ref3_xi0_c1_l1_P1` | 1664 s |
| C5 | `cosserat_ref5_xi0_c1_l1_P1_production_tight_np16` | 16 | `-uw_ref 5 -uw_xi 0 -uw_c 1 -uw_l_km 1 -uw_linear production_tight -uw_budget 30 -uw_init results/cosserat/checkpoints/cosserat_ref4_xi0_c1_l1_P1_production_tight_np8` | 4446 s |
| C6 | `cosserat_ref2_xi0_c1_l0.5_P1` | 1 | `-uw_ref 2 -uw_xi 0 -uw_c 1 -uw_l_km 0.5` | 121 s |
| C7 | `cosserat_ref3_xi0_c1_l0.5_P1` | 1 | `-uw_ref 3 -uw_xi 0 -uw_c 1 -uw_l_km 0.5` | 428 s |
| C8 | `cosserat_ref4_xi0_c1_l0.5_P1_production_tight_np8` | 8 | `-uw_ref 4 -uw_xi 0 -uw_c 1 -uw_l_km 0.5 -uw_linear production_tight -uw_budget 30 -uw_init results/cosserat/checkpoints/cosserat_ref3_xi0_c1_l0.5_P1` | 1403 s |
| C9 | `cosserat_ref5_xi0_c1_l0.5_P1_production_tight_np16` | 16 | `-uw_ref 5 -uw_xi 0 -uw_c 1 -uw_l_km 0.5 -uw_linear production_tight -uw_budget 30 -uw_init results/cosserat/checkpoints/cosserat_ref4_xi0_c1_l0.5_P1_production_tight_np8` | 3703 s |

Refs 1-3 use the driver's default linear solver (`exact`, an LU of the Jacobian) and start from the viscous seed. The campaign's l = 0.5 table starts at ref 2, and ref 1 at l = 0.5 is optional (`-uw_ref 1 ... -uw_l_km 0.5`, about 2 min).

Command form: `mpiexec -n <ranks> python -u drivers/cosserat_notch.py <arguments>`.

### Matched-width pair at ref 4 (micromorphic l = 1 against Cosserat l = 0.37)
| # | run name written | ranks | arguments | campaign wall |
|---|---|---|---|---|
| M1 | `cosserat_ref3_xi0_c1_l0.37_P1_np4_cmatch` | 4 | `drivers/cosserat_notch.py -uw_ref 3 -uw_xi 0 -uw_c 1 -uw_l_km 0.37 -uw_linear exact -uw_budget 40 -uw_tag cmatch` | 122 s |
| M2 | `cosserat_ref4_xi0_c1_l0.37_P1_production_tight_np8_eff` | 8 | `drivers/cosserat_notch.py -uw_ref 4 -uw_xi 0 -uw_c 1 -uw_l_km 0.37 -uw_linear production_tight -uw_ksp_max_it 500 -uw_budget 30 -uw_tag eff -uw_init results/cosserat/checkpoints/cosserat_ref3_xi0_c1_l0.37_P1_np4_cmatch` | 1595 s |
| M3 | `micro_ref4_xi0_beta0.1_l1_production_tight_np8_eff` | 8 | `drivers/micromorphic_notch.py -uw_ref 4 -uw_xi 0 -uw_beta 0.1 -uw_l_km 1 -uw_linear production_tight -uw_ksp_max_it 500 -uw_budget 30 -uw_tag eff -uw_init results/micromorphic/checkpoints/micro_ref3_xi0_beta0.1_l1` | 2969 s |

- **M3 needs the micromorphic ref 3 checkpoint** `micro_ref3_xi0_beta0.1_l1` (serial, `-uw_ref 3 -uw_xi 0 -uw_beta 0.1 -uw_l_km 1`, 347 s).
- **If your micromorphic refs 3-5 rerun already has an l = 1 ref 4** with the same flags (`-uw_linear production_tight -uw_ksp_max_it 500 -uw_budget 30`), it stands for M3. Then skip M3 and say so.
- The matched profiles come afterwards from `python drivers/profile_pairs.py` (serial).

## Size
- **Cosserat set:**
  - refs 1-3: serial, about 20 min in all;
  - ref 4: 2 x about 25 min on 8 ranks;
  - ref 5: 2 x about 62-74 min on 16 ranks.
  - Total **about 44 core-h**, with the ref 5 runs as the long pole (about 1.25 h each on 16 ranks).
- **Matched pair:** about **10 core-h** (M2 and M3 on 8 ranks, about 27 and 50 min).
- **The whole folder:** about 55 core-h, at most 16 ranks at once.

## What comes back to the note
- The run JSONs (which carry `W_integral_km`, the peak, `nl_its`, `seconds` and `nprocs`) and the `measure_current.py` output.
- The underworld3 SHA.
- The checkpoints, for the maps (figures 4 and 7), kept on kaiju and their path given. The note quotes widths and peaks from these runs only, by the one estimator, beside the micromorphic refs 3-5 from the same commit.
