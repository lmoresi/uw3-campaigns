# PR branch: UNFILED 93 + 112 on development c105255d (not pushed)

Branch `bugfix/jit-and-supervisor-temp-dirs-and-cache-store`, base development c105255d, head
265aeade, tree cad83621712d0901cc3db575114ea0aacf02493c. 13 commits: unfiled93's 11, then
unfiled112's 1 (rebased from fbef72fa cleanly), then the failed-build commit (H1's Low). 8 files,
+632/-46. Shares no file with the
placement series or with pr-cut-seam.

    git checkout -b pr-jit c105255d && git am <this directory>/00*.patch   # tree must be cad83621
    ./uw build

Serial regression on 265aeade (macOS): test_0903, test_0004 (both), test_jit_cache, test_0063,
tests/parallel/test_0842 and ptest_jit_cache at np 1: 42 passed, 4 skipped (test_0842's np >= 2
cases; test_0063 needs gdb). check_test_coverage OK.
np 2-3 (H1, on cfa617d7): test_0842 4/4, ptest_jit_cache 5/5 on every rank; fail-first confirmed.
np 2-3 (H1, on 265aeade, tree cad83621 confirmed): test_0842 4/4 at np 2 and 3, ptest_jit_cache 5/5 at np 2, on every
rank; TMPDIR clean after each run (the failed-build directory left at 12 patches is gone). Ready to merge on green.

For H1, at np 2-3 under the supervisor: tests/parallel/test_0842 and ptest_jit_cache on the head;
test_0842's cache-write case also on 0011 (93 alone) to show it failing first.

PR body: `PR_BODY.md`. Opening it waits on Louis lifting the GitHub pause.

Underworld development team with AI support from Claude Code
