# PR branch: UNFILED 158 (the add-on replay resamples the trace), stacked on pr-cut-seam (not pushed)

Branch `bugfix/addon-replay-resamples-the-trace` = PR #1348, rebased onto development df079a50
(which holds pr-cut-seam as #1345), head ad5ce8e1, tree b10b59b7ab5c145970dbb5cbf9f7fb83d3cfb09e.
Before the rebase: head 04759d92 on pr-cut-seam's dbce04b9 (tree 3a98a637).
2 commits: 0001 the test (test_0913), 0002 the fix (fault_mg.split_tail_levels and
_resample_for_level). 2 files, +142/-3. Queued after pr-cut-seam (C1); it uses add_fault's
_base_cell_size and _turns, which that branch adds.

    git checkout -b pr-resample df079a50 && git am <this directory>/00*.patch   # tree b10b59b7
    ./uw build

Fail-first: test_0913 on dbce04b9 fails 3 of 3 (6 of 8 box traces left welded; the helper absent).
Serial regression on 04759d92 (macOS): pr-cut-seam's 31 files + test_0913, test_0052, test_0559,
test_1097, test_1098, test_1102, test_1131, test_1136, test_1173, test_1176: 506 passed.
check_test_coverage OK.

Measurements: probes/row158/ (README, junction probe, fixture search, MG probe) and
probes/c2-refusals/logs/r159_* (the dip-20 annulus sweep before and after: levels stay welded
through snapping either way, UNFILED 159, parked).

For H1 at np 2-3, on the head: tests/parallel/test_0874_fault_mg_collective_failures_parallel,
test_0874_agreed_partition_addon_parallel, test_1096_addon_partition_parallel,
test_1132_addon_partition_static_mark_parallel, test_1173_addon_record_after_a_move_parallel
(the replay runs on partitioned add-on levels; the resampling's cell size is collective).

PR body: `PR_BODY.md`. Opening it waits on Louis lifting the GitHub pause, after pr-cut-seam.

Underworld development team with AI support from Claude Code

On the rebase (ad5ce8e1): test_0913, 0559, 0897, 1087, 1120, 1173, 1174 give 68 passed; coverage check passes.
H1 at np 2/3 on ad5ce8e1: the five add-on parallel files pass on every rank. test_0913 run under mpirun
fails 8/8 (seam refusal): the test hands split_tail_levels a level that was never add-on partitioned
(UNFILED 166, a follow-up branch; development fails the same way).
