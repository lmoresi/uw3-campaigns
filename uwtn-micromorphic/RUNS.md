# Runs: the Cosserat set and the matched pair (14 Dec 2026)

Provenance for `results/`. Cleaned from the run session's record for this public repository: the machine is described by what it is, sessions are named by role, and local paths are left out. The per-run logs and the run script stay on the machines where they were made; the run records in `results/` carry every number the note quotes.

- **Machine:** one Linux compute node of a cluster, up to 16 MPI ranks at once, with no RDMA interconnect. Wall times do not transfer to the campaign machine: ref 5 ran about 1.5x the campaign's.
- **underworld3:** a54157c094612da36081e1852303311f55372b64, built from a clean worktree. Every job printed the build commit and the module path it imported. It is the note's `software_version`. It reached `development` through the shear-band merge 4c0ca634, and the notch code path is unchanged between them.
- **Drivers:** this folder at uw3-campaigns a2c4bed, with `drivers/cosserat_notch.py` from ef6fd3b. That commit makes the record's two strong-layer ranges optional, after a first job stopped at a units refusal in them, once each run had converged and before its record was written.
- **`coupled_notch.py` and `notch_model.py`:** the copies used for the micromorphic l = 1 km refs 3-5 rerun, so that both models share one floor statement. They differ from this folder's copies only by two lines that state the parameter floor as `-sympy.oo` (and `import sympy`):
  - `notch_model.build`'s `-oo` lets the build pass the library's floor rule before the shift is applied;
  - `coupled_notch.yield_stress_with_shift` then states `yield_stress_min = 0.02 C` on the next line, for both models.

  So the effective floor is 0.02 C, as in this folder's copies.
- **Meshes:** copied from `notch_length_scale/meshes` (notch_mesh1 and its c2 and c4 tails).

## Jobs
- **5288:** cancelled. Every Cosserat run converged and then stopped at the units refusal in its record. No records or checkpoints were written, so the ref 4 and ref 5 runs could not start. Fixed in ef6fd3b.
- **5289:** 14 Dec, 02:22-08:30, one node, at most 16 ranks, about 92 core-h. 13 runs, all converged (CONVERGED_FNORM_ABS):
  - the Cosserat set Cos1-Cos9 (c = 1, xi = 0; l = 1 km refs 1-5, l = 0.5 km refs 2-5);
  - the matched pair M1-M3 (Cosserat l = 0.37 km refs 3 and 4; micromorphic l = 1 km ref 4);
  - M3's starting run, micromorphic l = 1 km ref 3, serial.

  Arguments are as in README.md. M3 was run rather than taken from the refs 3-5 rerun, whose ref 4 lacked `-uw_ksp_max_it 500 -uw_budget 30`. It gives the same W.

  Widths: `drivers/measure_current.py -uw_model cosserat`, run once with `-uw_l 1 -uw_refs 1-5` and once with `-uw_l 0.5 -uw_refs 2-5`, writing `current_widths_cosserat_l1.json` and `current_widths_cosserat_l0.5.json`. Matched profiles at ref 3: `drivers/profile_pairs.py`, writing `matched_profiles_ref3.json`.
- **5290:** serial, about 3 min. `drivers/profile_pairs.py -uw_ref 4 -uw_out matched_profiles_ref4.json`, from M3 and M2.

## What `results/` holds
- `cosserat/*.json` (11) and `micromorphic/*.json` (2): one record per run. The note's widths and peaks are `W_outside9_km` and `peak_outside9`: the integral width, median of 8 cuts, background outside ±9 km. Each record also has its Newton count, `seconds` and `nprocs`.
- `current_widths_cosserat_l1.json` and `current_widths_cosserat_l0.5.json`: widths and the profiles at x = −15 km.
- `matched_profiles_ref3.json` and `matched_profiles_ref4.json`: the matched-width pair's profiles, 1001 points each.

The checkpoints (about 434 MB) stay on the machine that made them until the map figures are drawn.
