# PR branch: labels70-22 + row 122 on development c105255d (not pushed)

Branch `bugfix/add-fault-cut-refusals-and-3d-seam-gate`, base development c105255d, head dbce04b9,
tree 7137c865bb0ab0b22e13964cc79e31c88d27dbd1. 15 commits: labels70-22's 11, then row122's 4;
rebased cleanly. 11 files, +1513/-28. Shares no file with the placement series or with
pr-jit-tmp-cache.

    git checkout -b pr-cut c105255d && git am <this directory>/00*.patch   # tree must be 7137c865
    ./uw build

Serial regression on dbce04b9 (macOS): 31 fault / conforming-surface / line-cut / fault-split
files plus tests/parallel/test_0912, test_0848, test_0897 at np 1: 385 passed, 16 skipped (all
16 are the parallel files without --with-mpi). check_test_coverage OK.

For H1, at np 2-3 under the supervisor: tests/parallel/test_0912 (on 0012 alone it must fail, on
the head pass), test_0848 and test_0897.

PR body: `PR_BODY.md`. Opening it waits on Louis lifting the GitHub pause.

Underworld development team with AI support from Claude Code
