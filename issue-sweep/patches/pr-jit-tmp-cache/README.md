# PR branch: UNFILED 93 + 112 on development c105255d (not pushed)

Branch `bugfix/jit-and-supervisor-temp-dirs-and-cache-store`, base development c105255d, head
cfa617d7, tree a8c16eb206693a7476398ca9d59d5f9d8a450da7. 12 commits: unfiled93's 11, then
unfiled112's 1; rebased from fbef72fa cleanly. 8 files, +564/-32. Shares no file with the
placement series or with pr-cut-seam.

    git checkout -b pr-jit c105255d && git am <this directory>/00*.patch   # tree must be a8c16eb2
    ./uw build

Serial regression on cfa617d7 (macOS): test_0903, test_0004 (both), test_jit_cache, test_0063,
tests/parallel/test_0842 and ptest_jit_cache at np 1: 40 passed, 4 skipped (test_0842's np >= 2
cases; test_0063 needs gdb). check_test_coverage OK.

For H1, at np 2-3 under the supervisor: tests/parallel/test_0842 and ptest_jit_cache on the head;
test_0842's cache-write case also on 0011 (93 alone) to show it failing first.

PR body: `PR_BODY.md`. Opening it waits on Louis lifting the GitHub pause.

Underworld development team with AI support from Claude Code
