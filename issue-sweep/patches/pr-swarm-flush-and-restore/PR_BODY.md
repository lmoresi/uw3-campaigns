Fixes #1355. Fixes #1354. (They merge to development; the issues are labelled and stay open until release.)

## #1355: an index-variable write is collective, and `migration_control()` allows uneven ones

A write to an `IndexSwarmVariable` packs into the DMSwarm and refreshes the mask proxies. That refresh writes mesh variables, which is collective. So a write made on some ranks only hangs, inside or outside a context. It hangs even though the write is otherwise harmless, and every rank writing (with an empty selection where it has nothing to change) is safe. At np 2 and 3 on development, a rank-0-only write hangs in every form we tried.

The fix makes this a contract, the same as the one mesh-variable writes already follow:

- **The contract is documented** in the `IndexSwarmVariable` docstring, in the `SwarmVariable.array` setter, and in a new "Writes in Parallel" section in `docs/developer/subsystems/data-access.md`. The section covers mesh, index and plain swarm variables.
- **`migration_control()` allows uneven writes.** Its writes are deferred to an exit that every rank leaves together. The flush there packed each rank's own pending names, so it now takes the union of every rank's pending names, in sorted order, on the exits that agree (`migrate`, `repopulate`, a migrating `migration_control` exit). A rank with nothing to pack for a name still enters that variable's refresh, and every rank marks the proxy stale alike.
- **A `migration_disabled()` exit stays rank-local on purpose.** That context need not be collective, and under the contract its pending names are the same on every rank. A comment at the exit says so.

The review found three documentation errors, and this PR states them correctly:

- **A plain `SwarmVariable` write is rank-local**, but it leaves the proxy stale on the writing ranks only, and the next `.sym` refresh is collective. So a plain swarm variable is also written on every rank, or unevenly inside `migration_control()`.
- **`uw.synchronised_array_update()`'s promise of uneven writes holds for mesh variables only.** Each rank synchronises only the swarm variables it wrote. Its docstring now says so.
- **A `migration_control()` nested inside `migration_disabled()` loses the promise.** The inner exit leaves its writes to the outer, rank-local one.

## #1354: a refused in-memory restore leaves the swarm as it was

`Swarm.apply_snapshot_payload` removed and re-added the particles before it checked the payload's variables. A refusal therefore left the swarm rebuilt, with its variables reading zero. The checks now run first, as a new step 0, and are agreed over the ranks:

- **names in both directions:** a live variable the payload lacks, and a payload variable the swarm lacks;
- **each saved array's shape:** it must be `(n_saved, num_components)`, which is the shape `.data` has after the rebuild for every variable type.

The coordinate-field check after `addNPoints` still holds the row count, so nothing that was checked before is lost.

## Tests

- `tests/parallel/test_0121_flush_pending_set_differs_by_rank_parallel.py` (np >= 2, tier B):
  - **Fail-first:** the two `migration_control()` cases with a rank-0-only index write (proxy at integration points and at nodes) hang on development at np 2 and 3, and pass now.
  - **Contract (pass on both):** four cases where every rank writes with an empty selection off rank 0, outside a context and inside `migration_disabled()`; and two plain-variable cases, written on every rank or unevenly inside `migration_control()`, then read with `.sym` on every rank.
- `tests/test_0122_a_refused_swarm_restore_leaves_the_swarm_as_it_was.py` (serial, tier B):
  - **Fail-first:** three refusal cases (a shape mismatch, a payload variable the swarm lacks, a live variable the payload lacks) fail on development, and the swarm keeps its particles and values now.
  - **Unchanged behaviour:** a valid payload still restores.

Parallel, on a Linux server:
- at 5885d6dc: test_0121 7/7 at np 2 and 3; test_0120 16/16 at np 2 and 3; test_0122 4/4 on each rank under mpirun np 2; test_0874 at np 2: 69 passed, 1 skipped;
- at 55d7c4e4 (docs and the two plain-variable cases): test_0121 8/8 at np 2 and 3. The two plain-variable cases also pass on development, so they pin the contract, not the fix.

Serial on macOS: the swarm and snapshot set with test_0119/0120/0122 gives 267 passed. The 54 swarm-using files plus the fault and snapshot files, at 5885d6dc: 540 passed, 8 skipped, 5 xfailed.

Left as they are (pre-existing, from the review):
- **`self._vars` holds weak references.** A pending variable collected at different times on different ranks would be skipped on some ranks only. This is unchanged by the union, and an unusual case: the variable must be held in a reference cycle and dropped while pending.
- **An agreed flush now makes two small exchanges on every `migrate()`:** the name gather and the verdict. They could be folded into one.

Tolerances and coordinate matches: none. The tests compare exact values written and read back, and exception classes and text.

Underworld development team with AI support from [Claude Code](https://claude.com/claude-code)
