# PR branch: UNFILED 158 (the add-on replay resamples the trace), stacked on pr-cut-seam (not pushed)

Branch `bugfix/addon-replay-resamples-the-trace`, base pr-cut-seam's head dbce04b9 (development
c105255d + labels70-22 + row 122), head 04759d92, tree 3a98a6370f62af0e04a3dd5fcb1ccbdea7cf552a.
2 commits: 0001 the test (test_0913), 0002 the fix (fault_mg.split_tail_levels and
_resample_for_level). 2 files, +142/-3. Queued after pr-cut-seam (C1); it uses add_fault's
_base_cell_size and _turns, which that branch adds.

    git checkout -b pr-resample <pr-cut-seam head> && git am <this directory>/00*.patch   # tree 3a98a637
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
