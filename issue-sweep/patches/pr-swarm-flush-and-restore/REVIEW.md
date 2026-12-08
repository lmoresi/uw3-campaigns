## Adversarial review record

One round, by a fresh reviewer given the merge-base diff, on 5885d6dc.

No defect was found in the new flush or the restore reordering. The reviewer checked:

- **Flush, agreed path:**
  - Every rank visits the same union of names in one order. Each variable gets exactly one pack or `_update()`, plus `_on_data_changed()`.
  - No stale flag is left differing by rank.
  - Every agreed caller (`migrate`, `repopulate`, the exit) reaches the gather.
- **Flush, `agree=False` path:** behaves as on development.
- **Restore:**
  - A valid restore succeeds for scalar, vector, tensor, symmetric tensor, index and integer variables (probed serially).
  - The disk path does not call `apply_snapshot_payload`.
  - Nothing checked before is lost: the coordinate check after `addNPoints` holds the row count.
- **Tests:** the fail-first cases fail on development for the stated reason.

Fixed in 55d7c4e4:
- **Doc error: plain swarm-variable writes.** data-access.md called a plain `SwarmVariable` write "rank-local, not needed". The write is rank-local, but it leaves the proxy stale on the writing ranks only, and the next `.sym` refresh is collective. The table now says to write on every rank, or unevenly inside `migration_control()`.
- **Test gap.** test_0121's plain-variable case could not see that hazard, because its read-back marks every rank stale. It is replaced by two cases that make every proxy fresh first and read `.sym` on every rank after the write.
- **Doc error, pre-existing: `synchronised_array_update()`.** Its docstring promised that uneven writes are safe, but each rank synchronises only the swarm variables it wrote. The promise now covers mesh variables only.
- **Doc gap: nesting.** A `migration_control()` nested in `migration_disabled()` leaves its writes to the outer, rank-local exit. This is now stated in data-access.md, in the `IndexSwarmVariable` docstring and at the exit.

Not changed, with the reasons in the PR body:
- the weak-reference variable registry (pre-existing, unusual);
- two small exchanges per agreed flush;
- the eager index refresh followed by a stale mark, which refreshes again at the next `.sym` (redundant work, matching flags on every rank).

Underworld development team with AI support from Claude Code
