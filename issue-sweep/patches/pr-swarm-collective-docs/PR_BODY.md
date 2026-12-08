Swarm: say which public methods are collective, and mark them

## The defect

A driver called `Swarm.add_particles_with_coordinates` on some ranks only (`if len(points):`), and the job hung: the add ends in a particle migration, which every rank must enter. The method's docstring said only that "it is safe to pass the same global coordinate array to every rank", which reads as if a rank with nothing to add may skip the call.

## The change

The docstrings of the public swarm methods that end in a collective now say so, and say what makes them collective:

- `add_particles_with_coordinates` (a migration). A rank with nothing to add passes an empty `(0, dim)` array.
- `add_particles_with_global_coordinates`: collective with its default `migrate=True` only; with `migrate=False` the insertion is rank-local.
- `populate`, `repopulate`, `migrate`, `advection` (its docstring already said so), `estimate_dt`.
- `save`, `write_timestep`, `read_timestep`, `petsc_save_checkpoint`.
- `add_variable`, `apply_snapshot_payload`, the `mesh` setter.
- `migration_control` with `disable=False` (the default) and `dont_clip_to_mesh`, which migrate on exit.
- `NodalPointSwarm.advection` and `MaterialSwarm.populate`.

The methods that are collective whatever their arguments carry `uw.collective_operation`, as `populate`, `repopulate` and `migrate` already did. That decorator refuses a call inside `uw.selective_ranks` that leaves a rank out, and labels the hang watchdog. It cannot catch a plain `if`, which is why the docstrings carry the rule.

**Behaviour change:** a call to one of the newly marked methods inside a `uw.selective_ranks` block that leaves a rank out now raises `CollectiveOperationError` at once, instead of hanging. No call site in the library does this.

`uw.collective_operation` copied only `__name__` and `__doc__`, so `help()` and `inspect` showed `(*args, **kwargs)` for a marked method. It now uses `functools.update_wrapper`, which also carries the qualified name, the signature (through `__wrapped__`) and the PETSc event names.

A call on a rank that holds no particles, or on a swarm that has never been populated, is safe since #1349.

Coordinate writes are not collective: they set a rank-local flag, and the migration runs at the next agreed point (a solve, or a context exit). `migration_disabled` does not migrate on exit and is unchanged.

## Tests

`tests/test_0119_swarm_collective_methods_are_marked.py` (level 1, tier B):

- the marked methods carry the mark and say "collective";
- the documented entries say "collective";
- a marked method keeps its own signature and qualified name.

On the branch base 12 of the first 13 cases fail, and the signature case fails before the `update_wrapper` change.

## Runs

- The swarm and snapshot files with test_0119 give 197 passed.
- The tests that use the decorator or `selective_ranks` (the collective-guard scan, the hang watchdog, the `selective_ranks` contract and others) give 129 passed.
- The 54 other test files that build a swarm give 454 passed, 8 skipped, 5 xfailed, all as before.
- `scripts/check_test_coverage.py` passes.

The adversarial review's record is posted on this PR.

Tolerances: none. Coordinate matches: none.

Underworld development team with AI support from Claude Code
