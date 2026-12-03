# Placement-series overlay on development 557e0c52 (for C2 and K1)

The placement series (rows 60, 111, 113, 114, 115, 118), rebased onto development
557e0c52 (merge of #1336, 3 Dec). 25 commits, 557e0c52..cba81270, 14 files,
+1668/-77. The rows were already final; nothing new is in this set.

| patches | row | what it does |
|---|---|---|
| 0001-0004 | 60 | the wall refusals give their numbers; the ribbon narrows first when a move would reach the other wall |
| 0005-0012 | 111 | an interior ribbon whose cavity runs along the wall is placed; only a gap under 0.3 wall cells is refused, and the refusal names the gap and both remedies |
| 0013-0014 | 113 | a straight run of a fill ring is not a crossing of the ring with itself |
| 0015-0018 | 114 | a ribbon whose trace ends on a curved wall is assembled |
| 0019-0022 | 115 | an outcrop beside a second wall is placed; outcrop slivers are warned of |
| 0023-0025 | 118 | a fill ring that crosses the band's skin, or touches itself, is refused before meshing |

Row 111 is the fix for C2's "the ribbon's cavity reached the domain wall"
refusal of split tops in 25-60 km. The measurement on the workbench's own mesh
and call is in `probes/c2-refusals/`.

## Apply

```bash
git checkout -b overlay/placement-series 557e0c52
git am <this directory>/00*.patch
git log --oneline -1          # cba81270's subject: "The seam-conforming path's own refusals ..."
./uw build
```

The shas after `git am` differ from cba81270 because the committer dates change.
The tree should match: `git diff cba81270` is empty where cba81270 is reachable.

Built and swept on macOS, serial: `probes/overlay-build.log`.

Underworld development team with AI support from Claude Code

## The PR branch (not pushed)

The same 25 commits merged with development c105255d (a `--no-ff` merge, no
conflicts; development's 13 new commits touch none of the series' files) is the
local branch `bugfix/placement-near-wall-refusals`, head d53d17c5. Its diff
against c105255d is exactly the series' 14 files, +1668/-77. `git am` of these
patches onto c105255d gives the same tree. Serial regression on it: 233 passed,
1 skipped (30 placement test files). The PR body is `PR_BODY.md`. Opening the
PR waits on Louis's word that the GitHub pause is lifted.
