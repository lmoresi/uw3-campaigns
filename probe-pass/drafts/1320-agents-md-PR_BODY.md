Closes #1320.

The repository's agent guidance entered through `CLAUDE.md`, which only Claude Code reads, and it had regrown from #725's 8.3 KB router to 13.1 KB. `AGENTS.md` at the root is now the tool-neutral router, and `CLAUDE.md` imports it, so every assistant reads the same text.

## Sizes

| file | before | after |
|---|---|---|
| `CLAUDE.md` (root) | 13,141 B, 267 lines | 92 B, 2 lines (`@AGENTS.md` and why) |
| `AGENTS.md` (root) | none | 6,892 B, 129 lines (budget 8,500 B) |
| `src/underworld3/AGENTS.md` | none | 1,844 B |
| `tests/AGENTS.md` | none | 1,130 B |

## What stays in the root router

Every hard constraint, unchanged in substance: rebuild after a source change, no editable install, the PETSc path, side branches in their own worktrees, the attribution line, solver stability, and the frozen JOSS paper. It also keeps the rulings a session needs before it knows where to look: the session bootstrap (planning board, pending work, inline TODOs), where things go, capability guides, adversarial review and issue verdicts, issue labels, one finding one commit, rotated free-slip, the tangent policy, units, and the test rule. Each points to its governing document.

## What moved where

| from the old `CLAUDE.md` | to |
|---|---|
| Planning details: item-edit syntax, draft ids, setup, wiki layout and math | already in `docs/developer/guides/planning-on-github.md`; the root keeps the read command and a link |
| Pending-work case (the 2026-10-13 fault multigrid session), and the "open over a week" ruling in full | `guides/branching-strategy.md` |
| Why a finding the branch fixes is a commit, not an issue (the 133-issue backlog) | `guides/planning-on-github.md` |
| MyST syntax (code blocks, admonitions, math) | `UW3_Style_and_Patterns_Guide.md`, Documentation Files |
| Worktrees: concurrent sessions overwrite each other | `guides/development-setup.md` |
| File-search tools, desktop notifications | `guides/development-setup.md`, new "Sessions with an AI assistant" |
| Free-slip detail | already in `subsystems/rotated-freeslip.md` |
| Data access, "never name a variable `model`" | already in the Style Charter (§7, §3), which the root makes mandatory |
| Unwrap before extracting atoms, solver internals use `vec`, parallelism (`uw.pprint`, `uw.selective_ranks`), swarms, the rotated constraint and the tangent, key source files | `src/underworld3/AGENTS.md` |
| Test markers, commands, tiers, reachability | `tests/AGENTS.md` |

## Nested guidance

Two nested routers. Each removes text from the root and applies only to its tree: `src/underworld3/AGENTS.md` for library code, and `tests/AGENTS.md` for tests. Each has a sibling `CLAUDE.md` containing `@AGENTS.md`, because Claude Code reads nested `CLAUDE.md` files, not `AGENTS.md`. No other subsystem's rulings sat in the root, so there are no others. The root's "all documentation under `docs/`" rule names the routers as its one exception.

## The test

`tests/test_0035_agents_md_router.py`, `level_1`, `tier_a`, reached by the `test_00[0-4]*` batch in `scripts/test.sh`. It checks four things:
- the root `AGENTS.md` exists and is within 8,500 bytes;
- every `CLAUDE.md` in the tree is the `@AGENTS.md` import, optionally followed by one plain line saying why, and has an `AGENTS.md` beside it;
- every `AGENTS.md` has a `CLAUDE.md` beside it;
- every relative link in an `AGENTS.md` resolves.

Written first: on development it fails twice, with no `AGENTS.md` and a root `CLAUDE.md` that is not an import. Each check also fails when its rule is broken by hand: a `CLAUDE.md` with guidance of its own, a nested `AGENTS.md` without its `CLAUDE.md`, a dead link, an over-budget root.

## Drift fixed (from #1320)

- `docs/developer/index.md`: the authority map's "Documentation Requests" pointer, a section that no longer existed, now points to the Style Guide's Documentation Files section. The same dead pointer in the Style Guide is replaced by the syntax itself.
- `docs/developer/TESTING-RELIABILITY-SYSTEM.md`: its dead "Test Suite Organization" pointer now points to `tests/AGENTS.md`.
- The Style Charter (§9), `branching-strategy.md` and `planning-on-github.md` referred to text in `CLAUDE.md`; they now refer to `AGENTS.md`.
- `.claude/commands/check-plans.md` read a frozen planning file; it now reads the GitHub Project, following `planning-on-github.md`.
- `docs/developer/guides/mcp-server.md` lists all 17 tools: `uw_guides` and `uw_guide` are added.

## Checks

- `tests/test_0035` and `tests/test_0030` (capability guides and skills): 14 passed.
- `scripts/check_test_coverage.py`: all 526 test files reachable.
- `pixi run docs-build` (`sphinx -b html docs docs/_build/html`): builds, with the same 65 warnings as development and none new.
- The JOSS paper is untouched.

## Checklist (UW3 Style Charter — docs/developer/UW3_STYLE_CHARTER.md)

- [x] I have read the Style Charter and followed it over the surrounding code (S2)
- [x] No drive-by refactors, renames, or "while I was here" cleanups (S9): every doc edit repoints text this move left stale, or is a #1320 drift item
- [x] The test was written first and shown to fail, with `level_1` and `tier_a` markers (S8)
- [x] No hedging names and no commented-out code (S3, S4)
- [x] No exception swallows (S4)
- [x] No data access changes (S7)
- [x] No library code changes, so no parallel paths touched (S11)
- [x] Nothing identified by coordinates (S12)
- [x] No `pixi.toml` / `pixi.lock` or other dependency changes
- [x] AI-assisted work carries the attribution line below

Underworld development team with AI support from [Claude Code](https://claude.com/claude-code)
